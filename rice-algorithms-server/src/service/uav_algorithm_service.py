"""
UAV 算法业务编排门面（service 层，对齐 rgb_algorithm_service）。

分层：
- api：HTTP 入参/响应
- service（本模块）：上传落盘、参数解析、入队、进度组装、ZIP、路由 deps 门面
- algorithm.uav：领域计算 / RQ / 异步账本（内部实现）
- dao：alg_uav_analysis_run 查询
"""
from __future__ import annotations

import logging
import os
import shutil
import time
from pathlib import Path
from typing import Any

from common.logging_utils import get_logger
from dao import uav_analysis_run_dao
from exception import BusinessException
from model.enums.common import NormalizedStatus, RunStatus, StageStatus
from model.enums.error_code import ErrorCode
from model.enums.uav import UavRunType, UavStageName
from model.uav_analysis_run import UavAnalysisRunVO
from config.uav_config import INPUT_BASE, OUTPUT_BASE
from service.uav_progress_store import progress_manager

logger = get_logger(__name__)

ALGO_VERSION_INFO = {
    "id": "uav_multispectral_fertilizer",
    "name": "无人机多光谱施肥处方算法",
    "version": "0.1.0",
    "build": "2026-05-24",
    "updated_at": "2026-05-24T00:00:00",
}

ALGO_MANIFEST = {
    "id": "uav_multispectral_fertilizer",
    "name": "无人机多光谱施肥处方算法",
    "version": "0.1.0",
    "service_type": "uav_multispectral_fertilizer",
    "capabilities": [
        "prescription_map",
        "thematic_figure",
        "async_task",
        "multispectral_diagnosis",
    ],
    "input_mode": "multipart",
    "health_path": "/api/health",
    "docs_path": "/docs",
    "start_endpoint": "POST /api/start-prescription",
    "progress_endpoint": "GET /api/progress/{task_id}",
    "result_endpoints": ["GET /api/download-zip/{task_basename}"],
    "download_endpoints": [
        "GET /api/download-zip/{task_basename}",
        "GET /api/download-pack/{group}/{task_basename}",
    ],
    "output_files": ["fertilizer_rgb.tif", "metadata.json", "result_metadata.json"],
    "safety_notes": ["任务进度存储于 Redis/内存", "账本写入 PostgreSQL（可用时）"],
}


def _parse_floats_csv(s: str) -> list[float]:
    if not s:
        return []
    out: list[float] = []
    for part in str(s).split(","):
        part = part.strip()
        if not part:
            continue
        out.append(float(part))
    return out


def _parse_ranges(s: str) -> list[tuple[float, float]] | None:
    if not s or not str(s).strip():
        return None
    raw = str(s).strip()
    pairs: list[tuple[float, float]] = []
    for seg in raw.split(";"):
        seg = seg.strip()
        if not seg:
            continue
        if "-" in seg and "," not in seg:
            a, b = seg.split("-", 1)
        else:
            parts = [p.strip() for p in seg.split(",") if p.strip()]
            if len(parts) < 2:
                continue
            a, b = parts[0], parts[1]
        try:
            pairs.append((float(a), float(b)))
        except ValueError:
            continue
    return pairs or None


def _form_str(form: Any, key: str, default: str = "") -> str:
    val = form.get(key)
    if val is None:
        return default
    if hasattr(val, "filename"):
        return default
    return str(val)


def _form_upload(form: Any, key: str):
    val = form.get(key)
    if val is not None and hasattr(val, "filename") and hasattr(val, "read"):
        return val
    return None


def _lookup_run_id_sync(task_id: str) -> str | None:
    try:
        from config.deps import get_pg_db

        pg = get_pg_db()
        entity = uav_analysis_run_dao.get_by_task_id(pg, task_id)
        vo = UavAnalysisRunVO.from_entity(entity)
        return vo.run_id if vo else None
    except Exception as exc:
        logger.debug("UAV run_id lookup skipped task_id=%s: %s", task_id, exc)
        return None


def _build_stages(status_out: str, current_idx: int) -> list[dict[str, str]]:
    stages: list[dict[str, str]] = []
    for i, name in enumerate(UavStageName):
        if status_out == NormalizedStatus.ERROR.code:
            s = StageStatus.ERROR.code if i == current_idx else StageStatus.WAIT.code
        elif status_out == NormalizedStatus.FINISHED.code:
            s = StageStatus.FINISH.code
        else:
            if i < current_idx:
                s = StageStatus.FINISH.code
            elif i == current_idx:
                s = StageStatus.PROCESS.code
            else:
                s = StageStatus.WAIT.code
        stages.append({"name": name.code, "status": s})
    return stages


async def start_prescription_from_form(form: Any) -> dict[str, Any]:
    """解析 multipart，创建任务并入队。返回 {task_id}（有账本时附带 run_id）。"""
    task_id = progress_manager.create_task()
    input_base = str(INPUT_BASE)
    output_base = str(OUTPUT_BASE)
    input_dir = os.path.join(input_base, f"task_{task_id}")
    os.makedirs(input_dir, exist_ok=True)

    image = _form_upload(form, "image")
    band_order = _form_str(form, "band_order", "AUTO")

    try:
        if image is not None:
            img_path = os.path.join(input_dir, os.path.basename(image.filename) or f"{task_id}.tif")
            await _save_upload_file_async(image, img_path)
        else:
            band_files = {
                "R": _form_upload(form, "image_r"),
                "G": _form_upload(form, "image_g"),
                "B": _form_upload(form, "image_b"),
                "RE": _form_upload(form, "image_re"),
                "NIR": _form_upload(form, "image_nir"),
            }
            band_paths_dict: dict[str, str] = {}
            for band_name, file_obj in band_files.items():
                if file_obj is not None:
                    p = os.path.join(input_dir, f"{band_name}_{task_id}.tif")
                    await _save_upload_file_async(file_obj, p)
                    band_paths_dict[band_name] = p

            if len(band_paths_dict) < 4:
                msg = "缺少 image 上传：请上传一个多波段影像，或者至少分别上传 R, G, RE, NIR 四个单波段影像。"
                progress_manager.fail(task_id, msg)
                shutil.rmtree(input_dir, ignore_errors=True)
                raise BusinessException.of(ErrorCode.PARAM_INVALID, msg)

            try:
                from utils.file_utils import merge_single_bands_to_multiband

                img_path = os.path.join(input_dir, f"merged_{task_id}.tif")
                img_path, used_order = merge_single_bands_to_multiband(band_paths_dict, img_path)
                band_order = ",".join(used_order)
            except Exception as exc:
                msg = f"单波段合并失败: {exc}"
                progress_manager.fail(task_id, msg)
                shutil.rmtree(input_dir, ignore_errors=True)
                raise BusinessException.of(ErrorCode.PARAM_INVALID, msg) from exc

        rates = _parse_floats_csv(_form_str(form, "level_rates", ""))
        ranges_pairs = _parse_ranges(_form_str(form, "level_ranges", ""))

        params: dict[str, Any] = {
            "output_root": output_base,
            "fertilizer_type": _form_str(form, "fertilizer_type", "urea"),
            "nitrogen_percent": _to_float_or_none(_form_str(form, "nitrogen_percent", "") or None),
            "global_min": _to_float_or_none(_form_str(form, "global_min", "") or None),
            "global_max": _to_float_or_none(_form_str(form, "global_max", "") or None),
            "levels": int(_form_str(form, "levels", "3") or 3),
            "level_rates": rates or None,
            "classification_mode": _form_str(form, "classification_mode", "kmeans"),
            "Ns": float(_form_str(form, "Ns", "100.0") or 100.0),
            "DAT": int(_form_str(form, "DAT", "30") or 30),
            "band_order": band_order,
            "generate_level_raster": bool(int(_form_str(form, "generate_level_raster", "0") or 0)),
            "level_ranges": ranges_pairs,
            "skip_classification": bool(int(_form_str(form, "skip_classification", "0") or 0)),
        }

        await _begin_uav_persist_run(
            run_type=UavRunType.ASYNC_UPLOAD.code,
            task_id=task_id,
            params=params,
            tif_path=img_path,
        )


        enqueue_generate_prescription(
            task_id=task_id,
            params=params,
            img_path=img_path,
            keep_input_file=False,
            runner=run_task_generate_prescription,
            runner_inline=run_task_generate_prescription,
        )

        payload: dict[str, Any] = {"task_id": task_id}
        run_id = _lookup_run_id_sync(task_id)
        if run_id:
            payload["run_id"] = run_id
        return payload
    except BusinessException:
        raise
    except Exception as exc:
        logger.exception("UAV start_prescription failed task_id=%s", task_id)
        try:
            progress_manager.fail(task_id, str(exc))
        except Exception:
            pass
        shutil.rmtree(input_dir, ignore_errors=True)
        raise BusinessException.of(ErrorCode.INTERNAL_ERROR, str(exc)) from exc


def get_progress(task_id: str, *, include_extensions: bool = False) -> dict[str, Any]:
    stat = progress_manager.get(task_id)
    if not stat:
        raise BusinessException.of(ErrorCode.NOT_FOUND, "任务不存在，请确认 task_id")


    run_status = RunStatus.from_legacy(stat.get("status"))
    status_out = run_status.to_normalized().code

    if status_out == NormalizedStatus.FINISHED.code:
        msg = stat.get("message") or "✅ 处方生成已完成！"
    elif status_out == NormalizedStatus.ERROR.code:
        msg = "处方生成失败，请稍后重试。"
    elif status_out == NormalizedStatus.QUEUED.code:
        pct = int(stat.get("progress", 0) or 0)
        msg = stat.get("message", f"任务排队中 ({pct}%)")
    else:
        pct = int(stat.get("progress", 0) or 0)
        msg = stat.get("message", f"处方计算中 ({pct}%)")

    start_time = stat.get("start_time", time.time())
    elapsed = round(time.time() - float(start_time), 1)
    current_idx = int(stat.get("current_stage_idx", 0) or 0)

    raw_result = stat.get("result")
    compact_result = (
        _build_compact_result_view(raw_result)
        if status_out == NormalizedStatus.FINISHED.code and raw_result
        else raw_result
    )
    if status_out == NormalizedStatus.FINISHED.code and raw_result and include_extensions:
        compact_result = {
            **(compact_result if isinstance(compact_result, dict) else {}),
            "extensions": raw_result,
        }

    payload: dict[str, Any] = {
        "task_id": task_id,
        "status": status_out,
        "normalized_status": status_out,
        "pct": stat.get("progress", 0),
        "message": msg,
        "msg": msg,
        "elapsed_seconds": elapsed,
        "stages": _build_stages(status_out, current_idx),
        "logs": stat.get("logs", []),
        "error": stat.get("error"),
        "result": compact_result,
    }

    run_id = _lookup_run_id_sync(task_id)
    if run_id:
        payload["runId"] = run_id
        payload["run_id"] = run_id

    return payload


def resolve_download_zip_path(task_path: str) -> Path:
    from utils.file_utils import build_zip_from_files, force_group_sidecars

    out_dir = _ensure_task_output_dir_rel(task_path)
    force_group_sidecars(out_dir)

    zip_name = "project_all.zip"
    zip_abs = os.path.join(out_dir, zip_name)

    if not os.path.isfile(zip_abs):
        rels: list[str] = []
        for root, _, files in os.walk(out_dir):
            for fn in files:
                if fn.lower().endswith(".zip"):
                    continue
                abs_p = os.path.join(root, fn)
                if not os.path.isfile(abs_p):
                    continue
                rels.append(os.path.relpath(abs_p, out_dir).replace("\\", "/"))
        if not rels:
            raise BusinessException.of(ErrorCode.NOT_FOUND, "没有可打包的文件")
        build_zip_from_files(out_dir, rels, zip_abs)

    return Path(zip_abs)


async def probe_health() -> dict[str, Any]:
    """对外探活：仅 ok / 组件就绪，不暴露 error 原文。"""
    from config.deps import probe_uav_pg

    pg_ok = False
    try:
        persistence = await probe_uav_pg()
        pg_ok = bool(persistence.get("ok") or persistence.get("pg")) if isinstance(persistence, dict) else False
    except Exception:
        pg_ok = False

    rq_ok = False
    try:
        rq = probe_uav_rq()
        rq_ok = bool(rq.get("ok")) if isinstance(rq, dict) else False
    except Exception:
        rq_ok = False

    return {
        "ok": pg_ok,
        "persistence": {"ok": pg_ok},
        "rq": {"ok": rq_ok},
    }


def preview_prescription(image_path: str, **kwargs: Any) -> Any:
    """门面：处方预览（扩展路由用）。"""
    from algorithm.uav.prescription import (
        preview_prescription as _impl,
    )

    return _impl(image_path, **kwargs)


