"""UAV 消息化入口：从 busi payload 启动多光谱处方（异步）。"""
from __future__ import annotations

import os
from typing import Any

from common.logging_utils import get_logger
from common.snowflake_id import next_snowflake_id

logger = get_logger("uav_busi_message_service")


def start_uav_from_busi(
    *,
    prescription_task_id: str,
    output_dir: str,
    upload_mode: str,
    image_path: str | None = None,
    band_paths: dict[str, str] | None = None,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """消息化 / Handler 入口：共享盘路径启动 UAV 处方（异步）。"""
    from service.uav_busi_paths import ensure_absolute_output_dir
    from service.uav_progress_store import progress_manager
    from service.uav_algorithm_service import enqueue_generate_prescription
    from service.uav_busi_worker import run_task_uav_busi

    out = ensure_absolute_output_dir(output_dir)
    mode = str(upload_mode or "multi_band").strip().lower()
    params = dict(input_params or {})
    params["upload_mode"] = mode
    params["prescription_task_id"] = str(prescription_task_id)
    params["busi_output_dir"] = str(out)
    params["output_root"] = str(out)

    if mode == "single_band":
        paths = {str(k): str(v) for k, v in (band_paths or {}).items() if v}
        params["band_paths"] = paths
        resolved_image = None
    else:
        if not image_path or not str(image_path).strip():
            raise ValueError("multi_band 缺少 imagePath")
        resolved_image = os.path.realpath(os.path.abspath(str(image_path).strip()))
        if not os.path.isfile(resolved_image):
            raise ValueError(f"影像不存在: {resolved_image}")

    task_id = progress_manager.create_task()
    run_id = next_snowflake_id()
    snapshot: dict[str, Any] = {
        "upload_mode": mode,
        "prescription_task_id": str(prescription_task_id),
        "output_dir": str(out),
        "image_path": resolved_image,
        "band_paths": params.get("band_paths"),
        "params": {k: v for k, v in params.items() if k != "band_paths"},
        "source": "message_bus",
    }

    _persist_busi_begin(
        run_id=run_id,
        platform_task_id=str(prescription_task_id),
        progress_external_task_id=task_id,
        input_snapshot=snapshot,
    )

    try:
        progress_manager.set_run_id(task_id, run_id)
    except Exception:
        pass

    img_for_worker = resolved_image or ""
    enqueue_generate_prescription(
        task_id=task_id,
        params=params,
        img_path=img_for_worker,
        keep_input_file=True,
        path_mode_meta={
            "busi": "1",
            "platform_task_id": str(prescription_task_id),
            "run_id": str(run_id),
            "requested_output_folder_abs": str(out),
            "upload_mode": mode,
        },
        runner=run_task_uav_busi,
        runner_inline=run_task_uav_busi,
    )

    from common.algorithm_cancel_registry import register as register_cancel

    register_cancel(
        str(prescription_task_id),
        algorithm_task_id=task_id,
        run_id=str(run_id),
    )

    logger.info(
        "uav busi start accepted platformTaskId=%s task_id=%s run_id=%s output_dir=%s",
        prescription_task_id,
        task_id,
        run_id,
        out,
    )
    return {"task_id": task_id, "run_id": str(run_id)}


def _persist_busi_begin(
    *,
    run_id: int,
    platform_task_id: str,
    progress_external_task_id: str,
    input_snapshot: dict[str, Any],
) -> None:
    from config.deps import get_pg_db
    from dao import busi_analysis_run_dao

    ptid: int | None
    try:
        ptid = int(str(platform_task_id).strip())
    except (TypeError, ValueError):
        ptid = None

    pg = get_pg_db()
    busi_analysis_run_dao.insert_one(
        pg,
        run_id=run_id,
        algorithm_type="uav_multispectral",
        run_type="async_upload",
        status="running",
        platform_task_id=ptid,
        progress_external_task_id=progress_external_task_id,
        input_snapshot=input_snapshot,
        caller_system="smart-rice",
    )


def _persist_busi_finish(
    *,
    run_id: int,
    status: str,
    result_snapshot: dict[str, Any] | None = None,
    outputs_index: Any = None,
    error_summary: dict[str, Any] | None = None,
    task_dir: str | None = None,
) -> None:
    from config.deps import get_pg_db
    from dao import busi_analysis_run_dao

    try:
        pg = get_pg_db()
        busi_analysis_run_dao.update_status(
            pg,
            run_id=run_id,
            status=status,
            task_dir=task_dir,
            result_snapshot=result_snapshot,
            outputs_index=outputs_index,
            error_summary=error_summary,
        )
    except Exception as exc:
        logger.warning("busi_analysis_run finish failed run_id=%s: %s", run_id, exc)
