"""
卫星算法业务编排（统一入口侧）。

- api：HTTP
- service（本模块）：健康/进度/deps/页面资源
- algorithm.satellite：纯计算
"""
from __future__ import annotations

import logging
from typing import Any

from common.logging_utils import get_logger
from exception import BusinessException
from model.enums.error_code import ErrorCode
from service.satellite_progress_store import (
    progress_manager,
    require_satellite_progress_store,
)

logger = get_logger(__name__)

ALGO_VERSION_INFO = {
    "id": "satellite_fertilizer",
    "name": "卫星遥感施肥处方算法",
    "version": "0.1.0",
    "build": "2026-05-24",
    "updated_at": "2026-05-24T00:00:00",
}

ALGO_MANIFEST = {
    "id": "satellite_fertilizer",
    "name": "卫星遥感施肥处方算法",
    "version": "0.1.0",
    "service_type": "satellite_fertilizer",
    "capabilities": ["prescription_map", "thematic_figure", "async_task", "stac_auto", "aoi_preview"],
    "input_mode": "json",
    "health_path": "/api/health",
    "docs_url": "/docs",
    "start_endpoint": "POST /api/gen-rx-from-auto",
    "progress_endpoint": "GET /api/progress/{task_id}",
    "result_endpoints": ["GET /api/report/{task_id}"],
    "download_endpoints": [
        "GET /download/{rel_path}",
        "GET /api/download-pack/{group}/{task_basename}",
    ],
    "output_files": ["prescription_rgb.tif", "metadata.json", "result_metadata.json"],
    "safety_notes": [
        "任务账本写入 PostgreSQL（必达，SATELLITE_PERSIST_REQUIRED 默认 true）",
        "任务进度存储于 Redis（必达，键 satellite:progress:{task_id}）",
        "STAC 场景自动检索",
    ],
}


def probe_health() -> dict[str, Any]:
    """对外探活：仅返回 ok 与组件就绪布尔值，不暴露连接错误原文。"""
    pg_ok = False
    progress_ok = False
    progress_backend = "memory"
    try:
        from config.deps import is_pg_available

        pg_ok = bool(is_pg_available())
    except Exception:
        pg_ok = False

    try:
        facade = require_satellite_progress_store()
        progress_backend = facade.cache_type
        progress_ok = True
    except Exception:
        progress_ok = False

    geoserver_ok = False
    try:
        from client.geoserver_client import get_geoserver_probe_cache

        cache = get_geoserver_probe_cache()
        geoserver_ok = bool(cache.get("ok")) if isinstance(cache, dict) else False
    except Exception:
        geoserver_ok = False

    return {
        "ok": pg_ok and progress_ok,
        "persistence": {"ok": pg_ok},
        "progress": {"ok": progress_ok, "backend": progress_backend},
        "geoserver": {"ok": geoserver_ok},
    }


async def probe_health_async() -> dict[str, Any]:
    """异步探活：同 probe_health，不返回 error 原文。"""
    pg_ok = False
    progress_ok = False
    progress_backend = "memory"
    try:
        from config.deps import probe_satellite_pg

        pg_detail = await probe_satellite_pg(refresh=True)
        pg_ok = bool(pg_detail.get("pg"))
    except Exception:
        pg_ok = False

    try:
        facade = require_satellite_progress_store()
        progress_backend = facade.cache_type
        progress_ok = True
    except Exception:
        progress_ok = False

    geoserver_ok = False
    try:
        from client.geoserver_client import get_geoserver_probe_cache

        cache = get_geoserver_probe_cache()
        geoserver_ok = bool(cache.get("ok")) if isinstance(cache, dict) else False
    except Exception:
        geoserver_ok = False

    return {
        "ok": pg_ok and progress_ok,
        "persistence": {"ok": pg_ok},
        "progress": {"ok": progress_ok, "backend": progress_backend},
        "geoserver": {"ok": geoserver_ok},
    }