def multispectral_diagnosis(**kwargs: Any) -> Any:
    """门面：多光谱诊断（扩展路由用）。"""
    from algorithm.uav.prescription import (
        multispectral_diagnosis as _impl,
    )

    return _impl(**kwargs)


def generate_analysis_report_from_stats(*, result: dict, stats: dict, output_dir: str) -> dict:
    """门面：任务报告生成（扩展路由用）。"""
    from algorithm.uav.prescription import (
        generate_analysis_report_from_stats as _impl,
    )

    return _impl(result=result, stats=stats, output_dir=output_dir)


def merge_single_bands_to_multiband(saved_paths: dict[str, str], merged_path: str) -> tuple[str, Any]:
    """门面：单波段合并为多波段（路由勿直耦 utils.file_utils）。"""
    from utils.file_utils import (
        merge_single_bands_to_multiband as _impl,
    )

    return _impl(saved_paths, merged_path)


def force_group_sidecars(out_dir: str) -> None:
    """门面：补齐分组 sidecar。"""
    from utils.file_utils import force_group_sidecars as _impl

    _impl(out_dir)


def build_zip_from_files(out_dir: str, rels: list[str], zip_abs: str) -> None:
    """门面：按相对路径列表打包 ZIP。"""
    from utils.file_utils import build_zip_from_files as _impl

    _impl(out_dir, rels, zip_abs)


def build_route_deps(*, app: Any = None) -> dict[str, Any]:
    """门面：组装扩展路由注入字典（实现已并入本模块）。"""
    from config.uav_config import (
        BASE_DIR,
        INDEX_HTML_PATH,
        INPUT_BASE,
        OUTPUT_BASE,
        TMP_ROOT,
    )

    mvp_tag = "MVP核心接口"

    def pm():
        state_pm = getattr(getattr(app, "state", None), "progress_manager", None)
        if state_pm is not None:
            return state_pm
        try:
            app.state.progress_manager = progress_manager
        except Exception:
            pass
        return progress_manager

    input_base_str = str(INPUT_BASE)
    output_base_str = str(OUTPUT_BASE)
    tmp_root_str = str(TMP_ROOT)

    return {
        "mvp_tag": mvp_tag,
        "internal_tag": mvp_tag,
        "base_dir": BASE_DIR,
        "base_dir_getter": lambda: str(BASE_DIR),
        "index_html_path_getter": lambda: str(INDEX_HTML_PATH),
        "output_base_getter": lambda: str(OUTPUT_BASE),
        "input_base_getter": lambda: input_base_str,
        "tmp_root_getter": lambda: tmp_root_str,
        "progress_manager": progress_manager,
        "pm_getter": pm,
        "begin_uav_persist_run": _begin_uav_persist_run,
        "enqueue_generate_prescription": enqueue_generate_prescription,
        "run_task_generate_prescription_getter": lambda: run_task_generate_prescription,
        "run_task_generate_prescription_inline_getter": lambda: _run_task_generate_prescription,
        "save_upload_file_async": _save_upload_file_async,
        "to_float_or_none": _to_float_or_none,
        "collect_named_band_uploads_async": _collect_named_band_uploads_async,
        "resolve_user_path": _resolve_user_path,
        "is_path_allowed": _is_path_allowed,
        "uav_sidecar_from_progress_stat_getter": lambda: _uav_sidecar_from_progress_stat,
        "uav_sidecar_lookup_for_task_getter": lambda: _uav_sidecar_lookup_for_task,
        "build_compact_result_view_getter": lambda: _build_compact_result_view,
        "validate_report_info_getter": lambda: _validate_report_info,
        "output_rel_getter": lambda: _output_rel,
        "download_url_getter": lambda: _download_url,
        "normalize_task_rel_path_getter": lambda: _normalize_task_rel_path,
        "ensure_task_output_dir_rel_getter": lambda: _ensure_task_output_dir_rel,
        "load_manifest_index_from_metadata_getter": lambda: _load_manifest_index_from_metadata,
        "manifest_rel_getter": lambda: _manifest_rel,
        "output_base_str": output_base_str,
    }


import logging
import os
from typing import Any

from fastapi.staticfiles import StaticFiles

from config.uav_config import RESOURCES_DIR

_CESIUM_VENDOR_SUBPATH = 'vendor/cesium'


def _resolve_cesium_root(module_base_dir: str) -> str:
    """Offline Cesium lives at src/resources/libs/cesium-1.141 (shared across modules)."""
    base = os.path.realpath(module_base_dir)
    expected = os.path.realpath(str(RESOURCES_DIR.parent / 'libs' / 'cesium-1.141'))
    legacy = os.path.realpath(os.path.join(base, '..', 'libs', 'cesium-1.141'))
    for candidate in (expected, legacy):
        if os.path.isdir(candidate):
            return candidate
    return expected


def resolve_uav_favicon_path(module_base_dir: str) -> str | None:
    """Resolve favicon.png across P1 assets layout and legacy paths."""
    candidates = (
        os.path.join(module_base_dir, "assets", "static", "favicon.png"),
        os.path.join(module_base_dir, "static", "favicon.png"),
        os.path.join(module_base_dir, "web_static", "favicon.png"),
    )
    for path in candidates:
        if os.path.isfile(path):
            return path
    return resolve_uav_icon_path(module_base_dir)


def resolve_uav_style_css_path(module_base_dir: str) -> str | None:
    """Resolve style.css across P1 assets layout and legacy paths."""
    candidates = (
        os.path.join(module_base_dir, "assets", "static", "style.css"),
        os.path.join(module_base_dir, "static", "style.css"),
        os.path.join(module_base_dir, "web_static", "style.css"),
    )
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def resolve_uav_icon_path(module_base_dir: str) -> str | None:
    """Resolve favicon / rice icon across assets layout and legacy paths."""
    candidates = (
        os.path.join(module_base_dir, "assets", "images", "icon", "rice.png"),
        os.path.join(module_base_dir, "icon", "rice.png"),
        os.path.join(module_base_dir, "resources", "icon", "rice.png"),
    )
    satellite_fallback = os.path.join(
        module_base_dir,
        "..",
        "satellite",
        "assets",
        "images",
        "icon",
        "rice.png",
    )
    rgb_fallback = os.path.join(
        module_base_dir,
        "..",
        "rgb_fertilizer",
        "assets",
        "images",
        "icon",
        "rice.png",
    )
    candidates = (*candidates, os.path.normpath(satellite_fallback), os.path.normpath(rgb_fallback))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def resolve_uav_resource_path(module_base_dir: str, resource_path: str) -> str | None:
    """
    Resolve /resources/{path} with P1 assets layout and legacy fallbacks.

    Maps:
    - vendor/*     -> assets/vendor/*
    - icon/*       -> assets/images/icon/*
    - input/* etc  -> unchanged under module root
    """
    rel = str(resource_path or "").replace("\\", "/").strip().lstrip("/")
    if not rel or ".." in rel.split("/"):
        return None

    base = os.path.realpath(module_base_dir)
    candidates: list[str] = []

    if rel.startswith("vendor/"):
        candidates.append(os.path.join(base, "assets", rel))
    elif rel.startswith("icon/"):
        candidates.append(os.path.join(base, "assets", "images", rel))

    candidates.append(os.path.join(base, rel))

    for path in candidates:
        real = os.path.realpath(path)
        if not real.startswith(base + os.sep) and real != base:
            continue
        if os.path.isfile(real):
            return real
    return None


def register_uav_web_assets(app: Any, module_base_dir: str | None = None, logger: logging.Logger | None = None) -> None:
    """
    挂载 UAV Demo 公共静态目录：
    - GET /assets/static/*          页面 JS/CSS
    - GET /assets/vendor/cesium/*   离线 Cesium（物理目录在 resources/libs/cesium-1.141）
    - GET /assets/pages/index.html、/assets/images/icon/*

    始终使用 ``config.uav_config.RESOURCES_DIR``，避免统一服务加载时 flat ``config`` 串模块。
    """
    log = logger or get_logger(__name__)
    base = os.path.realpath(str(RESOURCES_DIR))
    if module_base_dir:
        alt = os.path.realpath(module_base_dir)
        if alt != base:
            log.warning(
                "[STATIC] ignore module_base_dir=%s; using RESOURCES_DIR=%s",
                alt,
                base,
            )
    assets_root = os.path.realpath(os.path.join(base, "assets"))
    cesium_root = _resolve_cesium_root(base)

    for sub in ("pages", "static", "vendor", "images"):
        os.makedirs(os.path.join(assets_root, sub), exist_ok=True)

    if os.path.isdir(cesium_root):
        app.mount(
            f'/assets/{_CESIUM_VENDOR_SUBPATH}',
            StaticFiles(directory=cesium_root),
            name='uav_assets_cesium',
        )
        log.info('[STATIC] /assets/%s -> %s', _CESIUM_VENDOR_SUBPATH, cesium_root)
    else:
        log.warning('[STATIC] Cesium vendor not found: %s', cesium_root)

    if os.path.isdir(assets_root):
        app.mount(
            "/assets",
            StaticFiles(directory=assets_root),
            name="uav_assets",
        )
        log.info("[STATIC] /assets -> %s", assets_root)
    else:
        log.warning("[STATIC] UAV assets dir not found: %s", assets_root)


def default_cesium_base_url(mount_prefix: str = '/uav') -> str:
    prefix = str(mount_prefix or '').rstrip('/')
    return f'{prefix}/assets/{_CESIUM_VENDOR_SUBPATH}/'


import logging
import os
import threading
from typing import Any, Callable

from config.uav_config import TASK_QUEUE_NAME


QUEUE_NAME = TASK_QUEUE_NAME


def _get_redis_url() -> str | None:
    from config.application_config import get_application_config

    url = get_application_config().redis_url()
    return url or None


