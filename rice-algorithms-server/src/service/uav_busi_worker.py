"""UAV 消息化 worker：busi outputDir + 进度总线 + 收尾。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from common.logging_utils import get_logger
from service.uav_busi_paths import BUSI_OUTPUT_TIF, task_home_from_output_dir
from service.uav_progress_store import progress_manager
from utils.file_utils import force_group_sidecars

logger = get_logger("uav_busi_worker")


def _output_abs(path: str | None) -> str:
    if not path:
        return ""
    return os.path.realpath(os.path.abspath(path))


def _prescription_tif_path(out_dir_abs: str, res: dict[str, Any]) -> str | None:
    busi_path = os.path.join(out_dir_abs, BUSI_OUTPUT_TIF)
    if os.path.isfile(busi_path):
        return busi_path
    raw = (
        res.get("fertilizer_f_tif")
        or (res.get("stats") or {}).get("fertilizer_f_tif")
        or res.get("output_file")
    )
    if raw and os.path.isfile(str(raw)):
        return str(raw)
    return None


def _resolve_image_path(
    *,
    upload_mode: str,
    image_path: str,
    params: dict[str, Any],
    task_id: str,
    task_home: str,
) -> str:
    mode = str(upload_mode or "multi_band").strip().lower()
    if mode != "single_band":
        resolved = _output_abs(image_path)
        if not resolved or not os.path.isfile(resolved):
            raise ValueError(f"影像不存在: {image_path}")
        return resolved

    band_paths = dict(params.get("band_paths") or {})
    mapping = {
        "R": band_paths.get("image_r"),
        "G": band_paths.get("image_g"),
        "RE": band_paths.get("image_re"),
        "NIR": band_paths.get("image_nir"),
    }
    for tag, p in mapping.items():
        if not p or not os.path.isfile(str(p)):
            raise ValueError(f"single_band 缺少有效波段 {tag}: {p}")

    from utils.file_utils import merge_single_bands_to_multiband

    inp = Path(task_home) / "input"
    inp.mkdir(parents=True, exist_ok=True)
    merged = str(inp / f"merged_{task_id}.tif")
    merged_path, used = merge_single_bands_to_multiband(
        {k: str(v) for k, v in mapping.items()},
        merged,
    )
    params["band_order"] = ",".join(used)
    return _output_abs(merged_path)


def _build_response_data(
    *,
    res: dict[str, Any],
    out_dir_abs: str,
    platform_task_id: str,
    map_service: dict[str, Any] | None,
    art: dict[str, Any] | None = None,
) -> dict[str, Any]:
    stats = res.get("stats") or {}
    prescription_abs = _prescription_tif_path(out_dir_abs, res)
    data: dict[str, Any] = {
        "message": "无人机多光谱处方生成成功",
        "mode": stats.get("mode") or res.get("mode") or "quantitative",
        "statistics": stats.get("statistics") or stats,
        "stats": stats,
        "index_type": stats.get("index_type") or res.get("index_type"),
        "output_dir": out_dir_abs,
        "prescription_file": BUSI_OUTPUT_TIF if prescription_abs else None,
        "platform_task_id": platform_task_id,
        "canonical_execution": res.get("canonical_execution") or {},
        "scientific_validity": res.get("scientific_validity") or {},
        "tool_result_envelope": res.get("tool_result_envelope") or {},
        "artifacts": res.get("artifacts") or [],
    }
    if map_service:
        data["mapService"] = map_service
        data["map_service"] = map_service
    if art:
        if art.get("thematic_files"):
            data["thematic_files"] = art["thematic_files"]
        if art.get("pdf_file"):
            data["pdf_file"] = art["pdf_file"]
        if art.get("display_artifacts"):
            data["display_artifacts"] = art["display_artifacts"]
    return data


def run_task_uav_busi(
    task_id: str,
    params: dict[str, Any],
    image_path: str,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, str] | None = None,
) -> None:
    """消息化 worker：写 busi 产物目录并发 succeeded 事件。"""
    meta = dict(path_mode_meta or {})
    platform_task_id = str(
        meta.get("platform_task_id") or params.get("prescription_task_id") or ""
    ).strip()
    run_id_raw = meta.get("run_id") or params.get("run_id")
    run_id: int | None
    try:
        run_id = int(str(run_id_raw)) if run_id_raw is not None else None
    except (TypeError, ValueError):
        run_id = None

    output_dir = str(
        params.get("busi_output_dir")
        or meta.get("requested_output_folder_abs")
        or params.get("output_root")
        or ""
    ).strip()
    if not output_dir:
        progress_manager.fail(task_id, "缺少 busi output_dir")
        return

    out_dir_abs = _output_abs(output_dir)
    os.makedirs(out_dir_abs, exist_ok=True)
    task_home = str(task_home_from_output_dir(out_dir_abs))
    upload_mode = str(params.get("upload_mode") or meta.get("upload_mode") or "multi_band")

    from common.algorithm_progress_bus import TYPE_UAV_PRESCRIPTION, publish_algorithm_event

    def cb(pct: int | None, msg: str, stage_idx: int | None = None) -> None:
        if platform_task_id:
            from common.algorithm_cancel_registry import raise_if_cancelled

            raise_if_cancelled(platform_task_id)
        progress_manager.update(task_id, progress=pct, message=msg, stage_idx=stage_idx)
        if platform_task_id:
            publish_algorithm_event(
                type=TYPE_UAV_PRESCRIPTION,
                event="progress",
                platform_task_id=platform_task_id,
                algorithm_task_id=task_id,
                progress=pct,
                message=msg,
                stage=stage_idx,
                payload={"runId": str(run_id)} if run_id is not None else None,
            )

    try:
        resolved_image = _resolve_image_path(
            upload_mode=upload_mode,
            image_path=image_path,
            params=params,
            task_id=task_id,
            task_home=task_home,
        )
        cb(3, "任务已受理，准备多光谱分析...", 0)
        from service.canonical_algorithm_client import run_uav as run_canonical_uav

        from service.farm_scope_postprocess import canonical_params, mask_prescription_raster

        res = run_canonical_uav(resolved_image, out_dir_abs, canonical_params(params), cb)

        force_group_sidecars(res.get("output_dir") or out_dir_abs)
        res["serviceAreaValidation"] = mask_prescription_raster(
            _prescription_tif_path(out_dir_abs, res), params
        )

        art: dict[str, Any] = {}
        try:
            from service.uav_busi_artifacts import ensure_uav_busi_display_artifacts

            art = ensure_uav_busi_display_artifacts(
                output_dir=out_dir_abs,
                response_data={
                    "platform_task_id": platform_task_id,
                    **res,
                },
                fertilizer_abs=_prescription_tif_path(out_dir_abs, res),
            )
        except Exception as art_exc:
            logger.warning("uav busi artifacts failed task_id=%s: %s", task_id, art_exc)
            art = {}

        map_service = None
        if run_id is not None:
            try:
                from service.uav_busi_wms_service import publish_busi_uav_wms

                tif_abs = _prescription_tif_path(out_dir_abs, res)
                map_service = publish_busi_uav_wms(
                    run_id=run_id,
                    platform_task_id=platform_task_id,
                    tif_abs=str(tif_abs or ""),
                    response_data=res,
                )
            except Exception as wms_exc:
                logger.warning("uav busi wms failed task_id=%s: %s", task_id, wms_exc)

        response_data = _build_response_data(
            res=res,
            out_dir_abs=out_dir_abs,
            platform_task_id=platform_task_id,
            map_service=map_service,
            art=art,
        )

        cb(100, "处方生成已完成", 6)
        progress_manager.finish(task_id, response_data)

        if platform_task_id:
            from common.algorithm_cancel_registry import raise_if_cancelled

            raise_if_cancelled(platform_task_id)
            from service.uav_busi_finalize import finalize_busi_uav_success

            finalize_busi_uav_success(
                platform_task_id=platform_task_id,
                algorithm_task_id=task_id,
                run_id=run_id,
                response_data=response_data,
                output_dir=out_dir_abs,
                busi_task_dir=task_home,
            )

    except Exception as exc:
        from common.algorithm_cancel_registry import AlgorithmCancelled, finish_cancelled

        if isinstance(exc, AlgorithmCancelled) and platform_task_id:
            logger.info("uav busi cancelled task_id=%s platformTaskId=%s", task_id, platform_task_id)
            try:
                progress_manager.fail(task_id, "cancelled")
            except Exception:
                pass
            finish_cancelled(
                platform_task_id=platform_task_id,
                algorithm_type=TYPE_UAV_PRESCRIPTION,
                algorithm_task_id=task_id,
                run_id=run_id,
            )
            return

        logger.exception("uav busi worker failed task_id=%s: %s", task_id, exc)
        msg = str(exc)
        progress_manager.fail(task_id, msg)
        if platform_task_id:
            from service.uav_busi_message_service import _persist_busi_finish

            if run_id is not None:
                _persist_busi_finish(
                    run_id=run_id,
                    status="failed",
                    error_summary={"message": msg, "stage": "pipeline"},
                )
            publish_algorithm_event(
                type=TYPE_UAV_PRESCRIPTION,
                event="failed",
                platform_task_id=platform_task_id,
                algorithm_task_id=task_id,
                message=msg,
                payload={"runId": str(run_id) if run_id is not None else None},
            )
    finally:
        from common.algorithm_cancel_registry import clear as clear_cancel

        if platform_task_id:
            clear_cancel(platform_task_id)
        if not keep_input_file and image_path and os.path.isfile(image_path):
            try:
                os.remove(image_path)
            except OSError:
                pass