def get_progress(task_id: str) -> dict[str, Any]:
    try:
        require_satellite_progress_store()
    except BusinessException:
        raise
    except Exception as exc:
        raise BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, "进度缓存不可用。") from exc

    stat = progress_manager.get(task_id)
    if not stat:
        raise BusinessException.of(ErrorCode.NOT_FOUND, "任务不存在，请确认 task_id")

    # Redis + 进程内队列：重启后仍为 running 且无工作线程 → 僵尸失败
    if should_fail_orphan_progress(task_id, str(stat.get("status") or "")):
        logger.warning(
            "检测到重启遗留僵尸进度，标记失败 task_id=%s progress=%s message=%s",
            task_id,
            stat.get("progress"),
            stat.get("message"),
        )
        progress_manager.fail(task_id, ORPHAN_FAIL_MSG)
        stat = progress_manager.get(task_id) or stat

    return build_progress_payload(stat, task_id)


def create_progress_task() -> str:
    """门面：创建进度任务（扩展路由勿直耦 infra.progress_manager）。"""
    return str(progress_manager.create_task())


def fail_progress_task(task_id: str, message: str) -> None:
    """门面：标记进度失败。"""
    progress_manager.fail(task_id, message)


def peek_progress_stat(task_id: str) -> dict[str, Any] | None:
    """门面：读取原始进度快照（SSE 轮询用）。"""
    stat = progress_manager.get(task_id)
    if not stat:
        return None
    if should_fail_orphan_progress(task_id, str(stat.get("status") or "")):
        progress_manager.fail(task_id, ORPHAN_FAIL_MSG)
        return progress_manager.get(task_id)
    return stat


def build_progress_view(stat: dict[str, Any], task_id: str) -> dict[str, Any]:
    """门面：原始快照 → 对外进度 payload。"""
    return build_progress_payload(stat, task_id)


def resolve_icon_path(base_dir: str) -> str | None:
    """门面：站点图标路径（实现见本模块 web_assets 段）。"""
    return resolve_satellite_icon_path(base_dir)


def progress_store():
    """门面：返回进度管理器单例（仅供 service 编排；路由应优先用 create/fail/peek/get_progress）。"""
    return progress_manager


def build_deps(*, satellite_app_file: str | None = None) -> SatelliteDeps:
    """门面：组装 SatelliteDeps。"""
    return build_satellite_deps(satellite_app_file=satellite_app_file)


import time
from typing import Any

from model.enums.satellite import (
    SatelliteAutoRxStageName,
    SatelliteNormalizedStatus,
    SatellitePipeline,
    SatelliteRunStatus,
    SatelliteStageName,
    SatelliteStageStatus,
)


def _stages_config(stat: dict[str, Any]) -> list[str]:
    pipeline = str(stat.get("pipeline") or "").strip().lower()
    if pipeline == SatellitePipeline.AUTO_RX.code:
        return SatelliteAutoRxStageName.default_pipeline()
    return SatelliteStageName.default_pipeline()