def _use_uav_rq() -> bool:
    """Opt-in：走 Redis RQ（需另启 scripts/run-uav-rq-worker.ps1）。默认关闭 —— 对齐卫星/RGB。"""
    return str(os.environ.get("USE_UAV_RQ", "0")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _use_inprocess_task_queue() -> bool:
    """默认同进程线程；仅 USE_UAV_RQ=1 时为 False。

    兼容旧开关：USE_INPROCESS_TASK_QUEUE=1 仍强制同进程。
    """
    if str(os.environ.get("USE_INPROCESS_TASK_QUEUE", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        return True
    return not _use_uav_rq()


def _use_rq() -> bool:
    return _use_uav_rq() and _get_redis_url() is not None


def _require_redis_queue() -> bool:
    """When enabled, forbid in-process fallback for heavy RX jobs."""
    return str(os.environ.get("REQUIRE_REDIS_QUEUE", "0")).strip().lower() in {"1", "true", "yes", "on"}


def _start_inprocess_thread(*, runner, args: tuple, runner_kwargs: dict | None = None) -> None:
    threading.Thread(
        target=runner,
        args=args,
        kwargs=runner_kwargs or {},
        daemon=True,
    ).start()


def _dispatch_background_job(
    *,
    task_id: str,
    runner: Callable[..., Any],
    inprocess_runner: Callable[..., Any],
    args: tuple,
    runner_kwargs: dict | None = None,
    queue_label: str = "task",
) -> str:
    """默认同进程线程；仅当 USE_UAV_RQ=1 时走独立 RQ（对齐卫星）。"""
    runner_kwargs = runner_kwargs or {}

    if not _use_uav_rq():
        logger.info("%s %s dispatch=inprocess (default)", queue_label, task_id)
        _start_inprocess_thread(runner=inprocess_runner, args=args, runner_kwargs=runner_kwargs)
        return task_id

    url = _get_redis_url()
    if url:
        try:
            from redis import Redis  # type: ignore
            from rq import Queue  # type: ignore

            conn = Redis.from_url(url, socket_connect_timeout=3, socket_timeout=5, decode_responses=False)
            conn.ping()
            q = Queue(name=QUEUE_NAME, connection=conn)
            job_timeout = min(
                max(int(os.environ.get("RQ_JOB_TIMEOUT", os.environ.get("RQ_DEFAULT_TIMEOUT", "3600"))), 60),
                24 * 60 * 60,
            )
            q.enqueue(
                runner,
                *args,
                job_id=task_id,
                job_timeout=job_timeout,
                result_ttl=86400,
                failure_ttl=86400,
                **runner_kwargs,
            )
            logger.info("%s %s enqueued via RQ", queue_label, task_id)
            return task_id
        except Exception as exc:
            if _require_redis_queue():
                raise RuntimeError(f"[REDIS_REQUIRED] {queue_label} {task_id} RQ enqueue failed: {exc}") from exc
            logger.warning(
                "%s %s RQ enqueue failed (%s); fallback to in-process thread",
                queue_label,
                task_id,
                exc,
            )

    if _require_redis_queue():
        raise RuntimeError("[REDIS_REQUIRED] 未配置 spring.data.redis，且 REQUIRE_REDIS_QUEUE=1，已拒绝进程内回退执行。")

    if not url:
        logger.warning("Redis 未配置，%s %s 使用进程内线程回退执行。", queue_label, task_id)
    else:
        logger.warning("Redis 不可用，%s %s 使用进程内线程回退执行。", queue_label, task_id)
    _start_inprocess_thread(runner=inprocess_runner, args=args, runner_kwargs=runner_kwargs)
    return task_id


def enqueue_generate_prescription(
    *,
    task_id: str,
    params: dict[str, Any],
    img_path: str,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, Any] | None = None,
    runner: Callable[..., Any],
    runner_inline: Callable[..., Any] | None = None,
) -> str:
    """Enqueue prescription generation.

    runner: RQ worker entrypoint (import-safe, no web_app side effects).
    runner_inline: optional fallback runner for in-process execution.
    Returns: job id (string). For compatibility we return ``task_id``.
    """
    inprocess_runner = runner_inline or runner
    return _dispatch_background_job(
        task_id=task_id,
        runner=runner,
        inprocess_runner=inprocess_runner,
        args=(task_id, params, img_path),
        runner_kwargs={"keep_input_file": keep_input_file, "path_mode_meta": path_mode_meta},
        queue_label="prescription",
    )


def run_generate_prescription_inline(
    *,
    task_id: str,
    params: dict[str, Any],
    img_path: str,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, Any] | None = None,
    runner: Callable[..., Any],
) -> Any:
    """Synchronous execution helper (used by tests or CLI)."""

    return runner(
        task_id,
        params,
        img_path,
        keep_input_file=keep_input_file,
        path_mode_meta=path_mode_meta,
    )


from typing import Any

def _count_workers_for_queue(conn: Any, queue_name: str) -> int | None:
    try:
        from rq import Worker  # type: ignore

        count = 0
        for worker in Worker.all(connection=conn):
            names: list[str] = []
            if hasattr(worker, "queue_names"):
                try:
                    names = list(worker.queue_names() or [])
                except Exception:
                    names = []
            if not names and getattr(worker, "queues", None):
                names = [q.name for q in worker.queues]
            if queue_name in names:
                count += 1
        return count
    except Exception:
        return None


def _build_worker_hint(
    *,
    use_inprocess: bool,
    redis_configured: bool,
    redis_reachable: bool,
    queue_name: str,
    queue_depth: int | None,
    workers_for_queue: int | None,
) -> str:
    if use_inprocess:
        return (
            "当前为进程内线程模式（默认；与卫星/RGB 对齐），无需单独启动 RQ Worker。"
            "生产拆 RQ 时请设 USE_UAV_RQ=1 并运行 scripts/run-uav-rq-worker.ps1。"
        )
    if not redis_configured:
        return (
            "未配置 spring.data.redis；任务将回退为进程内线程执行。"
            "本地开发可设 USE_INPROCESS_TASK_QUEUE=1。"
        )
    if not redis_reachable:
        return (
            "Redis 不可达；任务将回退进程内线程（除非 REQUIRE_REDIS_QUEUE=1）。"
            "请检查 Redis，或在 application.yml 开启 task.use-inprocess-queue。"
        )
    if workers_for_queue == 0:
        return (
            f"未检测到监听队列「{queue_name}」的 RQ Worker。"
            "请另开终端运行 scripts/run-uav-rq-worker.ps1，"
            "或在 application.yml 设置 task.use-inprocess-queue: true。"
        )
    depth = int(queue_depth or 0)
    if depth > 0:
        return (
            f"队列「{queue_name}」积压 {depth} 条任务；"
            f"{workers_for_queue} 个 Worker 处理中。"
        )
    return f"RQ 就绪：{workers_for_queue} 个 Worker 监听「{queue_name}」。"


def probe_uav_rq() -> dict[str, Any]:
    """Sync probe for /api/health — queue depth and worker guidance."""
    use_inprocess = _use_inprocess_task_queue()
    redis_url = _get_redis_url()
    queue_name = QUEUE_NAME

    result: dict[str, Any] = {
        "mode": "inprocess" if use_inprocess else "rq",
        "use_inprocess": use_inprocess,
        "queue_name": queue_name,
        "redis_configured": bool(redis_url),
        "redis_reachable": False,
        "queue_depth": None,
        "workers_for_queue": None,
        "worker_hint": "",
    }

    if use_inprocess:
        result["worker_hint"] = _build_worker_hint(
            use_inprocess=True,
            redis_configured=bool(redis_url),
            redis_reachable=False,
            queue_name=queue_name,
            queue_depth=None,
            workers_for_queue=None,
        )
        return result

    if not redis_url:
        result["mode"] = "fallback"
        result["worker_hint"] = _build_worker_hint(
            use_inprocess=False,
            redis_configured=False,
            redis_reachable=False,
            queue_name=queue_name,
            queue_depth=None,
            workers_for_queue=None,
        )
        return result

    try:
        from redis import Redis  # type: ignore
        from rq import Queue  # type: ignore

        conn = Redis.from_url(
            redis_url,
            socket_connect_timeout=3,
            socket_timeout=5,
            decode_responses=False,
        )
        conn.ping()
        result["redis_reachable"] = True
        queue = Queue(name=queue_name, connection=conn)
        result["queue_depth"] = int(queue.count)
        workers = _count_workers_for_queue(conn, queue_name)
        result["workers_for_queue"] = workers if workers is not None else 0
        result["worker_hint"] = _build_worker_hint(
            use_inprocess=False,
            redis_configured=True,
            redis_reachable=True,
            queue_name=queue_name,
            queue_depth=result["queue_depth"],
            workers_for_queue=result["workers_for_queue"],
        )
    except Exception:
        result["mode"] = "fallback"
        result["worker_hint"] = _build_worker_hint(
            use_inprocess=False,
            redis_configured=True,
            redis_reachable=False,
            queue_name=queue_name,
            queue_depth=None,
            workers_for_queue=None,
        )

    return result


import logging
import os
from typing import Any

from algorithm.uav.prescription import generate_analysis_report_from_stats
from utils.file_utils import build_zip_from_files, force_group_sidecars


try:
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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


def _output_abs(path: str | None) -> str:
    if not path:
        return ''
    return os.path.realpath(os.path.abspath(path))


def _collect_rels_for_project_zip(out_dir_abs: str) -> list[str]:
    rels: list[str] = []
    for root, _, files in os.walk(out_dir_abs):
        for fn in files:
            if fn.lower().endswith('.zip'):
                continue
            abs_p = os.path.join(root, fn)
            if os.path.isfile(abs_p):
                rels.append(os.path.relpath(abs_p, str(out_dir_abs)).replace('\\', '/'))
    return sorted(set(rels))


def _collect_rels_for_rasters_zip(out_dir_abs: str) -> list[str]:
    # High-definition rasters bundle: only TIF/TIFF + common sidecars, plus preview PNGs.
    keep_ext = {'.tif', '.tiff', '.tfw', '.prj', '.cpg', '.dbf', '.shp', '.shx', '.png', '.json', '.csv', '.txt'}
    rels: list[str] = []
    for root, _, files in os.walk(out_dir_abs):
        for fn in files:
            low = fn.lower()
            if low.endswith('.zip'):
                continue
            ext = os.path.splitext(low)[1]
            if ext not in keep_ext:
                continue
            abs_p = os.path.join(root, fn)
            if os.path.isfile(abs_p):
                rels.append(os.path.relpath(abs_p, str(out_dir_abs)).replace('\\', '/'))
    return sorted(set(rels))


def _ensure_zip(out_dir_abs: str, zip_name: str, rels: list[str]) -> str | None:
    if not out_dir_abs or not os.path.isdir(out_dir_abs):
        return None
    if not rels:
        return None
    zip_abs = os.path.join(out_dir_abs, zip_name)
    try:
        if not os.path.isfile(zip_abs):
            build_zip_from_files(out_dir_abs, rels, zip_abs)
        return zip_abs if os.path.isfile(zip_abs) else None
    except Exception as e:
        logger.warning('[pregenerate] %s failed: %s', zip_name, e)
        return None


def _register_runtime_output(result_payload: dict[str, Any], path: str | None, name: str) -> None:
    """Register orchestration artifacts (PDF/ZIP) into the same outputs manifest contract."""
    if not path:
        return
    abs_path = _output_abs(path)
    if not abs_path:
        return

    outputs = result_payload.setdefault('outputs', [])
    if not isinstance(outputs, list):
        outputs = []
        result_payload['outputs'] = outputs

    out_dir = result_payload.get('output_dir') or (result_payload.get('stats') or {}).get('output_dir') or ''
    out_dir_abs = _output_abs(out_dir) if out_dir else ''
    url_prefix = str(result_payload.get('output_url_prefix') or (result_payload.get('stats') or {}).get('output_url_prefix') or '')

    try:
        rel_path = os.path.relpath(abs_path, out_dir_abs).replace('\\', '/') if out_dir_abs else os.path.basename(abs_path)
    except Exception:
        rel_path = os.path.basename(abs_path)

    entry = {
        'name': name,
        'path': abs_path,
        'rel_path': rel_path,
        'url': f'{url_prefix}{rel_path}' if url_prefix else '',
    }

    replaced = False
    for idx, item in enumerate(outputs):
        if isinstance(item, dict) and item.get('name') == name:
            outputs[idx] = entry
            replaced = True
            break
    if not replaced:
        outputs.append(entry)


def run_task_generate_prescription(
    task_id: str,
    params: dict[str, Any],
    image_path: str,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, str] | None = None,
):
    """RQ worker entrypoint: run the long prescription generation task.

    Responsibilities:
      - Domain (0-90%): generate_prescription
      - Orchestration (90-100%): PDF report + ZIP bundles + optional cleanup

    Web/API layer communicates only through Redis progress_manager.
    """

    def cb(pct: int | None, msg: str, stage_idx: int | None = None):
        progress_manager.update(task_id, progress=pct, message=msg, stage_idx=stage_idx)

    alg_job_id = bypass_create_job(
        algorithm_key="uav_multispectral_fertilizer_prescription",
        caller_task_id=task_id,
        input_summary={"image_path": os.path.basename(image_path or '')},
    )
    bypass_start_job(alg_job_id, external_task_id=task_id)

    try:
        from service.canonical_algorithm_client import run_uav as run_canonical_uav

        output_root = str(params.get("output_root") or "").strip()
        if not output_root:
            raise ValueError("canonical UAV compatibility call requires output_root")
        res = run_canonical_uav(image_path, output_root, params, cb)

        # Ensure sidecar files exist for download pack endpoints.
        try:
            force_group_sidecars(res.get('output_dir') or res.get('stats', {}).get('output_dir'))
        except Exception as e:
            logger.warning('force_group_sidecars failed: %s', e)

        out_dir = res.get('output_dir') or (res.get('stats') or {}).get('output_dir') or ''
        out_dir_abs = _output_abs(out_dir) if out_dir else ''

        from config.application_config import get_application_config

        pregenerate = get_application_config().pregenerate_all_artifacts
        zip_bundles: dict[str, str] = {}

        if pregenerate and out_dir_abs and os.path.isdir(out_dir_abs):
            # 92%: PDF report
            cb(92, '渲染高级农田长势分析报告 (PDF)...', 5)
            try:
                rep_info = generate_analysis_report_from_stats(
                    result=res,
                    stats=(res.get('stats') or {}),
                    output_dir=out_dir_abs,
                )
                if isinstance(rep_info, dict) and rep_info.get('report_path') and os.path.isfile(rep_info['report_path']):
                    zip_bundles['analysis_report_pdf'] = _output_abs(rep_info['report_path'])
            except Exception as e:
                logger.warning('[pregenerate] report failed: %s', e)

            # 96%: project_all.zip (everything except nested zips)
            cb(96, '压缩全部产物及处方图 (生成 ZIP 包)...', 6)
            project_rels = _collect_rels_for_project_zip(out_dir_abs)
            project_zip = _ensure_zip(out_dir_abs, 'project_all.zip', project_rels)
            if project_zip:
                zip_bundles['project_all'] = project_zip

            # 99%: rasters_all.zip (HD rasters bundle)
            cb(99, '生成高清栅格打包 (rasters_all.zip)...', 6)
            rasters_rels = _collect_rels_for_rasters_zip(out_dir_abs)
            rasters_zip = _ensure_zip(out_dir_abs, 'rasters_all.zip', rasters_rels)
            if rasters_zip:
                zip_bundles['rasters_all'] = rasters_zip

        # Keep payload compatible with /api/progress consumers: include stats + outputs
        result_payload: dict[str, Any] = {
            **res,
            'output_dir_abs': out_dir_abs,
            'stats': res.get('stats') or {},
            'outputs': res.get('outputs') or (res.get('stats') or {}).get('outputs') or [],
        }

        # Keep orchestration artifacts in manifest so downstream payload assembly is manifest-driven.
        _register_runtime_output(result_payload, zip_bundles.get('analysis_report_pdf'), 'analysis_report_pdf')
        _register_runtime_output(result_payload, zip_bundles.get('project_all'), 'project_all_zip')
        _register_runtime_output(result_payload, zip_bundles.get('rasters_all'), 'rasters_all_zip')

        # Attach created bundles to payload for UI/manifest consumption (if enabled)
        if zip_bundles:
            result_payload.setdefault('zip_bundles', {})
            # store as abs paths; API can transform to URLs if needed
            result_payload['zip_bundles'].update(zip_bundles)

        if path_mode_meta:
            out_subdir = str(path_mode_meta.get('output_subdir') or '').strip()
            if not out_subdir:
                out_subdir = os.path.basename(os.path.normpath(out_dir_abs)) if out_dir_abs else ''
            result_payload.update({
                'input_file_path_abs': _output_abs(path_mode_meta.get('input_file_path_abs')),
                'requested_output_folder_abs': _output_abs(path_mode_meta.get('requested_output_folder_abs')),
                'output_folder_abs': _output_abs(path_mode_meta.get('requested_output_folder_abs')),
                'output_subdir': out_subdir,
            })

        progress_manager.finish(task_id, result_payload)

        try:
            from service.uav_runs_service import auto_publish_run_wms_sync

            run_id = persist_uav_task_success(task_id, result_payload)
            if run_id is not None:
                auto_publish_run_wms_sync(run_id)
        except Exception as exc:
            logger.warning('[UAV_RX] worker persist success failed task_id=%s: %s', task_id, exc)
            if _uav_persist_required():
                progress_manager.fail(task_id, '结果持久化失败，任务未完成。')
                raise

        # Bypass write: alg schema
        _artifacts = []
        for _btype, _bpath in (result_payload.get('zip_bundles') or {}).items():
            if _bpath and os.path.isfile(_bpath):
                _artifacts.append({
                    "type": _btype,
                    "file_name": os.path.basename(_bpath),
                    "storage_uri": _bpath,
                    "mime_type": "application/zip",
                    "is_primary": _btype in ("project_all", "project_all_zip"),
                })
        _rep_path = (result_payload.get('zip_bundles') or {}).get('analysis_report_pdf')
        if _rep_path and os.path.isfile(_rep_path):
            _artifacts.append({
                "type": "analysis_report_pdf",
                "file_name": os.path.basename(_rep_path),
                "storage_uri": _rep_path,
                "mime_type": "application/pdf",
                "is_primary": True,
            })
        bypass_complete_job(
            alg_job_id,
            algorithm_key="uav_multispectral_fertilizer_prescription",
            task_id=task_id,
            artifacts=_artifacts,
            result_summary={
                "output_dir": out_dir_abs,
                "index_type": result_payload.get("index_type"),
            },
        )
        try:
            if out_dir_abs and os.path.isdir(out_dir_abs):
                _summary = make_summary_json(
                    algorithm_key="uav_multispectral_fertilizer_prescription",
                    alg_job_id=alg_job_id,
                    external_task_id=task_id,
                    result_type="prescription_map",
                    artifacts=_artifacts,
                )
                import json as _json
                with open(os.path.join(out_dir_abs, "summary.json"), "w", encoding="utf-8") as _sf:
                    _json.dump(_summary, _sf, ensure_ascii=False)
        except Exception:
            pass

    except Exception as e:
        logger.exception('Task %s crashed', task_id)
        progress_manager.fail(task_id, str(e))
        try:
            persist_uav_task_failure(task_id, str(e))
        except Exception as exc:
            logger.warning('[UAV_RX] worker persist failure failed task_id=%s: %s', task_id, exc)
        bypass_fail_job(alg_job_id, error_message=str(e), error_code="TASK_CRASHED")
    finally:
        if not keep_input_file:
            pass


