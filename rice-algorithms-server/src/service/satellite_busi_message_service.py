"""卫星消息化入口：从 busi payload 启动 STAC 自动处方（异步）。

与 service.satellite_algorithm_service（HTTP deps/进度）分离，避免覆盖。
"""
from __future__ import annotations

from typing import Any

from common.logging_utils import get_logger
from common.snowflake_id import next_snowflake_id
from common.handlers.satellite_command_handler import build_gen_rx_kwargs

logger = get_logger("satellite_busi_message_service")


def start_satellite_from_busi(
    *,
    aoi_geojson: Any,
    prescription_task_id: str,
    output_dir: str,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """消息化 / Handler 入口：AOI + 参数启动卫星自动处方（异步）。

    ``output_dir`` 须为 Java Facade 下发的绝对目录（…/{taskId}/output）。
    返回 {task_id, run_id}；进度经 algorithm_progress_bus 发出。
    """
    from model.dto.satellite import GenRxFromAutoDTO
    from service.satellite_busi_paths import ensure_absolute_output_dir
    from service.satellite_progress_store import progress_manager
    from service.satellite_rx_service import (
        enqueue_auto_rx,
        release_auto_rx_slot,
        try_acquire_auto_rx_slot,
    )

    out = ensure_absolute_output_dir(output_dir)
    kwargs = build_gen_rx_kwargs(
        aoi_geojson=aoi_geojson,
        prescription_task_id=str(prescription_task_id),
        input_params=input_params,
    )
    req = GenRxFromAutoDTO(**kwargs)
    payload = req.model_dump()
    if isinstance(input_params, dict) and "_service_area_scope" in input_params:
        payload["_service_area_scope"] = input_params["_service_area_scope"]
    payload["prescription_task_id"] = str(prescription_task_id)
    payload["output_dir"] = str(out)
    payload["external_base_url"] = payload.get("external_base_url") or ""

    task_id = progress_manager.create_task(pipeline="auto_rx")
    acquired, conflict_task_id = try_acquire_auto_rx_slot(task_id)
    if not acquired:
        progress_manager.fail(task_id, f"已有自动分析任务进行中 (taskId={conflict_task_id})")
        raise RuntimeError(
            f"已有自动分析任务进行中，请等待完成后再试。冲突 taskId={conflict_task_id}"
        )

    run_id = next_snowflake_id()
    try:
        _persist_busi_begin(
            run_id=run_id,
            platform_task_id=str(prescription_task_id),
            progress_external_task_id=task_id,
            input_snapshot=payload,
        )
    except Exception:
        release_auto_rx_slot(task_id)
        try:
            progress_manager.fail(task_id, "任务账本写入失败")
        except Exception:
            pass
        raise

    try:
        progress_manager.set_run_id(task_id, run_id)
    except Exception:
        pass

    try:
        enqueue_auto_rx(task_id=task_id, payload=payload, run_id=run_id)
    except Exception as exc:
        release_auto_rx_slot(task_id)
        try:
            progress_manager.fail(task_id, str(exc))
        except Exception:
            pass
        _persist_busi_finish(
            run_id=run_id,
            status="failed",
            error_summary={"message": f"任务入队失败: {exc}", "stage": "enqueue"},
        )
        raise

    from common.algorithm_cancel_registry import register as register_cancel

    register_cancel(
        str(prescription_task_id),
        algorithm_task_id=task_id,
        run_id=str(run_id),
    )

    logger.info(
        "satellite busi start accepted platformTaskId=%s task_id=%s run_id=%s output_dir=%s",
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
        algorithm_type="satellite",
        run_type="async_auto",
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
