"""
RGB 算法业务编排（service 层）。

分层职责：
- api：HTTP 入参/响应，不碰存储细节
- service（本模块）：上传落盘、参数解析、线程池、PG 账本必达、进度缓存、WMS、ZIP
- canonical client：调用 rice-algorithms RGB 服务；本模块负责 Smart Rice 任务与产物编排
- dao：alg_rgb_analysis_run SQL

依赖：service.canonical_algorithm_client、dao.rgb_analysis_run_dao、
      common.task_progress_store / app_cache（spring.cache.type）、config.deps。
"""
from __future__ import annotations

import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from algorithm.rgb_lib.boundary_upload_utils import prepare_boundary_from_upload
from algorithm.rgb_lib.exceptions import AppError
from algorithm.rgb_lib.file_utils import build_zip_from_files
from common.logging_utils import get_logger
from common.snowflake_id import next_snowflake_id
from common.task_progress_store import TaskProgressStore
from dao import rgb_analysis_run_dao
from exception import BusinessException
from model.enums.error_code import ErrorCode
from model.enums.rgb import (
    BoundaryMode,
    ClassificationMode,
    CropVariety,
    FertilizerType,
    RgbRunStatus,
    RgbRunType,
    VegIndexMode,
    XMode,
)
from model.rgb_analysis_run import RgbAnalysisRun, RgbAnalysisRunVO
from service.rgb_progress_store import require_rgb_progress_store

logger = get_logger("rgb_algorithm_service")

TASK_OUTPUT_SUBDIR = "output"
TASK_TMP_SUBDIR = ".tmp"

_executor = ThreadPoolExecutor(max_workers=max(2, min(4, (os.cpu_count() or 2))))
_active_task_lock = threading.Lock()
_active_task_ids: set[str] = set()

RGB_ORPHAN_FAIL_MSG = "算法服务已重启，RGB 进程内任务已中断，请重新发起处方生成。"

ALGO_VERSION_INFO = {
    "id": "rgb_fertilizer",
    "name": "RGB 影像施肥处方算法",
    "version": "0.1.0",
    "build": "2026-05-24",
    "updated_at": "2026-05-24T00:00:00",
}

ALGO_MANIFEST = {
    "id": "rgb_fertilizer",
    "name": "RGB 影像施肥处方算法",
    "version": "0.1.0",
    "service_type": "rgb_fertilizer",
    "capabilities": ["prescription_map", "thematic_figure", "async_task"],
    "input_mode": "multipart",
    "health_path": "/api/health",
    "docs_url": "/docs",
    "start_endpoint": "POST /api/start-prescription",
    "progress_endpoint": "GET /api/progress/{task_id}",
    "result_endpoints": ["GET /api/download-zip/{task_basename}"],
    "download_endpoints": [
        "GET /api/download-zip/{task_basename}",
        "GET /api/download-pack/{group}/{task_basename}",
    ],
    "output_files": ["fertilizer_rgb.tif", "metadata.json", "result_metadata.json"],
    "safety_notes": [
        "任务账本写入 PostgreSQL（必达）",
        "任务进度存储按 spring.cache.type（memory|redis）",
    ],
}


def _storage_unavailable(msg: str) -> BusinessException:
    return BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, msg)


def _register_active_task(task_id: str) -> None:
    with _active_task_lock:
        _active_task_ids.add(str(task_id))


def _unregister_active_task(task_id: str) -> None:
    with _active_task_lock:
        _active_task_ids.discard(str(task_id))


def _is_active_task(task_id: str) -> bool:
    with _active_task_lock:
        return str(task_id) in _active_task_ids


def _should_fail_orphan_progress(task_id: str, status: Any) -> bool:
    try:
        from common.app_cache import resolve_cache_backend_type

        if resolve_cache_backend_type() != "redis":
            return False
    except Exception:
        return False
    if RgbRunStatus.from_legacy(status) is not RgbRunStatus.RUNNING:
        return False
    return not _is_active_task(task_id)


def _require_pg():
    try:
        from config.deps import get_pg_db

        pg = get_pg_db()
        # ping 失败时重建连接池再试一次，避免闲置断连后长期 503
        if not pg.ping(recreate_on_failure=True):
            raise _storage_unavailable("PostgreSQL 不可用，无法创建任务。")
        return pg
    except BusinessException:
        raise
    except Exception as exc:
        logger.error("PostgreSQL 不可用: %s", exc)
        raise _storage_unavailable("PostgreSQL 不可用，无法创建任务。") from exc


def _require_progress_store() -> TaskProgressStore:
    """按 spring.cache.type 取进度后端（memory|redis），与卫星一致。"""
    try:
        return require_rgb_progress_store()
    except BusinessException:
        raise
    except Exception as exc:
        logger.error("RGB 进度存储不可用: %s", exc)
        raise _storage_unavailable("进度存储不可用，无法创建/查询任务进度。") from exc


def _progress_store() -> TaskProgressStore:
    return _require_progress_store()


def _persist_begin(
    pg,
    progress: TaskProgressStore,
    task_id: str,
    input_snapshot: dict[str, Any],
) -> int:
    run_id = next_snowflake_id()
    entity = RgbAnalysisRun(
        run_id=run_id,
        run_type=RgbRunType.ASYNC_UPLOAD.code,
        status=RgbRunStatus.RUNNING.code,
        progress_external_task_id=task_id,
        input_snapshot=input_snapshot,
    )
    try:
        rgb_analysis_run_dao.insert_one(pg, entity)
    except Exception as exc:
        logger.error("RGB persist begin failed task_id=%s: %s", task_id, exc)
        raise _storage_unavailable("任务账本写入 PostgreSQL 失败。") from exc
    progress.set_run_id(task_id, run_id)
    return run_id