import json as _json
import logging
import os
import shutil
import sys
import time
import warnings
from typing import Any, cast

from fastapi import HTTPException, UploadFile


from config.uav_config import (
    INPUT_BASE,
    OUTPUT_BASE,
    OUTPUT_URL_PREFIX,
    RESOURCES_DIR,
    TMP_ROOT,
    load_uav_runtime_settings,
)
from utils.file_utils import build_zip_from_files
from algorithm.uav.prescription import generate_analysis_report_from_stats

from sklearn.exceptions import InconsistentVersionWarning

warnings.filterwarnings("ignore", category=InconsistentVersionWarning)


def _resolve_web_app_attr(name: str, fallback: Any) -> Any:
    """Resolve mutable config from web_app compat module (tests monkeypatch there)."""
    for mod_name in ('web_app', 'service.uav_algorithm_service'):
        mod = sys.modules.get(mod_name)
        if mod is not None and hasattr(mod, name):
            return getattr(mod, name)
    return fallback


def _active_output_base_str() -> str:
    return str(_resolve_web_app_attr('OUTPUT_BASE_STR', OUTPUT_BASE_STR))


def _active_allowed_bases() -> list[Any]:
    return list(_resolve_web_app_attr('ALLOWED_BASES', ALLOWED_BASES))


# 在 TMP_ROOT_STR = str(TMP_ROOT) 下方，加上 INPUT 的初始化
INPUT_BASE_STR = str(INPUT_BASE)
os.makedirs(INPUT_BASE_STR, exist_ok=True)


# 统一资源根目录（Phase A：src/resources/uav）
BASE_DIR = str(RESOURCES_DIR)

# TMP_ROOT 从 config.py 统一管理（可被环境变量覆盖）
TMP_ROOT_STR = str(TMP_ROOT)
os.makedirs(TMP_ROOT_STR, exist_ok=True)

# preview 归类为临时文件 => 放到 tmp/preview
PREVIEW_ROOT = os.path.join(TMP_ROOT_STR, "preview")
os.makedirs(PREVIEW_ROOT, exist_ok=True)

logging.basicConfig(level=logging.INFO)

OUTPUT_BASE.mkdir(parents=True, exist_ok=True)
OUTPUT_BASE_STR = str(OUTPUT_BASE)

# =============================
# Unified API response helpers
# =============================

# =============================
# Unified API response helpers
# =============================
# 已统一走 common.HttpResponse（api / http_routes）；此处不再维护 api_ok/api_err。


async def _begin_uav_persist_run(
    *,
    run_type: str,
    task_id: str,
    params: dict[str, Any],
    tif_path: str | None = None,
) -> None:
    try:
        
        await begin_uav_prescription_run(
            run_type=run_type,
            task_id=task_id,
            params=params,
            tif_path=tif_path,
            app_logger=logger,
        )
    except Exception as exc:
        logger.warning('[UAV_RX] begin persist skipped task_id=%s: %s', task_id, exc)
        if _uav_persist_required():
            raise


async def _uav_sidecar_lookup_for_task(task_id: str) -> dict[str, Any]:
    try:
        from service.uav_runs_service import lookup_run_id_by_task_id

        run_id = await lookup_run_id_by_task_id(task_id)
        if not run_id:
            return {}
        payload: dict[str, Any] = {'runId': run_id}
        try:
            from dao import uav_map_publish_dao as map_dao
            from config.deps import is_pg_available, open_session
            from model.vo.uav.map import row_to_uav_map_service

            if is_pg_available():
                async with open_session() as session:
                    if session is not None:
                        row = await map_dao.get_published_by_run_id(
                            session,
                            run_id=int(run_id),
                            layer_kind='prescription_map',
                        )
                        if row:
                            payload['mapService'] = row_to_uav_map_service(row).model_dump(
                                by_alias=True,
                                mode='json',
                            )
        except Exception as exc:
            logger.debug('[UAV_RX] mapService lookup skipped task_id=%s: %s', task_id, exc)
        return payload
    except Exception as exc:
        logger.debug('[UAV_RX] sidecar lookup failed task_id=%s: %s', task_id, exc)
        return {}


async def _uav_sidecar_from_progress_stat(task_id: str, stat: dict[str, Any]) -> None:
    if stat.get('_uav_sidecar_done'):
        return
    status = str(stat.get('status') or '').lower()
    try:
        if status in {'success', 'succeeded', 'done', 'finished', 'completed'}:
            result = stat.get('result')
            if isinstance(result, dict):
                from service.uav_runs_service import auto_publish_run_wms

                run_id = await persist_uav_task_success_async(task_id, result)
                if run_id is not None:
                    await auto_publish_run_wms(run_id)
                stat['_uav_sidecar_done'] = True
        elif status in {'error', 'failed', 'fail'}:
            message = str(stat.get('error') or stat.get('message') or '任务失败')

            await persist_uav_task_failure_async(task_id, message)
            stat['_uav_sidecar_done'] = True
    except Exception as exc:
        logger.warning('[UAV_RX] progress sidecar failed task_id=%s: %s', task_id, exc)


def _validate_report_info(rep_info, context: str = ''):
    """Validate report generator output for robustness (may return None)."""
    if not isinstance(rep_info, dict):
        if context:
            logger.warning('report info invalid (%s): %r', context, rep_info)
        return None
    report_path = rep_info.get('report_path') or rep_info.get('pdf_path')
    if not report_path or not isinstance(report_path, str):
        if context:
            logger.warning('report path missing (%s): %r', context, rep_info)
        return None
    if not os.path.exists(report_path):
        if context:
            logger.warning('report path not found (%s): %s', context, report_path)
        return None
    rep_info['report_path'] = report_path
    return rep_info

DEFAULT_PORT = int(os.environ.get('SMART_PORT', '18255'))
DEFAULT_HOST = os.environ.get('SMART_HOST', '127.0.0.1')


def _pregenerate_all_artifacts() -> bool:
    from config.application_config import get_application_config

    return bool(get_application_config().pregenerate_all_artifacts)


# 1. 资源根目录（与 config.RESOURCES_DIR 一致）
BASE_DIR = os.path.realpath(str(RESOURCES_DIR))

# 2. 尝试读取环境变量（生产环境下通过 Docker 或 .env 注入）
_env_allowed = os.environ.get('ALLOWED_PATH_BASES', '').strip()

# 兼容不同的路径分隔符
for sep in (';', ','):
    _env_allowed = _env_allowed.replace(sep, ',')
env_paths = [p.strip() for p in _env_allowed.split(',') if p.strip()]

# 3. 🚨 核心改造：使用 os.path.abspath 对所有路径进行强制规范化！
# 这样无论在 Windows 还是 Linux，斜杠方向和盘符大小写都会被统一，彻底杜绝 403 误杀。
if env_paths:
    ALLOWED_PATH_BASES = [os.path.abspath(p) for p in env_paths]
else:
    # 生产/本地免配置默认回退逻辑
    ALLOWED_PATH_BASES = [
        os.path.abspath(str(INPUT_BASE)),
        os.path.abspath(str(OUTPUT_BASE)),
        os.path.abspath(os.path.join(BASE_DIR, 'tests', 'resources')),
    ]

# 为了让你能亲眼看到它到底认了哪些路径，我们加一行打印（排雷神器）
import sys as _sys
try:
    print(f"[INFO] ALLOWED_PATH_BASES: {ALLOWED_PATH_BASES}", flush=True)
except UnicodeEncodeError:
    _sys.stdout.buffer.write(f"[INFO] ALLOWED_PATH_BASES: {ALLOWED_PATH_BASES}\n".encode("utf-8", errors="replace"))


def _normalize_task_rel_path(task_path: str) -> str:
    raw = str(task_path or '').strip().replace('\\', '/')
    if not raw:
        raise HTTPException(status_code=400, detail='task_path 不能为空')
    if raw.startswith(('/', '\\')) or ':' in raw:
        raise HTTPException(status_code=400, detail='task_path 非法')
    parts = [p for p in raw.split('/') if p]
    if not parts or any(p in ('.', '..') for p in parts):
        raise HTTPException(status_code=400, detail='task_path 非法')
    return '/'.join(parts)


def _ensure_task_output_dir_rel(task_path: str) -> str:
    """Resolve and validate a (possibly nested) task output directory under OUTPUT_BASE."""
    rel = _normalize_task_rel_path(task_path)
    base = os.path.realpath(_active_output_base_str())
    candidate = os.path.realpath(os.path.join(base, rel))
    try:
        if os.path.commonpath([base, candidate]) != base:
            raise HTTPException(status_code=403, detail='路径越界')
    except ValueError:
        raise HTTPException(status_code=403, detail='路径越界')
    if not os.path.isdir(candidate):
        raise HTTPException(status_code=404, detail=f'输出目录不存在: {rel}')
    return candidate


def _ensure_task_output_dir(task_basename: str) -> str:
    return _ensure_task_output_dir_rel(task_basename)


def _normalize_whitelist(paths):
    cleaned = []
    for raw in paths:
        abs_p = os.path.realpath(os.path.abspath(raw))
        if not abs_p.endswith(os.sep):
            abs_p += os.sep
        cleaned.append(os.path.normcase(abs_p))
    return cleaned


