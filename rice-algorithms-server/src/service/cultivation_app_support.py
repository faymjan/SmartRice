"""Cultivation HTTP 支撑：任务仓、方案/PDF 编排辅助（无路由）。"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

try:
    from algorithm_runtime.alg_bypass import (
        bypass_create_job, bypass_start_job, bypass_progress,
        bypass_complete_job, bypass_fail_job, make_summary_json,
    )
except Exception:
    def bypass_create_job(**_): return None  # type: ignore
    def bypass_start_job(*_, **__): pass  # type: ignore
    def bypass_progress(*_, **__): pass  # type: ignore
    def bypass_complete_job(*_, **__): pass  # type: ignore
    def bypass_fail_job(*_, **__): pass  # type: ignore
    def make_summary_json(**_): return {}  # type: ignore

from common.logging_utils import get_logger, setup_logging
from config.cultivation_algorithm_config import (
    ensure_resource_dirs,
    get_output_dir,
)
from service.cultivation_errors import CultivationServiceError
from service.cultivation_external_data import ExternalDataError
from service.cultivation_generate_full_plan import build_full_plan
from service.cultivation_pdf_display_contract import build_pdf_display_debug, build_pdf_display_debug_summary, inject_pdf_display_metadata
from service.cultivation_report_pdf import generate_pdf_report

try:
    import redis
except ImportError:
    redis = None

setup_logging()
logger = get_logger(__name__)
ensure_resource_dirs()


def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


# ---------------------------------------------------------
# 任务状态：Redis（ApplicationConfig.spring.data.redis）+ 可选内存降级
# ---------------------------------------------------------
_TASK_REDIS_PREFIX = "rice_task"
_TASK_TERMINAL_STATUSES: set[str] = {"SUCCESS", "FAILED"}

_local_task_store: dict[str, dict] = {}
_local_task_lock = threading.Lock()


def _task_redis_ttl_seconds() -> int:
    from config.application_config import get_application_config

    return max(60, int(get_application_config().progress_ttl_seconds))


def _connect_redis_client():
    """从 ApplicationConfig 建立 Redis 客户端；未配置或失败则返回 None。"""
    if redis is None:
        logger.warning(
            "Redis package not installed. Enable cultivation.allow-local-task-store for local dev."
        )
        return None
    from config.application_config import get_application_config

    redis_url = (get_application_config().redis_url() or "").strip()
    if not redis_url:
        logger.warning(
            "Redis URL 未配置（application.yml → spring.data.redis）；任务仓不可用，除非 allow-local-task-store。"
        )
        return None
    try:
        client = redis.Redis.from_url(redis_url, decode_responses=True, protocol=2)
        client.ping()
        logger.info("Redis connected; task state stored in Redis.")
        return client
    except Exception as e:
        logger.warning(
            "Redis connection failed (%s). Falling back to local in-memory task store (single-process only).",
            e,
        )
        return None


redis_client = _connect_redis_client()


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _parse_iso_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None


def _artifact_end_time_from_task(task: dict[str, Any]) -> datetime | None:
    result = task.get("result")
    if not isinstance(result, dict):
        return None
    candidates: list[Path] = []
    for key in ("meta_path", "pdf_path"):
        raw_path = result.get(key)
        if not isinstance(raw_path, str) or not raw_path.strip():
            continue
        try:
            p = Path(raw_path)
            if p.exists():
                candidates.append(p)
        except Exception:
            continue
    if not candidates:
        return None
    try:
        latest_mtime = max(p.stat().st_mtime for p in candidates)
        return datetime.fromtimestamp(latest_mtime)
    except Exception:
        return None


def _resolve_task_end_time(task: dict[str, Any]) -> datetime | None:
    end_dt = _parse_iso_datetime(task.get("end_time"))
    if end_dt is not None:
        return end_dt
    status = str(task.get("status") or "").upper()
    if status in _TASK_TERMINAL_STATUSES:
        return _artifact_end_time_from_task(task)
    return None


def _compute_elapsed_seconds(task: dict[str, Any]) -> float | None:
    start_dt = _parse_iso_datetime(task.get("start_time"))
    if start_dt is None:
        return None
    end_dt = _resolve_task_end_time(task)
    if end_dt is None:
        end_dt = datetime.now()
    elapsed = (end_dt - start_dt).total_seconds()
    return round(max(0.0, elapsed), 1)


def _summary_download_url(report_id: str) -> str:
    return f"/download/summary/{report_id}"


def _public_progress_result(result: Any) -> dict[str, Any] | None:
    """Expose only stable public result fields for external callers."""
    if not isinstance(result, dict):
        return None

    public: dict[str, Any] = {}
    for key in ("report_id", "pdf_download_url", "json_result_url", "summary_url"):
        val = result.get(key)
        if isinstance(val, str) and val.strip():
            public[key] = val

    summary = result.get("summary")
    if isinstance(summary, dict) and summary:
        public["summary"] = summary

    return public or None


def _task_key(task_id: str) -> str:
    return f"{_TASK_REDIS_PREFIX}:{task_id}"


def _task_lock_key(task_id: str) -> str:
    return f"lock:{_TASK_REDIS_PREFIX}:{task_id}"


def _task_store_available() -> bool:
    # Redis 可用，或 cultivation.allow-local-task-store 时允许进程内存任务库（仅单 worker）
    if redis_client is not None:
        return True
    from config.application_config import get_application_config

    return bool(get_application_config().cultivation.allow_local_task_store)


def _raise_if_task_store_unavailable() -> None:
    if not _task_store_available():
        raise CultivationServiceError(503, "REDIS_UNAVAILABLE", "Task store unavailable")


def _task_get(task_id: str) -> dict | None:
    """获取任务状态（优先 Redis，降级内存）"""
    if redis_client:
        try:
            data = redis_client.get(_task_key(task_id))
            if not data:
                return None
            return json.loads(data)
        except Exception as e:
            logger.exception(f"从 Redis 读取任务失败 task_id={task_id}: {e}")
            return None
    else:
        # 使用本地内存降级
        with _local_task_lock:
            return _local_task_store.get(task_id)


def _task_set(task_id: str, patch: dict) -> None:
    """更新任务状态（优先 Redis，降级内存）"""
    if redis_client:
        try:
            with redis_client.lock(_task_lock_key(task_id), timeout=10):
                cur_data = redis_client.get(_task_key(task_id))
                cur = json.loads(cur_data) if cur_data else {}
                cur.update(patch)
                redis_client.setex(
                    _task_key(task_id),
                    _task_redis_ttl_seconds(),
                    json.dumps(cur, ensure_ascii=False),
                )
        except Exception as e:
            logger.exception(f"更新 Redis 状态失败 task_id={task_id}: {e}")
    else:
        # 使用本地内存降级
        with _local_task_lock:
            cur = _local_task_store.get(task_id, {})
            cur.update(patch)
            _local_task_store[task_id] = cur


def _new_task_id() -> str:
    # 你代码里 report_id 用 uuid4().hex，我们保持一致（方便）
    return uuid.uuid4().hex


# ==========================================
# 定制 OpenAPI 文档的分组与说明
# ==========================================

def _wrap_build_full_plan(payload: dict) -> dict:
    """统一把 build_full_plan 的业务错误转成 400。

    - ExternalDataError: 400
    - ValueError: 400（严格肥料比例等）
    """
    try:
        # Compatibility: many existing API callers/tests use a minimal payload.
        # Red-line: non-weather defaults are forbidden unless caller explicitly opts in.
        # Do NOT set allow_non_weather_defaults=True by default.
        try:
            if isinstance(payload, dict):
                opts = payload.get('options')
                if not isinstance(opts, dict):
                    opts = {}
                    payload['options'] = opts
                # Keep old key alias support, but never default it to True.
                if 'allowNonWeatherDefaults' in opts and 'allow_non_weather_defaults' not in opts:
                    opts['allow_non_weather_defaults'] = bool(opts.get('allowNonWeatherDefaults'))

                allow_non_weather_defaults = bool(opts.get('allow_non_weather_defaults'))

                if allow_non_weather_defaults:
                    # Legacy API compatibility: some tests/clients omit targetYield.
                    # This is an explicit API-layer fallback (not silent): record it in diagnostics.
                    if payload.get('targetYield') is None and payload.get('target_yield_t_ha') is None:
                        payload['targetYield'] = 900
                        diag = payload.get('diagnostics')
                        if not isinstance(diag, dict):
                            diag = {}
                            payload['diagnostics'] = diag
                        nw = diag.get('non_weather_defaults')
                        if not isinstance(nw, dict):
                            nw = {}
                            diag['non_weather_defaults'] = nw
                        nw['api_injected_targetYield'] = True
                        nw.setdefault('api_injected_targetYield_reason', 'legacy /full-plan compatibility default')

                    # Legacy API compatibility: some tests/clients omit cultivar.gw.
                    if payload.get('cultivar') is None or (
                            isinstance(payload.get('cultivar'), dict) and payload.get('cultivar').get('gw') is None
                    ):
                        cv = payload.get('cultivar') if isinstance(payload.get('cultivar'), dict) else {}
                        cv.setdefault('gw', 25.0)
                        payload['cultivar'] = cv
                        diag = payload.get('diagnostics')
                        if not isinstance(diag, dict):
                            diag = {}
                            payload['diagnostics'] = diag
                        nw = diag.get('non_weather_defaults')
                        if not isinstance(nw, dict):
                            nw = {}
                            diag['non_weather_defaults'] = nw
                        nw['api_injected_cultivar_gw'] = True
                        nw.setdefault('api_injected_cultivar_gw_reason', 'legacy /full-plan compatibility default')

                    # Legacy API compatibility: seed purity / germination / emergence.
                    def _ensure_prob_default(key: str, default_v: float) -> None:
                        if payload.get(key) is None:
                            payload[key] = default_v
                            diag = payload.get('diagnostics')
                            if not isinstance(diag, dict):
                                diag = {}
                                payload['diagnostics'] = diag
                            nw = diag.get('non_weather_defaults')
                            if not isinstance(nw, dict):
                                nw = {}
                                diag['non_weather_defaults'] = nw
                            nw[f'api_injected_{key}'] = True
                            nw.setdefault(f'api_injected_{key}_reason', 'legacy /full-plan compatibility default')

                    _ensure_prob_default('seedPurity', 0.95)
                    _ensure_prob_default('germinationRate', 0.90)
                    _ensure_prob_default('emergenceRate', 0.85)
        except Exception:
            pass

        plan = build_full_plan(payload)

        # Red-line: core failure is a veto.
        try:
            cc = (plan or {}).get('computed_core')
            if isinstance(cc, dict) and cc.get('error'):
                raise CultivationServiceError(422, "CALC_FAILED", str(cc.get('error')))
        except CultivationServiceError:
            raise
        except Exception:
            # unexpected structure -> treat as failure
            raise CultivationServiceError(422, "CALC_FAILED", "core calculation failed")

        return plan
    except ExternalDataError as e:
        raise CultivationServiceError(400, "EXTERNAL_DATA", str(e)) from e
    except ValueError as e:
        raise CultivationServiceError(400, "PARAM_INVALID", str(e)) from e


def _pdf_need_daily_weather(raw: dict) -> bool:
    try:
        sow = (raw or {}).get('actualSowingDate') or (raw or {}).get('sowingDate')
        td = (raw or {}).get('growthDays') or (raw or {}).get('total_days') or (raw or {}).get('totalDays')
        mat = (raw or {}).get('maturityDate')
        if sow and (td or mat):
            return True
    except Exception:
        pass
    try:
        opts = raw.get('options') if isinstance(raw, dict) else None
        strict_weather = bool(
            (opts or {}).get('strict_weather') or (opts or {}).get('strictWeather')) if isinstance(opts, dict) else False
    except Exception:
        strict_weather = False
    return bool(strict_weather)



def _pdf_has_latlon_in_payload(raw: dict) -> bool:
    if not isinstance(raw, dict):
        return False
    try:
        lat = raw.get('latitude') if raw.get('latitude') is not None else raw.get('lat')
        lon = raw.get('longitude') if raw.get('longitude') is not None else raw.get('lon')
        if lat is None or lon is None:
            loc = raw.get('location')
            if isinstance(loc, str) and ',' in loc:
                parts = [p.strip() for p in loc.split(',')]
                if len(parts) >= 2:
                    lat = parts[0]
                    lon = parts[1]
        if lat is None or lon is None:
            return False
        lat_f = float(lat)
        lon_f = float(lon)
        if lat_f == 0.0 and lon_f == 0.0:
            return False
        if not (-90.0 <= lat_f <= 90.0):
            return False
        if not (-180.0 <= lon_f <= 180.0):
            return False
        return True
    except Exception:
        return False



def _inject_payload_into_pdf_plan(plan: dict, raw: dict) -> None:
    if not isinstance(plan, dict) or not isinstance(raw, dict):
        return

    oi = plan.get('original_input')
    if not isinstance(oi, dict):
        oi = {}
        plan['original_input'] = oi
    for k, v in (raw or {}).items():
        if k not in oi:
            oi[k] = v

    summary = plan.get('summary')
    if not isinstance(summary, dict):
        summary = {}
        plan['summary'] = summary
    if summary.get('目标产量_kg每亩') is None and raw.get('targetYield') is not None:
        summary['目标产量_kg每亩'] = raw.get('targetYield')
    if (summary.get('栽培品种') is None or (
            isinstance(summary.get('栽培品种'), str) and summary.get('栽培品种').strip() == '')) and raw.get('plantingVariety') is not None:
        summary['栽培品种'] = raw.get('plantingVariety')
    if (summary.get('播种期') is None or (
            isinstance(summary.get('播种期'), str) and summary.get('播种期').strip() == '')) and raw.get('actualSowingDate') is not None:
        summary['播种期'] = raw.get('actualSowingDate')

    tables = plan.get('tables')
    if not isinstance(tables, dict):
        tables = {}
        plan['tables'] = tables

    base = tables.get('基准信息')
    if not isinstance(base, dict):
        base = {}
        tables['基准信息'] = base
    if not base.get('地点') and raw.get('location'):
        base['地点'] = raw.get('location')
    lat = raw.get('latitude') if raw.get('latitude') is not None else raw.get('lat')
    lon = raw.get('longitude') if raw.get('longitude') is not None else raw.get('lon')
    if base.get('纬度') is None and lat is not None:
        base['纬度'] = lat
    if base.get('经度') is None and lon is not None:
        base['经度'] = lon

    sow = tables.get('播种信息')
    if not isinstance(sow, dict):
        sow = {}
        tables['播种信息'] = sow
    if not sow.get('品种名称') and summary.get('栽培品种'):
        sow['品种名称'] = summary.get('栽培品种')
    if not sow.get('播种期') and summary.get('播种期'):
        sow['播种期'] = summary.get('播种期')

    tables['基准信息'] = base
    tables['播种信息'] = sow
    plan['tables'] = tables



def _resolve_pdf_plan_input(payload: dict, *, allow_build_when_missing: bool) -> tuple[dict, dict]:
    plan = payload.get("plan") or payload.get("plan_json")
    raw_payload = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
    raw_payload = raw_payload if isinstance(raw_payload, dict) else {}

    if plan is None:
        if not allow_build_when_missing:
            raise CultivationServiceError(
                422, "PARAM_INVALID", "缺少 plan：/pdf2 不允许重算，请传入 plan"
            )
        try:
            plan = _wrap_build_full_plan(raw_payload)
        except CultivationServiceError as e:
            if e.http_status == 400:
                det = e.message
                if "WEATHER_ERROR" in det or "latitude/longitude" in det or "经纬度" in det:
                    raise CultivationServiceError(422, "WEATHER_ERROR", det) from e
                raise
            raise

    _inject_payload_into_pdf_plan(plan, raw_payload)

    if _pdf_need_daily_weather(raw_payload):
        if not _pdf_has_latlon_in_payload(raw_payload):
            raise CultivationServiceError(
                422,
                "WEATHER_ERROR",
                '缺少 latitude/longitude（或 location="lat,lon"），无法获取逐日天气，禁止导出 PDF',
            )

    return plan, raw_payload


def _inject_pdf_display_metadata(plan: dict, payload: dict) -> None:
    inject_pdf_display_metadata(plan, payload)


def _prepare_pdf_plan(plan: dict, raw_payload: dict) -> None:
    _inject_pdf_display_metadata(plan, raw_payload)
    from service.cultivation_plan_normalization import (
        normalize_for_pdf,
        normalize_for_pdf_strict,
    )

    normalize_for_pdf(plan)
    normalize_for_pdf_strict(plan, payload=raw_payload)
    if isinstance(plan, dict):
        debug = build_pdf_display_debug(plan)
        plan['pdf_display_debug'] = debug
        plan['pdf_display_debug_summary'] = build_pdf_display_debug_summary(debug)


# --- algorithm manifest (API) ---
_ALGO_VERSION_INFO = {
    "id": "cultivation_algorithm",
    "name": "水稻栽培方案算法",
    "version": "0.1.0",
    "build": "2026-05-24",
    "updated_at": "2026-05-24T00:00:00",
}

_ALGO_MANIFEST = {
    "id": "cultivation_algorithm",
    "name": "水稻栽培方案算法",
    "version": "0.1.0",
    "service_type": "cultivation",
    "mount_prefix": "/cultivation",
    "capabilities": ["full_plan", "pdf_report", "async_task"],
    "input_mode": "json",
    "health_path": "/health",
    "docs_path": "/docs",
    "start_endpoint": "POST /analyze",
    "progress_endpoint": "GET /progress/{task_id}",
    "download_endpoints": [
        "GET /download/pdf/{report_id}",
        "GET /download/json/{report_id}",
        "GET /download/summary/{report_id}",
    ],
    "output_files": ["result_plan.pdf", "result.json", "summary.json", "result_metadata.json"],
    "result_json_contract": {
        "result.json": {"report_id": "string", "plan": "object"},
        "summary.json": {
            "reportId": "string",
            "plantingVariety": "string?",
            "targetYield": "number?",
            "actualSowingDate": "string?",
            "actualTransplantDate": "string?",
            "growthStages": "object?",
            "fertilizerPlan": "object?",
            "waterManagement": "object?",
        },
        "progress_success": {
            "report_id": "string",
            "summary": "object",
            "summary_download_url": "/download/summary/{report_id}",
        },
    },
    "safety_notes": ["不直接写中心数据库", "任务状态存储于 Redis 或本地内存"],
}