def build_progress_payload(stat: dict[str, Any], task_id: str) -> dict[str, Any]:
    """Build unified progress dict for REST and SSE consumers."""
    run_status = SatelliteRunStatus.from_legacy(stat.get("status"))
    status_out = run_status.to_normalized().code
    pct = int(stat.get("progress", 0) or 0)

    if status_out == SatelliteNormalizedStatus.FINISHED.code:
        msg = stat.get("message") or "✅ 处方生成已完成！"
    elif status_out == SatelliteNormalizedStatus.ERROR.code:
        msg = str(stat.get("message") or stat.get("error") or "处方生成失败，请稍后重试。")
    elif status_out == SatelliteNormalizedStatus.QUEUED.code:
        msg = stat.get("message", f"任务排队中 ({pct}%)")
    else:
        msg = stat.get("message", f"处方计算中 ({pct}%)")

    start_time = stat.get("start_time", time.time())
    elapsed = round(time.time() - float(start_time), 1)
    stages_config = _stages_config(stat)
    current_idx = int(stat.get("current_stage_idx", 0) or 0)

    stages: list[dict[str, str]] = []
    for i, name in enumerate(stages_config):
        if status_out == SatelliteNormalizedStatus.ERROR.code:
            stage_status = (
                SatelliteStageStatus.ERROR.code
                if i == current_idx
                else SatelliteStageStatus.WAIT.code
            )
        elif status_out == SatelliteNormalizedStatus.FINISHED.code:
            stage_status = SatelliteStageStatus.FINISH.code
        elif i < current_idx:
            stage_status = SatelliteStageStatus.FINISH.code
        elif i == current_idx:
            stage_status = SatelliteStageStatus.PROCESS.code
        else:
            stage_status = SatelliteStageStatus.WAIT.code
        stages.append({"name": name, "status": stage_status})

    run_id = stat.get("run_id")
    return {
        "task_id": task_id,
        "taskId": task_id,
        "run_id": str(run_id) if run_id is not None else None,
        "status": status_out,
        "normalized_status": status_out,
        "ledger_status": run_status.code,
        "pct": pct,
        "progress": pct,
        "message": msg,
        "msg": msg,
        "elapsed_seconds": elapsed,
        "stages": stages,
        "logs": stat.get("logs", []),
        "error": stat.get("error"),
        "result": stat.get("result"),
        "pipeline": stat.get("pipeline"),
    }


import os
import threading

_lock = threading.Lock()
_active_task_ids: set[str] = set()

ORPHAN_FAIL_MSG = "算法服务已重启，进程内任务已中断，请重新发起处方生成。"