ALLOWED_BASES = _normalize_whitelist(ALLOWED_PATH_BASES)


def _is_path_allowed(user_path: str) -> bool:
    resolved = os.path.normcase(_resolve_user_path(user_path))
    # 🚨 核心修复：给被检查的路径自动补齐末尾斜杠，防止精确匹配目录时被误杀
    if not resolved.endswith(os.sep):
        resolved += os.sep
    return any(resolved.startswith(base) for base in _active_allowed_bases())


def _resolve_user_path(user_path: str) -> str:
    return os.path.realpath(os.path.abspath(os.path.expanduser(user_path)))


def _build_manifest_index(result: dict | None):
    result = result or {}
    stats = result.get('stats') or {}
    manifest = result.get('outputs') or stats.get('outputs') or []
    index = {item.get('name'): item for item in manifest if item.get('name')}
    return index, stats


def _load_manifest_index_from_metadata(out_dir: str) -> dict:
    """Load outputs-manifest index from output_dir/metadata.json (best-effort).

    Some download endpoints are manifest-driven. When only an output directory is
    available (no in-memory `result`), we load metadata.json to reconstruct the
    outputs index.
    """
    meta_path = os.path.join(out_dir, 'metadata.json')
    if not os.path.isfile(meta_path):
        return {}
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = _json.load(f)
    except Exception:
        return {}
    idx, _stats = _build_manifest_index(meta)
    return idx


def _output_abs(path: str | None) -> str:
    """绝对路径（规范化）。"""
    if not path:
        return ''
    return os.path.realpath(os.path.abspath(path))


def _output_rel(path: str | None) -> str:
    """相对 OUTPUT_BASE 的路径（用于 /download），越界返回空串。"""
    if not path:
        return ''
    abs_p = _output_abs(path)
    base = os.path.realpath(_active_output_base_str())
    try:
        rel = os.path.relpath(abs_p, base).replace('\\', '/')
    except Exception:
        return ''
    # 越界保护：不允许 ../ 以及绝对/UNC
    if rel.startswith('..') or rel.startswith('/') or rel.startswith('\\'):
        return ''
    return rel


def _download_url(rel: str | None) -> str:
    """Build a public download URL from a rel path (relative to OUTPUT_BASE)."""
    if not rel:
        return ''
    rel_clean = str(rel).lstrip('/').replace('\\', '/')
    # 保证前缀带且仅带一个尾随 '/'
    prefix = (OUTPUT_URL_PREFIX or '/').rstrip('/') + '/'
    return prefix + rel_clean


# 兼容旧名字（如果其他地方还在调用）
_rel_to_base = _output_rel


def _manifest_abs(index: dict, name: str, fallback: str | None = None) -> str:
    entry = index.get(name)
    abs_path = entry.get('path') if entry else None
    return _output_abs(abs_path or fallback)


def _manifest_rel(index: dict, name: str, fallback: str | None = None) -> str:
    entry = index.get(name)
    abs_path = entry.get('path') if entry else None
    rel = _output_rel(abs_path) if abs_path else ''
    if rel:
        return rel
    if fallback:
        if os.path.isabs(str(fallback)):
            return _output_rel(str(fallback))
        return str(fallback).replace('\\', '/')
    return ''


def _manifest_url(index: dict, name: str, fallback: str | None = None) -> str:
    entry = index.get(name)
    url = entry.get('url') if entry else None
    return url or (fallback or '')

def _collect_download_payload(result: dict[str, Any]) -> tuple[Any, Any, Any]:
    """
    Build payload pieces for progress/result.

    Returns:
      extra: flat fields (including *_abs)
      download_groups: download urls (if under OUTPUT_BASE)
      zip_bundles: zip bundles (may be empty if not created)
    """
    manifest_index, stats = _build_manifest_index(result)

    # output dir (may be abs already)
    out_dir = result.get('output_dir') or stats.get('output_dir') or ''
    out_dir_abs = _output_abs(out_dir) if out_dir else ''
    out_dir_rel = _output_rel(out_dir_abs) if out_dir_abs else ''
    out_dir_url = _download_url(out_dir_rel) if out_dir_rel else ''

    # Never leak absolute output_dir in API payload; keep it strictly relative when possible
    out_dir_public = out_dir_rel or (out_dir.replace('\\', '/') if isinstance(out_dir, str) else '')

    # zip bundles: first read from manifest, then normalize legacy payload keys.
    zip_manifest_names = {
        'project_all': 'project_all_zip',
        'rasters_all': 'rasters_all_zip',
        'meta_bundle': 'meta_bundle_zip',
        'prescription_bundle': 'prescription_bundle_zip',
    }
    zip_bundles: dict[str, str] = {}
    for public_name, manifest_name in zip_manifest_names.items():
        zip_bundles[public_name] = _manifest_url(manifest_index, manifest_name, '')

    legacy_zip = cast(dict[str, Any], (result.get('zip_bundles') or stats.get('zip_bundles') or {}))
    for public_name in zip_manifest_names:
        if zip_bundles.get(public_name):
            continue
        raw_val = legacy_zip.get(public_name) or legacy_zip.get(f'{public_name}_zip') or ''
        if raw_val:
            zip_bundles[public_name] = _download_url(_output_rel(str(raw_val)))

    # Ensure expected keys exist even if zip files haven't been created yet
    for _k in ("project_all", "rasters_all", "meta_bundle", "prescription_bundle"):
        if _k not in zip_bundles:
            zip_bundles[_k] = ''

    # Core rasters resolve only from manifest entries.
    rice_n_abs = _manifest_abs(manifest_index, 'rice_n_requirement_tif', None)
    rice_f_abs = _manifest_abs(manifest_index, 'rice_fertilizer_prescription_tif', None)
    fert_overlay_abs = _manifest_abs(manifest_index, 'fertilizer_overlay_png', None)

    # other variants (optional)
    rice_f_quick_abs = _manifest_abs(manifest_index, 'rice_fertilizer_prescription_tif_quick', None)
    rice_f_gq_abs = _manifest_abs(manifest_index, 'rice_fertilizer_prescription_tif_gq', None)
    rice_f_10mb_abs = _manifest_abs(manifest_index, 'rice_fertilizer_prescription_tif_10mb', None)

    # -----------------------------
    # Build abs fields (core)
    # -----------------------------
    rice_n_rel = _output_rel(rice_n_abs)
    rice_f_rel = _output_rel(rice_f_abs)
    fert_overlay_rel = _output_rel(fert_overlay_abs)

    extra_abs = {
        # Core “compat” fields (older clients may read these)
        'fertilizer_n_tif_abs': rice_n_abs,
        'fertilizer_f_tif_abs': rice_f_abs,

        # Core “rice_*” fields (recommended)
        'rice_n_requirement_tif_abs': rice_n_abs,
        'rice_fertilizer_prescription_tif_abs': rice_f_abs,

        # Optional variants
        'rice_fertilizer_prescription_tif_quick_abs': rice_f_quick_abs,
        'rice_fertilizer_prescription_tif_gq_abs': rice_f_gq_abs,
        'rice_fertilizer_prescription_tif_10mb_abs': rice_f_10mb_abs,

        # Output directory traceability
        'output_dir_abs': out_dir_abs,
        'output_dir_rel': out_dir_rel,
        'output_dir_url': out_dir_url,
    }

    # -----------------------------
    # Build rel/url groups (only if under OUTPUT_BASE)
    # -----------------------------
    # 专题图只从 manifest 读取；允许在不同 manifest name 之间兼容。
    agb_png_rel = _manifest_rel(
        manifest_index,
        'agb_visualization_png',
        _manifest_rel(manifest_index, 'agb_thematic_png'),
    )
    pnc_png_rel = _manifest_rel(
        manifest_index,
        'pnc_visualization_png',
        _manifest_rel(manifest_index, 'pnc_thematic_png'),
    )
    nni_png_rel = _manifest_rel(
        manifest_index,
        'nni_visualization_png',
        _manifest_rel(manifest_index, 'nni_thematic_png'),
    )
    cluster_png_rel = _manifest_rel(
        manifest_index,
        'cluster_visualization_png',
        _manifest_rel(manifest_index, 'cluster_thematic_png'),
    )

    download_groups = {
        'rasters': {
            'rice_n_requirement_tif_url': _download_url(rice_n_rel),
            'rice_fertilizer_prescription_tif_url': _download_url(rice_f_rel),
            'rice_fertilizer_prescription_tif_10mb_url': _download_url(_output_rel(rice_f_10mb_abs)),
            'fertilizer_overlay_png_url': _download_url(fert_overlay_rel),
            'fertilizer_tif_url': _download_url(_manifest_rel(manifest_index, 'fertilizer_tif')),
            'agb_tif_url': _download_url(_manifest_rel(manifest_index, 'agb_tif')),
            'pnc_tif_url': _download_url(_manifest_rel(manifest_index, 'pnc_tif')),
            'nni_tif_url': _download_url(_manifest_rel(manifest_index, 'nni_tif')),
            'cluster_labels_tif_url': _download_url(_manifest_rel(manifest_index, 'cluster_labels_tif')),
        },
        # Stable main prescription output contract (security tests rely on it)
        'prescription_main': {
            'tif_rel': rice_f_rel,
            'tif_url': _download_url(rice_f_rel),
            'tif_gq_rel': _output_rel(rice_f_gq_abs),
            'tif_gq_url': _download_url(_output_rel(rice_f_gq_abs)),
            'tif_10mb_rel': _output_rel(rice_f_10mb_abs),
            'tif_10mb_url': _download_url(_output_rel(rice_f_10mb_abs)),
            # N requirement (historical field name: n_tif_*)
            'n_tif_rel': rice_n_rel,
            'n_tif_url': _download_url(rice_n_rel),
            'n_tif_10mb_rel': '',
            'n_tif_10mb_url': '',
            # Keep newer explicit naming too
            'nreq_tif_rel': rice_n_rel,
            'nreq_tif_url': _download_url(rice_n_rel),
            'overlay_png_rel': fert_overlay_rel,
            'overlay_png_url': _download_url(fert_overlay_rel),
        },
        'meta': {
            'metadata_url': _download_url(_manifest_rel(manifest_index, 'metadata_json')),
            'analysis_report_url': _download_url(_manifest_rel(manifest_index, 'analysis_report_pdf')),
        },
        'zips': zip_bundles,
    }

    # -----------------------------
    # extra fields (keep existing if you had more)
    # -----------------------------
    extra = {
        **extra_abs,
        # Keep any existing legacy fields if present
        'output_dir': out_dir_public,
    }
    # NOTE: 保持单一 download_groups 结构；历史上此处曾误重复定义。
    return extra, download_groups, zip_bundles