def _persist_finish(
    task_id: str,
    *,
    status: str,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> int:
    progress = _progress_store()
    task = progress.get(task_id) or {}
    run_id_raw = task.get("run_id")
    if run_id_raw is None:
        raise _storage_unavailable(f"任务 {task_id} 缺少 run_id，无法更新账本。")
    try:
        run_id = int(run_id_raw)
    except (TypeError, ValueError) as exc:
        raise _storage_unavailable(f"任务 run_id 非法: {run_id_raw!r}") from exc

    pg = _require_pg()
    task_dir = None
    outputs_index: list[Any] = []
    result_snapshot: dict[str, Any] = {}
    if isinstance(result, dict):
        out_dir = str(result.get("output_dir") or "")
        task_dir = _platform_task_key_from_output_dir(out_dir) if out_dir else None
        if task_dir:
            result["task_dir"] = task_dir
        result_snapshot = {
            "stats": result.get("stats") or {},
            "download_readiness": result.get("download_readiness") or {},
            "zip_bundles": result.get("zip_bundles") or {},
            "output_dir": out_dir or None,
            "task_dir": task_dir,
            "canonical_execution": result.get("canonical_execution") or {},
            "scientific_validity": result.get("scientific_validity") or {},
        }
        outputs_index = list((result.get("download_groups") or {}).keys())
    err = {"message": error} if error else {}
    try:
        rgb_analysis_run_dao.update_status(
            pg,
            run_id=run_id,
            status=status,
            task_dir=task_dir,
            result_snapshot=result_snapshot or None,
            outputs_index=outputs_index or None,
            error_summary=err or None,
        )
    except Exception as exc:
        logger.error("RGB persist finish failed task_id=%s run_id=%s: %s", task_id, run_id, exc)
        raise _storage_unavailable("任务账本更新 PostgreSQL 失败。") from exc
    return run_id


def parse_prescription_params(payload: dict[str, Any]) -> dict[str, Any]:
    ft = FertilizerType.parse_or_default(
        str(payload.get("fertilizer_type", FertilizerType.UREA.code)),
        FertilizerType.UREA,
    )
    fertilizer_type = ft.code
    nitrogen_percent = payload.get("nitrogen_percent")
    levels = int(payload.get("levels", "3"))
    level_rates_raw = str(payload.get("level_rates", "")).strip()
    level_ranges_raw = str(payload.get("level_ranges", "")).strip()
    cm = ClassificationMode.parse_or_default(
        str(payload.get("classification_mode", ClassificationMode.KMEANS.code)),
        ClassificationMode.KMEANS,
    )
    classification_mode = cm.code
    Ns = float(payload.get("Ns", "100"))
    DAT = int(payload.get("DAT", "30"))
    actual_area_mu_raw = payload.get("actual_area_mu")
    global_min = payload.get("global_min")
    global_max = payload.get("global_max")
    generate_level_raster = str(payload.get("generate_level_raster", "0")) == "1"
    skip_classification = str(payload.get("skip_classification", "0")) == "1"
    xm = XMode.parse_or_default(
        str(payload.get("x_mode", payload.get("xMode", XMode.RB.code)) or XMode.RB.code),
        XMode.RB,
    )
    x_mode = xm.code
    pnc_scale = float(payload.get("pnc_scale", payload.get("pncScale", "10.0")) or 10.0)
    vim = VegIndexMode.parse_or_default(
        str(
            payload.get("veg_index_mode", payload.get("vegIndexMode", VegIndexMode.EXG.code))
            or VegIndexMode.EXG.code
        ),
        VegIndexMode.EXG,
    )
    veg_index_mode = vim.code
    cv = CropVariety.parse_or_default(
        str(payload.get("crop_variety", CropVariety.GENERAL.code) or CropVariety.GENERAL.code),
        CropVariety.GENERAL,
    )
    crop_variety = cv.code
    bm_raw = str(payload.get("boundary_mode", "")).strip().lower() or None
    boundary_mode = BoundaryMode.from_code(bm_raw).code if bm_raw and BoundaryMode.from_code(bm_raw) else None
    field_boundary_path = str(payload.get("field_boundary_path", "")).strip() or None

    level_rates = None
    if level_rates_raw:
        level_rates = [float(x) for x in level_rates_raw.split(",") if x.strip()]
        if len(level_rates) != levels:
            raise AppError(ErrorCode.PARAM_INVALID, f"施肥量数量应为 {levels} 项，请检查输入。", 400)

    level_ranges = None
    if level_ranges_raw:
        ranges = []
        for seg in level_ranges_raw.split(","):
            seg = seg.strip()
            if not seg:
                continue
            parts = seg.split("-")
            if len(parts) != 2:
                raise AppError(
                    ErrorCode.PARAM_INVALID,
                    "施肥分级区间格式有误，请按 10-12,12-14 方式填写。",
                    400,
                )
            ranges.append((float(parts[0]), float(parts[1])))
        level_ranges = ranges

    gmin = float(global_min) if global_min not in (None, "") else None
    gmax = float(global_max) if global_max not in (None, "") else None
    actual_area_mu = float(actual_area_mu_raw) if actual_area_mu_raw not in (None, "") else None
    if actual_area_mu is not None and actual_area_mu <= 0:
        raise AppError(ErrorCode.PARAM_INVALID, "实际面积(亩)必须大于 0。", 400)

    return {
        "fertilizer_type": fertilizer_type,
        "nitrogen_percent": nitrogen_percent,
        "levels": levels,
        "level_rates": level_rates,
        "level_ranges": level_ranges,
        "classification_mode": classification_mode,
        "Ns": Ns,
        "DAT": DAT,
        "actual_area_mu": actual_area_mu,
        "global_min": gmin,
        "global_max": gmax,
        "generate_level_raster": generate_level_raster,
        "skip_classification": skip_classification,
        "x_mode": x_mode,
        "pnc_scale": pnc_scale,
        "veg_index_mode": veg_index_mode,
        "crop_variety": crop_variety,
        "boundary_mode": boundary_mode,
        "field_boundary_path": field_boundary_path,
    }




def _resolve_shared_image_path(raw: str) -> str:
    """校验 image_path：绝对路径、存在、.tif/.tiff。"""
    text = str(raw or "").strip()
    if not text:
        raise AppError(ErrorCode.PARAM_INVALID, "image_path 不能为空。", 400)
    if not os.path.isabs(text):
        raise AppError(ErrorCode.PARAM_INVALID, "image_path 必须是绝对路径。", 400)
    resolved = Path(text).expanduser().resolve()
    if not resolved.is_file():
        raise AppError(ErrorCode.NOT_FOUND, f"影像文件不存在：{resolved}", 404)
    if resolved.suffix.lower() not in {".tif", ".tiff"}:
        raise AppError(ErrorCode.PARAM_INVALID, "仅支持 .tif/.tiff 影像。", 400)
    return str(resolved)


def _normalize_absolute_output_dir(raw: str) -> str:
    """校验并创建绝对 output_dir（由 Java Facade 下发）。"""
    text = str(raw or "").strip()
    if not text:
        raise AppError(ErrorCode.PARAM_INVALID, "output_dir 不能为空。", 400)
    if not os.path.isabs(text):
        raise AppError(ErrorCode.PARAM_INVALID, "output_dir 必须是绝对路径。", 400)
    root = Path(text).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return str(root)


def _task_home_from_output_dir(output_dir: str) -> Path:
    """.../{taskId}/output → 任务根 .../{taskId}/。"""
    path = Path(str(output_dir or "").strip()).resolve()
    if path.name == TASK_OUTPUT_SUBDIR:
        return path.parent
    return path


def _platform_task_key_from_output_dir(output_dir: str) -> str:
    """从 .../{taskId}/output 解析平台任务目录名（供 download-zip / 台账 task_dir）。"""
    path = Path(str(output_dir or "").strip()).resolve()
    if path.name == TASK_OUTPUT_SUBDIR:
        return path.parent.name
    return path.name


def _ensure_task_tmp_dir_for_output(output_dir: str) -> str:
    """临时目录：与 output 同级的 .tmp。"""
    tmp = _task_home_from_output_dir(output_dir) / TASK_TMP_SUBDIR
    tmp.mkdir(parents=True, exist_ok=True)
    return str(tmp)


def _cleanup_task_tmp_dir(tmp_dir: str | None) -> None:
    """分析结束后删除 .tmp。"""
    if not tmp_dir:
        return
    try:
        path = Path(tmp_dir).resolve()
        if path.name != TASK_TMP_SUBDIR:
            logger.warning("拒绝清理非 .tmp 目录: %s", path)
            return
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
            logger.info("已清理任务临时目录 %s", path)
    except Exception as exc:
        logger.warning("清理任务 .tmp 失败 path=%s: %s", tmp_dir, exc)


def _resolve_task_output_dir(task_key: str) -> Path:
    """仅接受绝对 output 目录路径（消息化由 Java 下发；HTTP 亦须绝对路径）。"""
    text = str(task_key or "").strip()
    if not text or text in {".", ".."}:
        raise AppError(ErrorCode.PARAM_INVALID, "非法任务输出路径。", 400)
    if not os.path.isabs(text):
        raise AppError(
            ErrorCode.PARAM_INVALID,
            "须传绝对 output 目录路径（由平台下发），不再支持仅凭 taskId 扫描本地上传根。",
            400,
        )
    out_dir = Path(text).expanduser().resolve()
    if out_dir.name != TASK_OUTPUT_SUBDIR and (out_dir / TASK_OUTPUT_SUBDIR).is_dir():
        out_dir = (out_dir / TASK_OUTPUT_SUBDIR).resolve()
    if not out_dir.is_dir():
        raise AppError(ErrorCode.NOT_FOUND, "任务输出目录不存在。", 404)
    return out_dir


def _require_output_root(explicit: str | None) -> str:
    if explicit and str(explicit).strip():
        return _normalize_absolute_output_dir(explicit)
    raise AppError(
        ErrorCode.PARAM_INVALID,
        "缺少 output_dir：消息化须由 Java Facade 下发绝对 outputDir。",
        400,
    )


def _sanitize_upload_filename(raw_name: str, default_name: str) -> str:
    filename = os.path.basename(str(raw_name or "").strip())
    return filename or default_name


def _form_text(form: Any, *keys: str) -> str:
    """读取 form 文本字段；跳过 UploadFile。"""
    if not hasattr(form, "get"):
        return ""
    for key in keys:
        raw = form.get(key)
        if raw is None:
            continue
        if hasattr(raw, "filename"):
            continue
        text = str(raw).strip()
        if text:
            return text
    return ""


def _augment_result_for_mvp_download(result: Any) -> Any:
    if not isinstance(result, dict):
        return result
    out = dict(result)
    task_dir = str(out.get("task_dir") or "").strip()
    if not task_dir:
        output_dir = str(out.get("output_dir") or "").strip()
        if output_dir:
            task_dir = _platform_task_key_from_output_dir(output_dir)
            out["task_dir"] = task_dir
    download_url = f"/api/download-zip/{task_dir}" if task_dir else None
    out.setdefault("download", {})
    if isinstance(out["download"], dict):
        out["download"] = dict(out["download"])
        out["download"]["download_url"] = download_url
    return out


def _run_task(
    *,
    task_id: str,
    tif_path: str,
    params: dict[str, Any],
    output_root: str | None = None,
    scratch_dir: str | None = None,
) -> None:
    try:
        progress = _progress_store()

        def cb(pct: int, msg: str, stage: int | None = None):
            from common.algorithm_cancel_registry import raise_if_cancelled

            ptid = params.get("prescription_task_id")
            raise_if_cancelled(str(ptid) if ptid is not None else None)
            progress.update(task_id, progress=pct, message=msg, stage=stage)
            from common.algorithm_progress_bus import TYPE_RGB_PRESCRIPTION, publish_algorithm_event

            publish_algorithm_event(
                type=TYPE_RGB_PRESCRIPTION,
                event="progress",
                platform_task_id=str(ptid) if ptid is not None else None,
                algorithm_task_id=task_id,
                progress=pct,
                message=msg,
                stage=stage,
            )

        from service.canonical_algorithm_client import run_rgb as run_canonical_rgb

        from service.farm_scope_postprocess import canonical_params

        result = run_canonical_rgb(
            tif_path,
            _require_output_root(output_root),
            canonical_params(params),
            cb,
        )
        from common.algorithm_cancel_registry import raise_if_cancelled

        _ptid_chk = params.get("prescription_task_id")
        raise_if_cancelled(str(_ptid_chk) if _ptid_chk is not None else None)
        try:
            from service.farm_scope_postprocess import mask_prescription_raster

            result_dict = result if isinstance(result, dict) else {}
            stats = result_dict.get("stats") if isinstance(result_dict.get("stats"), dict) else {}
            primary = (
                result_dict.get("prescription_file")
                or result_dict.get("fertilizer_f_tif")
                or stats.get("fertilizer_f_tif")
                or str(Path(_require_output_root(output_root)) / "fertilizer_rgb.tif")
            )
            if primary and not Path(str(primary)).is_absolute():
                primary = str(Path(_require_output_root(output_root)) / str(primary))
            result_dict["serviceAreaValidation"] = mask_prescription_raster(primary, params)

            run_id = _persist_finish(
                task_id,
                status=RgbRunStatus.SUCCEEDED.code,
                result=result_dict,
            )
        except Exception as persist_exc:
            logger.exception("RGB task PG finish failed after success task_id=%s", task_id)
            progress.fail(task_id, f"计算成功但账本落库失败: {persist_exc}")
            raise

        # 先发 WMS（含多层），再 finish：避免 Java 抢先落库只有主层的 manifest
        if isinstance(result, dict):
            from service.rgb_wms_publish_service import (
                attach_map_service_to_response,
                auto_publish_run_wms_sync,
                get_map_services_for_run,
            )

            try:
                map_service = auto_publish_run_wms_sync(run_id, result=result)
                services = get_map_services_for_run(run_id)
                attach_map_service_to_response(result, map_service, map_services=services or None)
            except Exception as wms_exc:
                logger.exception("RGB WMS publish after success failed task_id=%s: %s", task_id, wms_exc)

        progress.finish(task_id, result)

        try:
            from common.algorithm_progress_bus import TYPE_RGB_PRESCRIPTION, publish_algorithm_event

            ptid = params.get("prescription_task_id")
            if ptid is None and isinstance(result, dict):
                ptid = result.get("prescription_task_id")
            publish_algorithm_event(
                type=TYPE_RGB_PRESCRIPTION,
                event="succeeded",
                platform_task_id=str(ptid) if ptid is not None else None,
                algorithm_task_id=task_id,
                progress=100,
                message="处方生成已完成",
                payload={
                    "runId": str(run_id) if run_id is not None else None,
                    "result": result if isinstance(result, dict) else {},
                },
            )
        except Exception as bus_exc:
            logger.debug("RGB succeeded bus publish skipped: %s", bus_exc)

        # 分析 SUCCESS 后异步打 ZIP 上传 MinIO（不阻塞 finish）
        try:
            ptid = params.get("prescription_task_id")
            if ptid is None and isinstance(result, dict):
                ptid = result.get("prescription_task_id")
            if ptid is not None and run_id is not None:
                from service.rgb_zip_package_service import enqueue_zip_package

                enqueue_zip_package(
                    prescription_task_id=ptid,
                    run_id=run_id,
                    trigger="auto",
                )
            else:
                logger.warning(
                    "RGB skip zip enqueue: missing prescription_task_id task_id=%s run_id=%s",
                    task_id,
                    run_id,
                )
        except Exception as zip_exc:
            logger.exception(
                "RGB zip enqueue failed (analysis already succeeded) task_id=%s: %s",
                task_id,
                zip_exc,
            )
    except Exception as exc:
        from common.algorithm_cancel_registry import AlgorithmCancelled, finish_cancelled

        ptid = params.get("prescription_task_id")
        if isinstance(exc, AlgorithmCancelled) and ptid is not None:
            logger.info("RGB task cancelled task_id=%s platformTaskId=%s", task_id, ptid)
            try:
                progress = _progress_store()
                progress.fail(task_id, "cancelled")
            except Exception:
                pass
            try:
                _persist_finish(task_id, status=RgbRunStatus.FAILED.code, error="cancelled")
            except Exception:
                pass
            finish_cancelled(
                platform_task_id=str(ptid),
                algorithm_type="rgb_prescription",
                algorithm_task_id=task_id,
                run_id=None,
            )
            return

        logger.exception("RGB task failed task_id=%s", task_id)
        try:
            progress = _progress_store()
            cur = progress.get(task_id) or {}
            if RgbRunStatus.from_legacy(cur.get("status")) is not RgbRunStatus.FAILED:
                progress.fail(task_id, str(exc))
        except Exception as store_exc:
            logger.error("RGB fail 写进度亦失败 task_id=%s: %s", task_id, store_exc)
        try:
            _persist_finish(task_id, status=RgbRunStatus.FAILED.code, error=str(exc))
        except Exception as persist_exc:
            logger.error("RGB fail 写 PG 亦失败 task_id=%s: %s", task_id, persist_exc)
        try:
            from common.algorithm_progress_bus import TYPE_RGB_PRESCRIPTION, publish_algorithm_event

            ptid = params.get("prescription_task_id")
            publish_algorithm_event(
                type=TYPE_RGB_PRESCRIPTION,
                event="failed",
                platform_task_id=str(ptid) if ptid is not None else None,
                algorithm_task_id=task_id,
                message=str(exc),
            )
        except Exception as bus_exc:
            logger.debug("RGB failed bus publish skipped: %s", bus_exc)
    finally:
        from common.algorithm_cancel_registry import clear as clear_cancel

        ptid = params.get("prescription_task_id")
        if ptid is not None:
            clear_cancel(str(ptid))
        _cleanup_task_tmp_dir(scratch_dir)


def _run_task_tracked(**kwargs: Any) -> None:
    task_id = str(kwargs.get("task_id") or "")
    try:
        _run_task(**kwargs)
    finally:
        _unregister_active_task(task_id)


def start_prescription_from_path(
    *,
    image_path: str,
    prescription_task_id: str | None = None,
    output_dir: str,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """消息化 / Handler 入口：共享盘绝对路径启动 RGB 处方（异步）。

    ``output_dir`` 须为 Java Facade 下发的绝对目录（…/{taskId}/output）。
    返回 {task_id, run_id}；进度经 algorithm_progress_bus 发出。
    """
    tif_path: str | None = None
    output_root: str | None = None
    task_id: str | None = None
    progress: TaskProgressStore | None = None
    tmp_dir: str | None = None

    try:
        tif_path = _resolve_shared_image_path(image_path)
        ptid = str(prescription_task_id).strip() if prescription_task_id else ""
        output_root = _normalize_absolute_output_dir(output_dir)
        tmp_dir = _ensure_task_tmp_dir_for_output(output_root)

        form_dict: dict[str, Any] = dict(input_params or {})
        params = parse_prescription_params(form_dict)
        if "_service_area_scope" in form_dict:
            params["_service_area_scope"] = form_dict["_service_area_scope"]
        if ptid:
            params["prescription_task_id"] = ptid

        pg = _require_pg()
        progress = _require_progress_store()
        task_id = progress.create_task()
        progress.update(task_id, progress=1, message="使用本地共享路径影像")

        snapshot: dict[str, Any] = {
            "mode": "path",
            "params": {k: v for k, v in params.items() if k != "field_boundary_path"},
            "prescription_task_id": ptid or None,
            "image_path": os.path.basename(tif_path),
            "output_root": output_root,
            "source": "message_bus",
        }

        run_id = _persist_begin(pg, progress, task_id, snapshot)
        progress.update(task_id, message="任务已创建，准备启动后台进程")
        if ptid:
            from common.algorithm_cancel_registry import register as register_cancel

            register_cancel(ptid, algorithm_task_id=task_id, run_id=str(run_id))
        _register_active_task(task_id)
        try:
            _executor.submit(
                _run_task_tracked,
                task_id=task_id,
                tif_path=tif_path,
                params=params,
                output_root=output_root,
                scratch_dir=tmp_dir,
            )
        except Exception:
            _unregister_active_task(task_id)
            raise
        return {"task_id": task_id, "run_id": str(run_id)}
    except Exception:
        if task_id and progress is not None:
            progress.delete(task_id)
        _cleanup_task_tmp_dir(tmp_dir)
        raise


def start_prescription_from_form(form: Any) -> dict[str, Any]:
    """解析 form，创建任务并异步执行。返回 {task_id, run_id}。

    须传 ``image_path`` 与绝对 ``output_dir``（与消息化一致，由调用方指定产物目录）。
    """
    tmp_dir: str | None = None
    try:
        shared_path = _form_text(form, "image_path", "local_path")
        if not shared_path:
            raise AppError(
                ErrorCode.PARAM_INVALID,
                "缺少 image_path：须传影像绝对路径。",
                400,
            )
        output_dir = _form_text(form, "output_dir", "outputDir")
        if not output_dir:
            raise AppError(
                ErrorCode.PARAM_INVALID,
                "缺少 output_dir：须传绝对产物目录（由平台下发）。",
                400,
            )
        tif_path = _resolve_shared_image_path(shared_path)
        ptid = _form_text(form, "prescription_task_id")
        output_root = _normalize_absolute_output_dir(output_dir)

        form_dict: dict[str, Any] = {}
        if hasattr(form, "keys"):
            for k in form.keys():
                form_dict[k] = form.get(k)

        boundary_upload = form.get("boundary_file")
        if boundary_upload is not None and getattr(boundary_upload, "filename", None):
            tmp_dir = _ensure_task_tmp_dir_for_output(output_root)
            bname = _sanitize_upload_filename(getattr(boundary_upload, "filename", ""), "boundary.zip")
            bpath = os.path.join(tmp_dir, bname)
            with open(bpath, "wb") as bf:
                bf.write(boundary_upload.file.read())
            try:
                shp_path = prepare_boundary_from_upload(bpath, work_dir=os.path.join(tmp_dir, "boundary"))
                form_dict["boundary_mode"] = BoundaryMode.SHP.code
                form_dict["field_boundary_path"] = shp_path
            except Exception as e:
                raise AppError(ErrorCode.IMAGE_DATA_INVALID, "边界文件解析失败，请检查上传文件。", 422) from e

        return start_prescription_from_path(
            image_path=tif_path,
            prescription_task_id=ptid or None,
            output_dir=output_root,
            input_params=form_dict,
        )
    except Exception:
        _cleanup_task_tmp_dir(tmp_dir)
        raise


def get_progress(task_id: str) -> dict[str, Any]:
    import time

    progress = _progress_store()
    t = progress.get(task_id)
    if not t:
        raise AppError(ErrorCode.NOT_FOUND, "任务不存在。", 404)

    if _should_fail_orphan_progress(task_id, t.get("status")):
        logger.warning("RGB restart orphan detected task_id=%s", task_id)
        progress.fail(task_id, RGB_ORPHAN_FAIL_MSG)
        try:
            _persist_finish(task_id, status=RgbRunStatus.FAILED.code, error=RGB_ORPHAN_FAIL_MSG)
        except Exception as exc:
            logger.warning("RGB orphan PG reconciliation failed task_id=%s: %s", task_id, exc)
        t = progress.get(task_id) or t

    status = t.get("status", RgbRunStatus.RUNNING.code)
    pct = int(t.get("progress", 0) or 0)
    run_status = RgbRunStatus.from_legacy(status)
    if run_status is RgbRunStatus.SUCCEEDED or pct >= 100:
        msg = "处方生成已完成！"
    elif pct > 0:
        msg = f"处方计算中 ({pct}%)"
    else:
        msg = "处理中..."

    start_t = t.get("start_time")
    elapsed = 0.0
    try:
        if start_t is not None:
            elapsed = max(0.0, round(time.time() - float(start_t), 1))
    except Exception:
        elapsed = 0.0

    normalized = run_status.to_normalized().code
    run_id_str = str(t["run_id"]) if t.get("run_id") is not None else None

    run_vo = None
    if run_id_str:
        try:
            pg = _require_pg()
            entity = rgb_analysis_run_dao.query_by_id(pg, int(run_id_str))
            run_vo = RgbAnalysisRunVO.from_entity(entity)
        except Exception as exc:
            logger.debug("progress 侧查 PG ledger 失败（仍返回缓存进度）: %s", exc)

    result = _augment_result_for_mvp_download(t.get("result"))
    if isinstance(result, dict) and run_id_str and (run_status is RgbRunStatus.SUCCEEDED or pct >= 100):
        from service.rgb_wms_publish_service import (
            attach_map_service_to_response,
            ensure_map_service_for_progress,
            get_map_services_for_run,
        )

        services = get_map_services_for_run(run_id_str)
        existing_services = result.get("mapServices") or result.get("map_services") or []
        need_attach = (
            not result.get("mapService") and not result.get("map_service")
        ) or (isinstance(existing_services, list) and len(services) > len(existing_services))
        if need_attach:
            if not services:
                ensure_map_service_for_progress(run_id_str, result)
                services = get_map_services_for_run(run_id_str)
            primary = next(
                (s for s in services if str(s.get("layerKind") or "") == "prescription_map"),
                services[0] if services else None,
            )
            if not primary:
                primary = ensure_map_service_for_progress(run_id_str, result)
                services = get_map_services_for_run(run_id_str) or services
            attach_map_service_to_response(result, primary, map_services=services or None)

    return {
        "task_id": task_id,
        "run_id": run_vo.run_id if run_vo else run_id_str,
        "progress": t.get("progress", 0),
        "pct": pct,
        "status": run_status.code,
        "normalized_status": normalized,
        "message": t.get("message", "") or msg,
        "logs": t.get("logs", []),
        "stages": t.get("stages", []),
        "elapsed_seconds": elapsed,
        "result": result,
        "error": t.get("error"),
    }


def get_map_services_by_run(run_id: str) -> dict[str, Any]:
    """按 run_id 从 PG 账本读取已发布 WMS（不依赖进度缓存；供 Java 补齐多层 manifest）。"""
    try:
        run_id_int = int(str(run_id).strip())
    except (TypeError, ValueError) as exc:
        raise AppError(ErrorCode.PARAM_INVALID, "run_id 非法。", 400) from exc

    pg = _require_pg()
    entity = rgb_analysis_run_dao.query_by_id(pg, run_id_int)
    if entity is None:
        raise AppError(ErrorCode.NOT_FOUND, "分析任务不存在。", 404)

    from service.rgb_wms_publish_service import (
        attach_map_service_to_response,
        get_map_services_for_run,
    )

    services = get_map_services_for_run(run_id_int)
    payload: dict[str, Any] = {"runId": str(run_id_int), "run_id": str(run_id_int)}
    primary = next(
        (s for s in services if str(s.get("layerKind") or "") == "prescription_map"),
        services[0] if services else None,
    )
    attach_map_service_to_response(payload, primary, map_services=services or None)
    return payload


def delete_run(run_id: str) -> dict[str, Any]:
    """删除 RGB 历史 run：PG 账本 + 进度缓存 + 磁盘产物 + GeoServer（best-effort）。"""
    try:
        run_id_int = int(str(run_id).strip())
    except (TypeError, ValueError) as exc:
        raise AppError(ErrorCode.PARAM_INVALID, "run_id 非法。", 400) from exc

    pg = _require_pg()
    entity = rgb_analysis_run_dao.query_by_id(pg, run_id_int)
    if entity is None:
        raise AppError(ErrorCode.NOT_FOUND, "分析任务不存在。", 404)

    status = RgbRunStatus.from_legacy(entity.status)
    if status is RgbRunStatus.RUNNING:
        raise AppError(ErrorCode.CONFLICT, "运行中的任务不可删除，请等待完成或失败后再试。", 409)

    files_result = _delete_run_files_best_effort_from_entity(entity)
    progress_deleted = False
    task_id = entity.progress_external_task_id
    if task_id:
        try:
            _progress_store().delete(task_id)
            progress_deleted = True
        except Exception as exc:
            logger.warning(
                "RGB delete progress failed run_id=%s task_id=%s: %s",
                run_id_int,
                task_id,
                exc,
            )

    geoserver_result = _unpublish_rgb_wms_best_effort(run_id_int)

    deleted = rgb_analysis_run_dao.delete_by_id(pg, run_id_int)
    if not deleted:
        raise AppError(ErrorCode.NOT_FOUND, "分析任务不存在。", 404)

    return {
        "runId": str(run_id_int),
        "files": files_result,
        "redisDeleted": progress_deleted,
        "progressDeleted": progress_deleted,
        "geoserver": geoserver_result,
    }


def _delete_run_files_best_effort_from_entity(entity: Any) -> dict[str, Any]:
    try:
        out_key = _absolute_output_dir_from_run_entity(entity)
    except Exception as exc:
        return {"deleted": False, "reason": str(exc)}
    return _delete_run_files_best_effort(out_key)


def _delete_run_files_best_effort(task_dir: str | None) -> dict[str, Any]:
    if not task_dir:
        return {"deleted": False, "reason": "empty_task_dir"}
    try:
        out_dir = _resolve_task_output_dir(task_dir)
        if out_dir.is_dir():
            shutil.rmtree(out_dir, ignore_errors=True)
            return {"deleted": True, "path": str(out_dir)}
        return {"deleted": False, "reason": "not_found", "path": str(out_dir)}
    except AppError as exc:
        return {"deleted": False, "reason": str(exc), "path": task_dir}
    except Exception as exc:
        logger.warning("RGB delete files failed task_dir=%s: %s", task_dir, exc)
        return {"deleted": False, "reason": str(exc), "path": task_dir}


def _unpublish_rgb_wms_best_effort(run_id: int) -> dict[str, Any]:
    try:
        from service.rgb_wms_publish_service import unpublish_all_run_wms

        return unpublish_all_run_wms(run_id)
    except Exception as exc:
        logger.warning("RGB GeoServer unpublish failed run_id=%s: %s", run_id, exc)
        return {"run_id": str(run_id), "error": str(exc)}


def resolve_download_file(rel_path: str) -> Path:
    """解析绝对 output 目录下的文件，或 ``{absOutputDir}/{file}``。

    不再扫描本地 upload-temp-dir；须由调用方给出绝对路径。
    """
    raw = str(rel_path or "").strip().replace("\\", "/")
    if not raw or ".." in raw.split("/"):
        raise AppError(ErrorCode.PARAM_INVALID, "非法下载路径。", 400)

    # 绝对路径：直接校验为文件
    if os.path.isabs(raw.replace("/", os.sep)):
        path = Path(raw).expanduser().resolve()
        if path.is_file():
            return path
        raise AppError(ErrorCode.NOT_FOUND, "文件不存在。", 404)

    raise AppError(
        ErrorCode.PARAM_INVALID,
        "须传绝对文件路径（产物目录由平台下发），不再支持相对 taskId 扫描。",
        400,
    )


def resolve_download_zip_path(task_basename: str) -> Path:
    out_dir = _resolve_task_output_dir(task_basename)

    zip_path = out_dir / "project_all_bundle.zip"
    skip_names = {
        zip_path.name.lower(),
        (zip_path.name + ".tmp").lower(),
        (zip_path.name + ".partial").lower(),
    }
    all_rel: list[str] = []
    for root, _dirs, files in os.walk(out_dir):
        for name in files:
            lower = name.lower()
            if lower in skip_names or lower.endswith(".zip.tmp"):
                continue
            # 排除已有 zip（含大疆 *_DJI_Prescription.zip），避免整包嵌套
            if lower.endswith(".zip"):
                continue
            full = os.path.join(root, name)
            all_rel.append(os.path.relpath(full, out_dir).replace("\\", "/"))
    build_zip_from_files(str(out_dir), all_rel, str(zip_path))
    # Preserve Canonical's ready-to-import DJI/RX layout, not just a flat
    # machine TIFF. Copy entries verbatim; do not recompute rates/georeference.
    machine_zip = out_dir / 'prescription_machine.zip'
    if machine_zip.is_file():
        import re
        import zipfile

        with zipfile.ZipFile(machine_zip) as machine, zipfile.ZipFile(zip_path, 'a') as bundle:
            for entry in machine.infolist():
                if entry.is_dir():
                    continue
                if not re.fullmatch(r'DJI/RX/[^/\\:]+\.(?:tif|tfw|prj)', entry.filename, re.IGNORECASE):
                    raise ValueError('Invalid Canonical DJI package entry')
                if entry.filename in bundle.namelist():
                    raise ValueError('Duplicate Canonical DJI package entry')
                bundle.writestr(entry, machine.read(entry))
    # busi：整包建好后清掉大疆侧车 zip / 重复 ms.pdf，目录只留 project_all_bundle.zip
    try:
        from service.satellite_busi_artifacts import cleanup_busi_sidecar_outputs

        cleanup_busi_sidecar_outputs(str(out_dir))
    except Exception:
        pass
    return zip_path


def _task_dir_from_run_entity(entity: Any) -> str:
    """从账本解析平台任务目录名（基名 taskId，供 manifest / 展示）。"""
    td = str(getattr(entity, "task_dir", None) or "").strip()
    if td and td != TASK_OUTPUT_SUBDIR:
        if os.path.isabs(td):
            return _platform_task_key_from_output_dir(td)
        return os.path.basename(td.rstrip("\\/"))
    snap = getattr(entity, "result_snapshot", None)
    if isinstance(snap, dict):
        td = str(snap.get("task_dir") or "").strip()
        if td and td != TASK_OUTPUT_SUBDIR:
            if os.path.isabs(td):
                return _platform_task_key_from_output_dir(td)
            return os.path.basename(td.rstrip("\\/"))
        out_dir = str(snap.get("output_dir") or "").strip()
        if out_dir:
            return _platform_task_key_from_output_dir(out_dir)
    inp = getattr(entity, "input_snapshot", None)
    if isinstance(inp, dict):
        out_root = str(inp.get("output_root") or inp.get("output_dir") or "").strip()
        if out_root:
            return _platform_task_key_from_output_dir(out_root)
    return ""


def _absolute_output_dir_from_run_entity(entity: Any) -> str:
    """从账本解析绝对 output 目录（ZIP / 删除磁盘产物用）。

    优先 result_snapshot.output_dir → input_snapshot.output_root；
    若 task_dir 本身已是绝对路径亦可。
    """
    candidates: list[str] = []
    snap = getattr(entity, "result_snapshot", None)
    if isinstance(snap, dict):
        candidates.append(str(snap.get("output_dir") or "").strip())
    inp = getattr(entity, "input_snapshot", None)
    if isinstance(inp, dict):
        candidates.append(str(inp.get("output_root") or "").strip())
        candidates.append(str(inp.get("output_dir") or "").strip())
    td = str(getattr(entity, "task_dir", None) or "").strip()
    if td:
        candidates.append(td)

    for raw in candidates:
        if not raw:
            continue
        if os.path.isabs(raw):
            return _normalize_absolute_output_dir(raw)
    raise AppError(
        ErrorCode.NOT_FOUND,
        "任务输出目录未知：账本缺少绝对 output_dir（须由分析成功时写入 result_snapshot）。",
        404,
    )


def resolve_download_zip_by_run_id(run_id: str) -> Path:
    """按 run_id 查账本 → 绝对 output_dir → 打包。Java 只传 runId，不感知目录命名规则。"""
    try:
        run_id_int = int(str(run_id).strip())
    except (TypeError, ValueError) as exc:
        raise AppError(ErrorCode.PARAM_INVALID, "run_id 非法。", 400) from exc

    pg = _require_pg()
    entity = rgb_analysis_run_dao.query_by_id(pg, run_id_int)
    if entity is None:
        raise AppError(ErrorCode.NOT_FOUND, "分析任务不存在。", 404)

    out_dir = _absolute_output_dir_from_run_entity(entity)
    return resolve_download_zip_path(out_dir)


def probe_health() -> dict[str, Any]:
    """对外探活：仅 ok / 组件就绪，不暴露 error 原文；PG 短超时 + 断连自愈。"""
    pg_ok = False
    progress_ok = False
    progress_backend = None
    try:
        _require_pg()
        pg_ok = True
    except Exception:
        pg_ok = False
    try:
        store = _require_progress_store()
        progress_ok = True
        progress_backend = store.cache_type
    except Exception:
        progress_ok = False

    return {
        "ok": pg_ok and progress_ok,
        "persistence": {"ok": pg_ok},
        "progress": {"ok": progress_ok, "backend": progress_backend},
    }