def use_inprocess_task_queue() -> bool:
    """默认同进程（对齐 RGB）；仅 USE_SATELLITE_RQ=1 时为 False。"""
    if str(os.environ.get("USE_INPROCESS_TASK_QUEUE", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        return True
    return str(os.environ.get("USE_SATELLITE_RQ", "0")).strip().lower() not in {
        "1",
        "true",
        "yes",
        "on",
    }


def register_inprocess_task(task_id: str) -> None:
    tid = str(task_id or "").strip()
    if not tid:
        return
    with _lock:
        _active_task_ids.add(tid)


def unregister_inprocess_task(task_id: str) -> None:
    tid = str(task_id or "").strip()
    if not tid:
        return
    with _lock:
        _active_task_ids.discard(tid)


def is_inprocess_task_active(task_id: str) -> bool:
    tid = str(task_id or "").strip()
    if not tid:
        return False
    with _lock:
        return tid in _active_task_ids


def should_fail_orphan_progress(task_id: str, status: str | None) -> bool:
    """仅 Redis 进度后端：仍为 running 但本进程无对应线程 → 重启遗留僵尸。

    memory 模式重启后进度已空，无需孤儿判定。
    """
    if not use_inprocess_task_queue():
        return False
    try:
        from common.app_cache import resolve_cache_backend_type

        if resolve_cache_backend_type() != "redis":
            return False
    except Exception:
        return False
    st = str(status or "").strip().lower()
    if st not in {"running", "created", "pending", "queued", "waiting"}:
        return False
    return not is_inprocess_task_active(task_id)


import logging
import os
from typing import Any

from fastapi.staticfiles import StaticFiles

_CESIUM_VENDOR_SUBPATH = 'vendor/cesium'


def resolve_ui_page(base_dir: str, page_name: str) -> tuple[str | None, list[str]]:
    """Resolve UI page path under web/ convention with legacy fallbacks."""
    safe_name = os.path.basename(str(page_name or "").strip())
    if not safe_name:
        return None, []
    candidates = [
        os.path.join(base_dir, "assets", "pages", safe_name),
        os.path.join(base_dir, "web", safe_name),
        os.path.join(base_dir, safe_name),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path, candidates
    return None, candidates


def resolve_satellite_icon_path(module_base_dir: str) -> str | None:
    """Resolve favicon / rice icon across assets layout and legacy paths."""
    candidates = (
        os.path.join(module_base_dir, 'assets', 'images', 'icon', 'rice.png'),
        os.path.join(module_base_dir, 'assets', 'static', 'favicon.png'),
        os.path.join(module_base_dir, 'static', 'favicon.png'),
        os.path.join(module_base_dir, 'web_static', 'favicon.png'),
        os.path.join(module_base_dir, 'icon', 'rice.png'),
    )
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def resolve_favicon_path(base_dir: str) -> str | None:
    """站点 favicon 路径解析。"""
    return resolve_satellite_icon_path(base_dir)


def register_satellite_web_assets(app: Any, module_base_dir: str, logger: logging.Logger | None = None) -> None:
    """
    挂载卫星 Demo 公共静态目录：
    - GET /assets/static/*     页面 JS/CSS
    - GET /assets/vendor/cesium/*  离线 Cesium（物理目录在 resources/libs/cesium-1.141）
    """
    log = logger or get_logger(__name__)
    assets_root = os.path.realpath(os.path.join(module_base_dir, 'assets'))
    cesium_root = os.path.realpath(os.path.join(module_base_dir, '..', 'libs', 'cesium-1.141'))

    os.makedirs(os.path.join(assets_root, 'static'), exist_ok=True)

    if os.path.isdir(cesium_root):
        app.mount(
            f'/assets/{_CESIUM_VENDOR_SUBPATH}',
            StaticFiles(directory=cesium_root),
            name='satellite_assets_cesium',
        )
        log.info('[STATIC] /assets/%s -> %s', _CESIUM_VENDOR_SUBPATH, cesium_root)
    else:
        log.warning('[STATIC] Cesium vendor not found: %s', cesium_root)

    if os.path.isdir(assets_root):
        app.mount(
            '/assets',
            StaticFiles(directory=assets_root),
            name='satellite_assets',
        )
        log.info('[STATIC] /assets -> %s', assets_root)
    else:
        log.warning('[STATIC] satellite assets dir not found: %s', assets_root)


def default_cesium_base_url(mount_prefix: str = '/satellite') -> str:
    prefix = str(mount_prefix or '').rstrip('/')
    return f'{prefix}/assets/{_CESIUM_VENDOR_SUBPATH}/'


import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from common.path_guard import (
    ALLOWED_BASES,
    ALLOWED_OUTPUT_BASES,
    ALLOWED_PATH_BASES,
    configure_path_guard,
)
from model.dto.satellite import GenRxFromAutoReq
from service.satellite_tags import EXT_TAG, INTERNAL_TAG, MVP_TAG
from config.satellite_config import (
    APP_LOGGER_NAMESPACE,
    BASE_DIR,
    get_input_base,
    get_output_base,
    get_output_url_prefix,
    get_tmp_root,
    load_satellite_runtime_settings,
)
from algorithm.satellite.domain.rx_request_normalizer import (
    is_empty_like as is_empty_like_shared,
    normalize_unified_rx_params as normalize_unified_rx_params_shared,
    validate_unsupported_legacy_params as validate_unsupported_legacy_params_shared,
)
from algorithm.satellite.rx_engine import PrescriptionEngine


@dataclass
class SatelliteDeps:
    """卫星运行时上下文（非巨型 DI 袋）。"""

    base_dir: str
    input_base_str: str
    output_base_str: str
    tmp_root_str: str
    output_url_prefix: str
    preview_root: str
    logger: logging.Logger
    progress_manager: Any
    dual_channel_engine: PrescriptionEngine
    default_port: int
    default_host: str
    auto_stac_timeout_sec: int
    auto_rx_timeout_sec: int
    upload_rx_timeout_sec: int
    stac_preflight_timeout_sec: int
    tags: dict[str, str] = field(default_factory=dict)

    gen_rx_auto_req_model: type = GenRxFromAutoReq

    # whitelist（测试 / exports）
    allowed_bases: list = field(default_factory=list)
    allowed_output_bases: list = field(default_factory=list)
    allowed_path_bases: list = field(default_factory=list)

    def resolve_ui_page(self, page_name: str) -> tuple[str | None, list[str]]:
        return resolve_ui_page(self.base_dir, page_name)

    def resolve_favicon_path(self) -> str | None:
        return resolve_favicon_path(self.base_dir)

    def to_float_or_none(self, v: str | None) -> float | None:
        if v is None:
            return None
        v = str(v).strip()
        if v == "":
            return None
        return float(v)

    def is_empty_like(self, v: Any) -> bool:
        return is_empty_like_shared(v)

    def normalize_unified_rx_params(self, raw_params: dict[str, Any]) -> dict[str, Any]:
        return normalize_unified_rx_params_shared(raw_params, default_output_root=self.output_base_str)

    def validate_unsupported_legacy_params(self, params: dict[str, Any]) -> None:
        validate_unsupported_legacy_params_shared(params)


def build_satellite_deps(*, satellite_app_file: str | None = None) -> SatelliteDeps:
    """组装运行时上下文：路径守卫、AOI stage、PrescriptionEngine。"""
    input_base = get_input_base()
    input_base_str = str(input_base)
    os.makedirs(input_base_str, exist_ok=True)

    base_dir = os.fspath(BASE_DIR)
    tmp_root = get_tmp_root()
    tmp_root_str = str(tmp_root)
    os.makedirs(tmp_root_str, exist_ok=True)
    preview_root = os.path.join(tmp_root_str, "preview")
    os.makedirs(preview_root, exist_ok=True)

    output_base = get_output_base()
    output_base.mkdir(parents=True, exist_ok=True)
    output_base_str = str(output_base)
    output_url_prefix = get_output_url_prefix()

    log = get_logger(f"{APP_LOGGER_NAMESPACE}.satellite")
    if satellite_app_file:
        log.debug("satellite deps bootstrap ref: %s", satellite_app_file)

    test_resources_parent = (
        Path(satellite_app_file).resolve().parents[1]
        if satellite_app_file
        else Path(__file__).resolve().parents[2]
    )
    configure_path_guard(
        base_dir=base_dir,
        output_base_str=output_base_str,
        input_base_str=input_base_str,
        test_resources_parent=test_resources_parent,
        logger=log,
    )
    from utils.raster import configure_aoi_stage

    configure_aoi_stage(input_base_str)

    _sat = load_satellite_runtime_settings()
    return SatelliteDeps(
        base_dir=base_dir,
        input_base_str=input_base_str,
        output_base_str=output_base_str,
        tmp_root_str=tmp_root_str,
        output_url_prefix=output_url_prefix,
        preview_root=preview_root,
        logger=log,
        progress_manager=progress_manager,
        dual_channel_engine=PrescriptionEngine(temp_dir=tmp_root_str),
        default_port=int(os.environ.get("SMART_PORT", "24255")),
        default_host=os.environ.get("SMART_HOST", "127.0.0.1"),
        auto_stac_timeout_sec=_sat.auto_stac_timeout_sec,
        auto_rx_timeout_sec=_sat.auto_rx_timeout_sec,
        upload_rx_timeout_sec=_sat.upload_rx_timeout_sec,
        stac_preflight_timeout_sec=_sat.stac_preflight_timeout_sec,
        tags={
            "mvp": MVP_TAG,
            "internal": INTERNAL_TAG,
            "ext": EXT_TAG,
        },
        allowed_bases=ALLOWED_BASES,
        allowed_output_bases=ALLOWED_OUTPUT_BASES,
        allowed_path_bases=ALLOWED_PATH_BASES,
    )