def _ensure_progress_stats_contract(
    stats: dict[str, Any] | None,
    *,
    output_dir_rel: str,
    output_dir_abs: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Normalize key stats fields that frontend and integrators depend on."""
    normalized = dict(stats or {})

    # Keep map positioning contract stable even for edge outputs.
    if 'bounds' not in normalized:
        normalized['bounds'] = []

    if 'prescription_min' not in normalized:
        normalized['prescription_min'] = normalized.get('fertilizer_min')
    if 'prescription_max' not in normalized:
        normalized['prescription_max'] = normalized.get('fertilizer_max')

    if normalized.get('level_rates') is None:
        normalized['level_rates'] = params.get('level_rates') or []

    if normalized.get('skip_classification') is None:
        normalized['skip_classification'] = bool(params.get('skip_classification', False))

    if not normalized.get('output_dir_name'):
        rel = str(output_dir_rel or '').replace('\\', '/').strip('/')
        if rel:
            normalized['output_dir_name'] = rel.split('/')[-1]
        else:
            abs_dir = str(output_dir_abs or '').strip()
            normalized['output_dir_name'] = os.path.basename(os.path.normpath(abs_dir)) if abs_dir else ''

    return normalized


def _basename_from_rel(rel_path: str) -> str:
    rel = str(rel_path or '').replace('\\', '/').strip('/')
    return rel.split('/')[-1] if rel else ''


def _output_entry_url(entry: dict[str, Any] | None) -> str:
    entry = entry or {}
    url = str(entry.get('url') or '').strip()
    if url:
        return url
    rel = _output_rel(entry.get('path'))
    return _download_url(rel) if rel else ''


def _output_entry_rel(entry: dict[str, Any] | None) -> str:
    entry = entry or {}
    rel = str(entry.get('rel') or '').strip()
    if rel:
        return rel.replace('\\', '/')
    return _output_rel(entry.get('path'))


def _build_compact_result_view(full_result: dict[str, Any] | None) -> dict[str, Any]:
    """Build a minimal result contract for first-phase integrators."""
    full_result = full_result or {}
    stats = dict(full_result.get('stats') or {})
    outputs = full_result.get('outputs') or stats.get('outputs') or []
    index: dict[str, dict[str, Any]] = {}
    for item in outputs:
        if not isinstance(item, dict):
            continue
        name = str(item.get('name') or '').strip()
        if name:
            index[name] = dict(item)

    explicit_rel = str(full_result.get('output_dir_rel') or '').replace('\\', '/').strip()
    if explicit_rel:
        output_dir_rel = explicit_rel
    else:
        output_dir_rel = _output_rel(full_result.get('output_dir') or stats.get('output_dir') or '')
    output_dir_name = str(stats.get('output_dir_name') or _basename_from_rel(output_dir_rel) or '')
    task_basename = output_dir_name or _basename_from_rel(output_dir_rel)
    task_path = output_dir_rel or task_basename
    download_url = f'/api/download-zip/{task_path}' if task_path else ''

    groups = cast(dict[str, Any], full_result.get('download_groups') or {})
    rasters = cast(dict[str, Any], groups.get('rasters') or {})

    prescription_entry = cast(dict[str, Any], index.get('rice_fertilizer_prescription_tif') or index.get('fertilizer_tif') or {})
    overlay_entry = cast(dict[str, Any], index.get('fertilizer_overlay_png') or {})
    metadata_entry = cast(dict[str, Any], index.get('metadata_json') or {})

    nreq_entry = cast(dict[str, Any], index.get('rice_n_requirement_tif') or index.get('fertilizer_n_tif') or {})

    prescription_abs = str(full_result.get('rice_fertilizer_prescription_tif_abs') or _output_abs(prescription_entry.get('path')) or '')
    prescription_url = str(rasters.get('rice_fertilizer_prescription_tif_url') or _output_entry_url(prescription_entry) or '')

    overlay_abs = str(full_result.get('fertilizer_overlay_png_abs') or _output_abs(overlay_entry.get('path')) or '')
    overlay_url = str(rasters.get('fertilizer_overlay_png_url') or _output_entry_url(overlay_entry) or '')

    nreq_abs = str(full_result.get('rice_n_requirement_tif_abs') or _output_abs(nreq_entry.get('path')) or full_result.get('fertilizer_n_tif_abs') or '')
    nreq_url = str(rasters.get('rice_n_requirement_tif_url') or _download_url(_output_entry_rel(nreq_entry)) or '')
    metadata_url = _output_entry_url(metadata_entry)
    metadata_rel = _output_entry_rel(metadata_entry)

    compact_stats = {
        'bounds': stats.get('bounds') or [],
        'prescription_min': stats.get('prescription_min'),
        'prescription_max': stats.get('prescription_max'),
        'level_rates': stats.get('level_rates') or [],
        'skip_classification': bool(stats.get('skip_classification', False)),
        'overlay_diagnostic': stats.get('overlay_diagnostic') or {},
    }

    return {
        # Flat core artifact fields (first-phase stable contract)
        'rice_fertilizer_prescription_tif_abs': prescription_abs,
        'rice_fertilizer_prescription_tif_url': prescription_url,
        'fertilizer_overlay_png_abs': overlay_abs,
        'fertilizer_overlay_png_url': overlay_url,
        'rice_n_requirement_tif_abs': nreq_abs,
        'rice_n_requirement_tif_url': nreq_url,

        # Nested compatibility fields for existing UI code
        'rice_fertilizer_prescription_tif': {
            'url': prescription_url,
            'rel': _output_entry_rel(prescription_entry),
        },
        'fertilizer_overlay_png': {
            'url': overlay_url,
            'rel': _output_entry_rel(overlay_entry),
        },
        'fertilizer_plan': stats.get('fertilizer_plan') or {},
        'stats': compact_stats,
        'metadata': {
            'output_dir_name': output_dir_name,
            'output_dir_rel': output_dir_rel,
            'metadata_json_url': metadata_url,
            'metadata_json_rel': metadata_rel,
        },
        'download': {
            'task_basename': task_basename,
            'task_path': task_path,
            'download_url': download_url,
        },
    }


def _to_float_or_none(v: str | None) -> float | None:
    if v is None:
        return None
    v = str(v).strip()
    if v == "":
        return None
    return float(v)

def _save_upload_file(upload, target_path: str):
    """Legacy synchronous file saver (kept for backwards compatibility).

    Note: calling this inside an `async def` route will block the event loop.
    New code should prefer `_save_upload_file_async`.
    """
    with open(target_path, 'wb') as f:
        while True:
            chunk = upload.file.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)


# ---- TIFF magic-number guard (optional strict mode) ----
STRICT_TIFF_MAGIC = load_uav_runtime_settings().strict_tiff_magic
VALID_TIFF_HEADERS = (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+")


async def _validate_tiff_magic(upload: UploadFile) -> None:
    """Validate TIFF header magic number.

    In compat mode, only logs a warning; in strict mode, raises HTTPException(415).
    """
    try:
        header = await upload.read(4)
        is_valid = any(header.startswith(sig) for sig in VALID_TIFF_HEADERS)
        if not is_valid:
            if STRICT_TIFF_MAGIC:
                raise HTTPException(
                    status_code=415,
                    detail=f"Unsupported Media Type: 文件 {upload.filename} 不是合法的 TIFF 影像格式。",
                )
            logger.warning('[安全警告] 上传的文件 %s 缺失 TIFF 魔数，可能为伪造后缀！header=%r', upload.filename, header)
    finally:
        # Critical: rewind so we don't lose bytes in later save
        try:
            await upload.seek(0)
        except Exception:
            pass


async def _save_upload_file_async(upload: UploadFile, target_path: str, chunk_size: int = 1024 * 1024) -> None:
    """Async streaming save to prevent blocking the FastAPI event loop.

    Adds optional TIFF magic-number validation (STRICT_TIFF_MAGIC).
    """
    try:
        import aiofiles  # type: ignore
    except Exception as e:
        logger.warning("aiofiles not available (%s); falling back to sync upload save", e)
        return _save_upload_file(upload, target_path)

    # Magic-number check for TIFF-like uploads (based on filename)
    try:
        fn = (upload.filename or '').lower()
        if fn.endswith('.tif') or fn.endswith('.tiff'):
            await _validate_tiff_magic(upload)
    except HTTPException:
        raise
    except Exception as e:
        logger.warning('TIFF magic validation skipped due to error: %s', e)
        try:
            await upload.seek(0)
        except Exception:
            pass

    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    async with aiofiles.open(target_path, 'wb') as f:
        while True:
            chunk = await upload.read(chunk_size)
            if not chunk:
                break
            await f.write(chunk)


async def _collect_named_band_uploads_async(files: list[UploadFile], input_dir: str) -> dict[str, str]:
    """Async version of `_collect_named_band_uploads`."""
    band_aliases = {
        'red': 'R',
        'green': 'G',
        'blue': 'B',
        'rededge': 'RE',
        're': 'RE',
        'nir': 'NIR',
    }
    saved_paths: dict[str, str] = {}
    os.makedirs(input_dir, exist_ok=True)
    for idx, file in enumerate(files or [], start=1):
        raw_name = os.path.basename(file.filename or f'band_{idx}.tif')
        target_path = os.path.join(input_dir, raw_name)
        await _save_upload_file_async(file, target_path)
        lower_name = raw_name.lower()
        if not lower_name.endswith(('.tif', '.tiff')):
            continue
        for suffix, band_tag in band_aliases.items():
            if f'_{suffix}.tif' in lower_name or f'_{suffix}.tiff' in lower_name:
                saved_paths[band_tag] = target_path
                break
    return saved_paths
def _run_task_generate_prescription(
    task_id: str,
    params: dict[str, Any],
    image_path: str,
    *,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, str] | None = None,
):
    def cb(pct: int | None, msg: str, stage_idx: int | None = None):
        progress_manager.update(task_id, progress=pct, message=msg, stage_idx=stage_idx)

    try:
        from service.canonical_algorithm_client import run_uav as run_canonical_uav

        output_root = str(params.get("output_root") or "").strip()
        if not output_root:
            raise ValueError("canonical UAV compatibility call requires output_root")
        res = run_canonical_uav(image_path, output_root, params, cb)

        from utils.file_utils import force_group_sidecars
        force_group_sidecars(res.get("output_dir") or res.get("stats", {}).get("output_dir"))

        out_dir = res.get("output_dir") or (res.get("stats") or {}).get("output_dir") or ""
        out_dir_abs = os.path.realpath(out_dir) if out_dir else ""

        # ✅ 预生成：报告 + 常用 ZIP（只要 out_dir_abs 有效）
        if _pregenerate_all_artifacts() and out_dir_abs and os.path.isdir(out_dir_abs):
            report_abs = None
            project_zip = None
            rasters_zip = None
            # 1) 预生成报告（等同于 /api/report/{task_id} 做的事，但提前做）
            try:
                rep_info = generate_analysis_report_from_stats(result=res, stats=(res.get("stats") or {}),
                                                               output_dir=out_dir_abs)
                rep_info = _validate_report_info(rep_info, context=f"pregenerate task={task_id}")
                if rep_info and rep_info.get("report_path"):
                    report_abs = rep_info["report_path"]
                    logger.info("[pregenerate] report ready: %s", report_abs)
            except Exception as e:
                logger.warning("[pregenerate] report failed: %s", e)

            # 2) 预生成 ZIP（让目录里“全量就绪”，客户端想下就直接下）
            try:
                # 基本上“打包全部”（等同 /api/download-zip/{task_basename} 的效果）
                zip_abs = os.path.join(out_dir_abs, "project_all.zip")
                if not os.path.isfile(zip_abs):
                    rels = []
                    for root, _, files in os.walk(out_dir_abs):
                        for fn in files:
                            if fn.lower().endswith(".zip"):
                                continue
                            abs_p = os.path.join(root, fn)
                            if os.path.isfile(abs_p):
                                rels.append(os.path.relpath(abs_p, str(out_dir_abs)).replace("\\", "/"))
                    if rels:
                        build_zip_from_files(out_dir_abs, sorted(set(rels)), zip_abs)
                        logger.info("[pregenerate] zip ready: %s", zip_abs)
                if os.path.isfile(zip_abs):
                    project_zip = zip_abs
            except Exception as e:
                logger.warning("[pregenerate] zip failed: %s", e)

            # 3) 可选：再生成一个“高清栅格包” rasters_all.zip（如果你希望也必有）
            try:
                zip_abs = os.path.join(out_dir_abs, "rasters_all.zip")
                if not os.path.isfile(zip_abs):
                    rels = []
                    exts = (".tif", ".tiff", ".tfw", ".prj", ".ovr", ".aux.xml", ".png", ".pdf", ".json", ".xml")
                    for root, _, files in os.walk(out_dir_abs):
                        for fn in files:
                            if not fn.lower().endswith(exts):
                                continue
                            abs_p = os.path.join(root, fn)
                            if os.path.isfile(abs_p):
                                rels.append(os.path.relpath(abs_p, str(out_dir_abs)).replace("\\", "/"))
                    if rels:
                        build_zip_from_files(out_dir_abs, sorted(set(rels)), zip_abs)
                        logger.info("[pregenerate] rasters zip ready: %s", zip_abs)
                if os.path.isfile(zip_abs):
                    rasters_zip = zip_abs
            except Exception as e:
                logger.warning("[pregenerate] rasters zip failed: %s", e)

            if report_abs or project_zip or rasters_zip:
                _register_runtime_output(res, report_abs, 'analysis_report_pdf')
                _register_runtime_output(res, project_zip, 'project_all_zip')
                _register_runtime_output(res, rasters_zip, 'rasters_all_zip')
                if project_zip or rasters_zip or report_abs:
                    res.setdefault('zip_bundles', {})
                if report_abs:
                    res['zip_bundles']['analysis_report_pdf'] = report_abs
                if project_zip:
                    res['zip_bundles']['project_all'] = project_zip
                if rasters_zip:
                    res['zip_bundles']['rasters_all'] = rasters_zip

        # normalize to the progress API shape
        extra, groups, zip_bundles = _collect_download_payload(res)

        # Path-mode: attach required absolute-path fields
        if path_mode_meta:
            output_subdir = str(path_mode_meta.get('output_subdir') or '').strip()
            if not output_subdir:
                rel_dir = str(extra.get('output_dir_rel') or '').replace('\\', '/').strip('/')
                output_subdir = rel_dir.split('/')[-1] if rel_dir else ''
            extra = {
                **extra,
                'input_file_path_abs': _output_abs(path_mode_meta.get('input_file_path_abs')),
                # 新规范：requested_output_folder_abs；同时保持 output_folder_abs 兼容旧字段名
                'requested_output_folder_abs': _output_abs(path_mode_meta.get('requested_output_folder_abs')),
                'output_folder_abs': _output_abs(path_mode_meta.get('requested_output_folder_abs')),
                'output_subdir': output_subdir,
            }

        stats_payload = _ensure_progress_stats_contract(
            res.get('stats') or {},
            output_dir_rel=str(extra.get('output_dir_rel') or ''),
            output_dir_abs=str(extra.get('output_dir_abs') or ''),
            params=params,
        )

        payload = {
            'success': True,
            'result': {
                **extra,
                'download_groups': groups,
                'zip_bundles': zip_bundles,
                'outputs': res.get('outputs') or (res.get('stats') or {}).get('outputs') or [],
                'stats': stats_payload,
            },
        }
        progress_manager.finish(task_id, payload['result'])
        try:
            from service.uav_runs_service import auto_publish_run_wms_sync

            run_id = persist_uav_task_success(task_id, payload['result'])
            if run_id is not None:
                auto_publish_run_wms_sync(run_id)
        except Exception as exc:
            logger.warning('[UAV_RX] inline persist success failed task_id=%s: %s', task_id, exc)
            if _uav_persist_required():
                progress_manager.fail(task_id, '结果持久化失败，任务未完成。')
                raise
        # 写 result_metadata.json（统一接入协议）
        try:
            out_dir_abs = str(extra.get('output_dir_abs') or '')
            if out_dir_abs and os.path.isdir(out_dir_abs):
                import time as _time
                meta = {
                    "algorithm_id": "uav_multispectral_fertilizer",
                    "algorithm_version": "0.1.0",
                    "task_id": task_id,
                    "status": "success",
                    "created_at": None,
                    "finished_at": _time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "input_summary": {"params": {k: v for k, v in params.items() if k not in ("image_path",)}},
                    "result_summary": {"output_dir_rel": str(extra.get('output_dir_rel') or '')},
                    "metrics": stats_payload if isinstance(stats_payload, dict) else {},
                    "quality": {},
                    "files": zip_bundles if isinstance(zip_bundles, dict) else {},
                    "warnings": [],
                }
                with open(os.path.join(out_dir_abs, "result_metadata.json"), "w", encoding="utf-8") as _f:
                    _json.dump(meta, _f, ensure_ascii=False)
        except Exception:
            pass
    except Exception as e:
        progress_manager.fail(task_id, str(e))
        try:
            persist_uav_task_failure(task_id, str(e))
        except Exception as exc:
            logger.warning('[UAV_RX] inline persist failure failed task_id=%s: %s', task_id, exc)
    finally:
        # cleanup upload input dir with retention
        # - upload mode: image_path is under INPUT_BASE_STR/task_{task_id}/...
        # - path mode: image_path is user-provided and must NEVER be deleted
        if not keep_input_file:
            try:
                if not load_uav_runtime_settings().cleanup_input_tasks:
                    return

                retention_days = int(load_uav_runtime_settings().input_retention_days)
                retention_days = max(0, retention_days)
                ttl_seconds = float(retention_days) * 86400.0
                now = time.time()

                base = os.path.realpath(INPUT_BASE_STR)
                tmp_dir = os.path.realpath(os.path.dirname(image_path))

                # Only delete directories under INPUT_BASE_STR
                try:
                    if os.path.commonpath([base, tmp_dir]) != base:
                        return
                except Exception:
                    return

                # Safety: only delete task_* folders
                if not os.path.basename(tmp_dir).startswith('task_'):
                    return

                # retention_days == 0 -> delete immediately
                if ttl_seconds <= 0:
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                    return

                # Use directory mtime as last-activity marker
                try:
                    mtime = float(os.path.getmtime(tmp_dir))
                except Exception:
                    mtime = now

                if (now - mtime) >= ttl_seconds:
                    shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception as e:
                logger.warning('清理临时文件夹失败: %s', e)

# --- UAV snapshot helpers ---
import json
import os
import re
from typing import Any, Callable

from common.uav_legend import enrich_result_snapshot_legend_config

_DOWNLOAD_ZIP_RE = re.compile(r'^api/download-zip/([^/]+)$', re.IGNORECASE)
_DOWNLOAD_HD_ZIP_RE = re.compile(r'^api/download-hd-zip/([^/]+)$', re.IGNORECASE)
_DOWNLOAD_PACK_RE = re.compile(r'^api/download-pack/([^/]+)/([^/]+)$', re.IGNORECASE)

_FILE_SPECS: list[dict[str, Any]] = [
    {
        'candidates': ['rice_prescription_ms.tif'],
        'storage_role': 'prescription_map',
        'logical_name': 'rice_fertilizer_prescription_tif',
        'is_primary': True,
        'wms_eligible': True,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['fertilizer_ms.tif'],
        'storage_role': 'prescription_level',
        'logical_name': 'fertilizer_tif',
        'is_primary': False,
        'wms_eligible': True,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['rice_n_req_ms.tif'],
        'storage_role': 'nitrogen_requirement',
        'logical_name': 'rice_n_requirement_tif',
        'is_primary': False,
        'wms_eligible': True,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['agb_ms.tif'],
        'storage_role': 'thematic_agb',
        'logical_name': 'agb_tif',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['pnc_ms.tif'],
        'storage_role': 'thematic_pnc',
        'logical_name': 'pnc_tif',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['nni_ms.tif'],
        'storage_role': 'thematic_nni',
        'logical_name': 'nni_tif',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['cluster_labels_ms.tif'],
        'storage_role': 'thematic_cluster',
        'logical_name': 'cluster_labels_tif',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'image/tiff',
    },
    {
        'candidates': ['fertilizer_overlay.png', 'fertilizer_overlay_ms.png'],
        'storage_role': 'prescription_preview',
        'logical_name': 'fertilizer_overlay_png',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'image/png',
    },
    {
        'candidates': ['report/analysis_report_ms.pdf'],
        'storage_role': 'report_pdf',
        'logical_name': 'analysis_report_pdf',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'application/pdf',
    },
    {
        'candidates': ['metadata.json'],
        'storage_role': 'metadata_json',
        'logical_name': 'metadata_json',
        'is_primary': False,
        'wms_eligible': False,
        'mime_type': 'application/json',
    },
]

_ZIP_FILE_SPECS: list[dict[str, str]] = [
    {'filename': 'project_all.zip', 'storage_role': 'zip_bundle', 'bundle_key': 'project_all'},
    {'filename': 'rasters_all.zip', 'storage_role': 'zip_bundle', 'bundle_key': 'rasters_all'},
]

_RESULT_SNAPSHOT_KEYS = (
    'levels',
    'level_rates',
    'skip_classification',
    'prescription_min',
    'prescription_max',
    'prescription_mean',
    'prescription_unique_values',
    'fertilizer_plan',
    'level_counts',
    'level_percent',
    'total_area_ha',
    'effective_crop_area_ha',
    'field_total_area_ha',
    'bounds',
    'index_stats',
    'rule_params',
    'diagnosis',
    'agent_knowledge_base',
    'duration_seconds',
    'nr_min',
    'nr_max',
    'nr_mean',
    'fertilizer_type',
    'nitrogen_percent',
    'fertilizer_overlay_png_url',
    'task_dir',
)


def _basename(path: str | None) -> str | None:
    if not path:
        return None
    return os.path.basename(str(path))


def _normalize_stats_blob(metadata_or_result: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(metadata_or_result, dict):
        return {}
    if metadata_or_result.get('level_rates') is not None or metadata_or_result.get('bounds') is not None:
        return metadata_or_result
    stats = metadata_or_result.get('stats')
    return stats if isinstance(stats, dict) else metadata_or_result


def load_metadata_json(out_dir: str) -> dict[str, Any]:
    path = os.path.join(out_dir, 'metadata.json')
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_result_metadata_json(out_dir: str) -> dict[str, Any]:
    path = os.path.join(out_dir, 'result_metadata.json')
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def build_input_snapshot(
    params: dict[str, Any],
    *,
    run_type: str,
    task_id: str,
    tif_path: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    meta = metadata or {}
    stats = _normalize_stats_blob(meta)
    snapshot: dict[str, Any] = {
        'mode': run_type,
        'task_id': task_id,
        'fertilizer': {
            'type': params.get('fertilizer_type'),
            'nitrogen_percent': params.get('nitrogen_percent'),
            'Ns': params.get('Ns'),
            'DAT': params.get('DAT'),
        },
        'classification_mode': params.get('classification_mode'),
        'levels': params.get('levels'),
        'level_rates': params.get('level_rates'),
        'level_ranges': params.get('level_ranges'),
        'band_order': params.get('band_order'),
        'skip_classification': params.get('skip_classification'),
        'generate_level_raster': params.get('generate_level_raster'),
        'boundary_mode': params.get('boundary_mode'),
        'field_boundary_path': _basename(params.get('field_boundary_path') or meta.get('field_boundary_path')),
    }
    image_path = meta.get('multi_band_path') or meta.get('inputs', {}).get('multi_band') if isinstance(meta.get('inputs'), dict) else None
    if not image_path:
        image_path = tif_path
    if image_path:
        snapshot['input_image_path'] = _basename(str(image_path))
    for key in ('Ns', 'DAT', 'band_order'):
        if key in meta and meta.get(key) is not None:
            snapshot[key] = meta.get(key)
        elif key in stats and stats.get(key) is not None:
            snapshot[key] = stats.get(key)
    if stats.get('fertilizer_type'):
        snapshot.setdefault('fertilizer', {})['type'] = stats.get('fertilizer_type')
    return snapshot


def _bounds_to_georeference(stats: dict[str, Any]) -> dict[str, Any]:
    bounds = stats.get('bounds')
    if not isinstance(bounds, list) or len(bounds) != 2:
        return {}
    try:
        south, west = bounds[0]
        north, east = bounds[1]
        return {
            'epsg': 4326,
            'bbox_wgs84': {
                'south': float(south),
                'west': float(west),
                'north': float(north),
                'east': float(east),
            },
            'nodata': -9999.0,
        }
    except Exception:
        return {'nodata': -9999.0}


def build_result_snapshot(
    result: dict[str, Any],
    *,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    meta = metadata or {}
    stats = _normalize_stats_blob(result)
    if not stats:
        stats = _normalize_stats_blob(meta)

    snapshot: dict[str, Any] = {}
    for key in _RESULT_SNAPSHOT_KEYS:
        if key in stats and stats.get(key) is not None:
            snapshot[key] = stats.get(key)
        elif key in result and result.get(key) is not None:
            snapshot[key] = result.get(key)
        elif key in meta and meta.get(key) is not None:
            snapshot[key] = meta.get(key)

    if result.get('fertilizer_overlay_png_url'):
        snapshot['fertilizer_overlay_png_url'] = result.get('fertilizer_overlay_png_url')
    rasters = result.get('rasters') if isinstance(result.get('rasters'), dict) else {}
    overlay_url = rasters.get('fertilizer_overlay_png_url')
    if overlay_url and not snapshot.get('fertilizer_overlay_png_url'):
        snapshot['fertilizer_overlay_png_url'] = overlay_url
    if result.get('task_dir'):
        snapshot['task_dir'] = result.get('task_dir')
    if result.get('download_readiness') is not None:
        snapshot['download_readiness'] = result.get('download_readiness')
    return enrich_result_snapshot_legend_config(snapshot)


def build_outputs_index(
    result: dict[str, Any],
    *,
    result_metadata: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def _append(kind: str, role: str, path: str | None, mime_type: str | None = None) -> None:
        if not path:
            return
        items.append({'kind': kind, 'role': role, 'path': path, 'mime_type': mime_type})

    overlay = result.get('fertilizer_overlay_png_url')
    rasters = result.get('rasters') if isinstance(result.get('rasters'), dict) else {}
    if not overlay:
        overlay = rasters.get('fertilizer_overlay_png_url')
    if overlay:
        _append('png', 'overlay', str(overlay), 'image/png')

    for key, value in (result.get('zip_bundles') or {}).items():
        if value:
            _append('zip', str(key), str(value), 'application/zip')

    meta_payload = result_metadata or {}
    summary = meta_payload.get('result_summary') if isinstance(meta_payload.get('result_summary'), dict) else {}
    preview = summary.get('preview_png_rel') or summary.get('prescription_preview_rel')
    if preview:
        _append('png', 'prescription_preview', str(preview), 'image/png')

    return items


def output_rel_path(abs_path: str, resources_root: str) -> str | None:
    if not abs_path:
        return None
    try:
        rel = os.path.relpath(abs_path, resources_root).replace('\\', '/')
        if rel.startswith('..'):
            return None
        return rel
    except ValueError:
        return None


def resolve_uav_bundle_abs_path(bundle_ref: str, out_dir: str) -> str | None:
    if not bundle_ref:
        return None
    ref = str(bundle_ref).strip()
    if os.path.isfile(ref):
        return ref

    normalized = ref.lstrip('/').replace('\\', '/')
    match = _DOWNLOAD_ZIP_RE.match(normalized)
    if match:
        for name in ('project_all.zip', 'project_all_bundle.zip'):
            candidate = os.path.join(out_dir, name)
            if os.path.isfile(candidate):
                return candidate
        return None

    match = _DOWNLOAD_HD_ZIP_RE.match(normalized)
    if match:
        for name in ('rasters_all.zip', 'rasters_all_bundle.zip'):
            candidate = os.path.join(out_dir, name)
            if os.path.isfile(candidate):
                return candidate
        return None

    match = _DOWNLOAD_PACK_RE.match(normalized)
    if match:
        group = match.group(1)
        candidate = os.path.join(out_dir, f'{group.lower()}_bundle.zip')
        return candidate if os.path.isfile(candidate) else None

    return None


def resolve_output_dir_from_result(result: dict[str, Any]) -> str:
    stats = result.get('stats') if isinstance(result.get('stats'), dict) else {}
    candidates = [
        result.get('output_dir_abs'),
        result.get('output_dir'),
        stats.get('output_dir'),
        stats.get('output_dir_abs'),
    ]
    for cand in candidates:
        if cand and os.path.isdir(str(cand)):
            return os.path.realpath(str(cand))

    try:
        from config.uav_config import OUTPUT_BASE

        output_base = str(OUTPUT_BASE)
    except Exception:
        output_base = ''

    out_rel = result.get('output_dir_rel') or stats.get('output_dir_rel')
    if out_rel and output_base:
        joined = os.path.join(output_base, str(out_rel).replace('/', os.sep))
        if os.path.isdir(joined):
            return os.path.realpath(joined)

    subdir = result.get('output_subdir') or stats.get('output_subdir')
    if subdir and output_base:
        joined = os.path.join(output_base, str(subdir))
        if os.path.isdir(joined):
            return os.path.realpath(joined)

    folder_abs = result.get('output_folder_abs') or result.get('requested_output_folder_abs')
    if folder_abs and os.path.isdir(str(folder_abs)):
        return os.path.realpath(str(folder_abs))

    return ''


def build_bypass_artifacts(result: dict[str, Any], out_dir: str) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    seen: set[str] = set()

    for bundle_type, bundle_ref in (result.get('zip_bundles') or {}).items():
        abs_path = resolve_uav_bundle_abs_path(str(bundle_ref), out_dir)
        if not abs_path or abs_path in seen:
            continue
        seen.add(abs_path)
        artifacts.append(
            {
                'type': bundle_type,
                'file_name': os.path.basename(abs_path),
                'storage_uri': abs_path,
                'mime_type': 'application/zip',
                'is_primary': bundle_type in ('project_all', 'project_all_zip'),
            }
        )

    primary = os.path.join(out_dir, 'rice_prescription_ms.tif')
    if os.path.isfile(primary) and primary not in seen:
        artifacts.append(
            {
                'type': 'prescription_map',
                'file_name': os.path.basename(primary),
                'storage_uri': primary,
                'mime_type': 'image/tiff',
                'is_primary': True,
            }
        )
    return artifacts


def _safe_size(path: str | None) -> int | None:
    if not path or not os.path.isfile(path):
        return None
    try:
        return os.path.getsize(path)
    except OSError:
        return None


def _pick_existing_file(out_dir: str, candidates: list[str]) -> tuple[str | None, str | None]:
    for name in candidates:
        abs_path = os.path.join(out_dir, name)
        if os.path.isfile(abs_path):
            return name, abs_path
    return None, None


def build_uav_run_output_rows(
    *,
    run_id: int,
    out_dir: str,
    next_output_id: Callable[[], int],
    resources_root: str,
    metadata: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    meta = metadata or load_metadata_json(out_dir)
    stats = _normalize_stats_blob(meta)
    if not stats and result:
        stats = _normalize_stats_blob(result)
    result = result or {}
    georef = _bounds_to_georeference(stats)
    rows: list[dict[str, Any]] = []
    seen_abs: set[str] = set()

    for spec in _FILE_SPECS:
        filename, abs_path = _pick_existing_file(out_dir, list(spec['candidates']))
        if not abs_path or abs_path in seen_abs:
            continue
        seen_abs.add(abs_path)
        file_meta: dict[str, Any] = {
            'source_filename': filename,
            'logical_name': spec.get('logical_name'),
            'nodata': -9999.0,
        }
        if spec['storage_role'] == 'prescription_map':
            if stats.get('level_rates') is not None:
                file_meta['level_rates'] = stats.get('level_rates')
            if stats.get('prescription_unique_values') is not None:
                file_meta['prescription_unique_values'] = stats.get('prescription_unique_values')
            file_meta['dtype'] = 'float32'
        rows.append(
            {
                'output_id': next_output_id(),
                'run_id': run_id,
                'storage_role': spec['storage_role'],
                'file_path_abs': abs_path,
                'file_path_rel': output_rel_path(abs_path, resources_root),
                'cog_path_abs': abs_path if spec['storage_role'] == 'prescription_map' else None,
                'mime_type': spec['mime_type'],
                'size_bytes': _safe_size(abs_path),
                'is_primary': bool(spec['is_primary']),
                'wms_eligible': bool(spec['wms_eligible']),
                'georeference': dict(georef),
                'file_meta': file_meta,
            }
        )

    zip_bundles = result.get('zip_bundles') if isinstance(result.get('zip_bundles'), dict) else {}
    for zip_spec in _ZIP_FILE_SPECS:
        abs_path = os.path.join(out_dir, zip_spec['filename'])
        if not os.path.isfile(abs_path):
            bundle_ref = zip_bundles.get(zip_spec['bundle_key'])
            if bundle_ref:
                resolved = resolve_uav_bundle_abs_path(str(bundle_ref), out_dir)
                if resolved:
                    abs_path = resolved
        if not os.path.isfile(abs_path) or abs_path in seen_abs:
            continue
        seen_abs.add(abs_path)
        rows.append(
            {
                'output_id': next_output_id(),
                'run_id': run_id,
                'storage_role': zip_spec['storage_role'],
                'file_path_abs': abs_path,
                'file_path_rel': output_rel_path(abs_path, resources_root),
                'cog_path_abs': None,
                'mime_type': 'application/zip',
                'size_bytes': _safe_size(abs_path),
                'is_primary': False,
                'wms_eligible': False,
                'georeference': {},
                'file_meta': {'bundle_key': zip_spec['bundle_key']},
            }
        )

    return rows


# --- UAV ledger: service 直调 dao ---
import asyncio as _asyncio_ledger
from config.deps import is_pg_available, open_isolated_session, open_session
from dao import uav_analysis_run_dao as _uav_run_dao
from dao import uav_run_output_dao as _uav_output_dao
from common.snowflake_id import next_snowflake_id as _uav_next_id


def _uav_persist_required() -> bool:
    return os.getenv("UAV_PERSIST_REQUIRED", "1").strip().lower() in {"1", "true", "yes"}


async def begin_uav_prescription_run(
    *,
    run_type: str,
    task_id: str,
    params: dict[str, Any],
    tif_path: str | None = None,
    session_id: str | None = None,
    task_dir: str | None = None,
    app_logger: logging.Logger | None = None,
) -> int | None:
    log = app_logger or logger
    if not is_pg_available():
        if _uav_persist_required():
            raise RuntimeError("PERSISTENCE_UNAVAILABLE")
        return None
    run_id = _uav_next_id()
    input_snapshot = build_input_snapshot(params, run_type=run_type, task_id=task_id, tif_path=tif_path)
    try:
        async with open_session() as session:
            if session is None:
                if _uav_persist_required():
                    raise RuntimeError("PERSISTENCE_UNAVAILABLE")
                return None
            async with session.begin():
                await _uav_run_dao.insert_running(
                    session,
                    run_id=run_id,
                    run_type=run_type,
                    input_snapshot=input_snapshot,
                    session_id=session_id,
                    progress_external_task_id=str(task_id),
                    task_dir=task_dir,
                )
        return run_id
    except Exception as exc:
        log.warning("[UAV_RX] persist begin failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise
        return None


async def _uav_complete_by_task_id(
    *,
    task_id: str,
    result: dict[str, Any],
    isolated_pg: bool = False,
) -> int | None:
    if not is_pg_available():
        if _uav_persist_required():
            raise RuntimeError("PERSISTENCE_UNAVAILABLE")
        return None
    out_dir = resolve_output_dir_from_result(result)
    if not out_dir or not os.path.isdir(out_dir):
        logger.warning("[UAV_RX] persist success skipped: missing output_dir task_id=%s", task_id)
        if _uav_persist_required():
            raise RuntimeError("PERSISTENCE_OUTPUT_MISSING")
        return None
    metadata = load_metadata_json(out_dir)
    result_metadata = load_result_metadata_json(out_dir)
    result_snapshot = build_result_snapshot(result, metadata=metadata)
    outputs_index = build_outputs_index(result, result_metadata=result_metadata)
    task_dir = str(
        result.get("task_dir") or result.get("output_subdir") or os.path.basename(os.path.normpath(out_dir))
    )
    session_factory = open_isolated_session if isolated_pg else open_session
    run_id: int | None = None
    try:
        async with session_factory() as session:
            if session is None:
                if _uav_persist_required():
                    raise RuntimeError("PERSISTENCE_UNAVAILABLE")
                return None
            async with session.begin():
                entity = await _uav_run_dao.get_by_progress_external_task_id(session, task_id=task_id)
                if entity is None:
                    if _uav_persist_required():
                        raise RuntimeError("PERSISTENCE_RUN_MISSING")
                    return None
                row = entity.to_row_dict()
                if str(row.get("status") or "").lower() == "succeeded":
                    return int(row["run_id"])
                run_id = int(row["run_id"])
                output_rows = build_uav_run_output_rows(
                    run_id=run_id,
                    out_dir=out_dir,
                    next_output_id=_uav_next_id,
                    resources_root=BASE_DIR,
                    metadata=metadata,
                    result=result,
                )
                await _uav_run_dao.mark_succeeded(
                    session,
                    run_id=run_id,
                    result_snapshot=result_snapshot,
                    outputs_index=outputs_index,
                    ui_hint={"task_dir": task_dir},
                    task_dir=task_dir,
                )
                await _uav_output_dao.insert_outputs(session, run_id=run_id, outputs=output_rows)
    except Exception as exc:
        logger.warning("[UAV_RX] persist success failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise
        return None
    return run_id


async def _uav_fail_by_task_id(
    *,
    task_id: str,
    message: str,
    code: str = "TASK_FAILED",
    stage: str = "task",
    isolated_pg: bool = False,
) -> None:
    if not is_pg_available():
        return
    error_summary = {"code": str(code).upper(), "message": message, "stage": stage}
    session_factory = open_isolated_session if isolated_pg else open_session
    try:
        async with session_factory() as session:
            if session is None:
                return
            async with session.begin():
                entity = await _uav_run_dao.get_by_progress_external_task_id(session, task_id=task_id)
                if entity is None:
                    return
                row = entity.to_row_dict()
                if str(row.get("status") or "").lower() in {"succeeded", "failed", "cancelled"}:
                    return
                run_id = int(row["run_id"])
                await _uav_run_dao.mark_failed(session, run_id=run_id, error_summary=error_summary)
    except Exception as exc:
        logger.warning("[UAV_RX] persist failure failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise


def persist_uav_task_success(task_id: str, result: dict[str, Any]) -> int | str | None:
    run_id: int | str | None = None

    async def _run() -> None:
        nonlocal run_id
        run_id = await _uav_complete_by_task_id(task_id=task_id, result=result, isolated_pg=True)

    try:
        _asyncio_ledger.run(_run())
    except Exception as exc:
        logger.warning("[UAV_RX] persist_task_success hook failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise
    return run_id


async def persist_uav_task_success_async(task_id: str, result: dict[str, Any]) -> int | str | None:
    try:
        return await _uav_complete_by_task_id(task_id=task_id, result=result, isolated_pg=False)
    except Exception as exc:
        logger.warning("[UAV_RX] persist_task_success async failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise
        return None


def persist_uav_task_failure(task_id: str, message: str, *, code: str = "TASK_FAILED") -> None:
    async def _run() -> None:
        await _uav_fail_by_task_id(task_id=task_id, message=message, code=code, isolated_pg=True)

    try:
        _asyncio_ledger.run(_run())
    except Exception as exc:
        logger.warning("[UAV_RX] persist_task_failure hook failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise


async def persist_uav_task_failure_async(
    task_id: str,
    message: str,
    *,
    code: str = "TASK_FAILED",
) -> None:
    try:
        await _uav_fail_by_task_id(task_id=task_id, message=message, code=code, isolated_pg=False)
    except Exception as exc:
        logger.warning("[UAV_RX] persist_task_failure async failed task_id=%s: %s", task_id, exc)
        if _uav_persist_required():
            raise
