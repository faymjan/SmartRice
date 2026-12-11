"""UAV 消息化成功收尾（轻量模块）。"""
from __future__ import annotations

from typing import Any

from common.logging_utils import get_logger

logger = get_logger("uav_busi_finalize")


def build_result_snapshot(response_data: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "message",
        "mode",
        "statistics",
        "stats",
        "index_type",
        "crop_type",
        "legend_config",
        "output_dir",
        "thematic_files",
        "pdf_file",
        "display_artifacts",
        "mapService",
        "map_service",
        "canonical_execution",
        "scientific_validity",
    )
    return {key: response_data.get(key) for key in keys if key in response_data}


def build_outputs_index(response_data: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def _append(role: str, path_rel: str | None, download_url: str | None, mime: str = "image/tiff") -> None:
        if not path_rel and not download_url:
            return
        items.append(
            {
                "role": role,
                "path_rel": path_rel or "",
                "download_url": download_url or "",
                "mime_type": mime,
            }
        )

    _append(
        "prescription_map",
        response_data.get("prescription_file"),
        response_data.get("prescription_download_url") or response_data.get("prescription_url"),
    )
    _append(
        "prescription_preview",
        None,
        response_data.get("preview_download_url"),
    )
    _append(
        "zip_bundle",
        response_data.get("prescription_zip_file"),
        response_data.get("prescription_zip_url"),
        "application/zip",
    )
    return items


def finalize_busi_uav_success(
    *,
    platform_task_id: str,
    algorithm_task_id: str,
    run_id: int | None,
    response_data: dict[str, Any],
    output_dir: str | None,
    busi_task_dir: str | None = None,
) -> None:
    from common.algorithm_progress_bus import TYPE_UAV_PRESCRIPTION, publish_algorithm_event
    from service.uav_busi_message_service import _persist_busi_finish

    data = dict(response_data or {})
    out = str(output_dir or "").strip()
    if out:
        data["output_dir"] = out

    if run_id is not None:
        _persist_busi_finish(
            run_id=run_id,
            status="succeeded",
            result_snapshot=build_result_snapshot(data),
            outputs_index=build_outputs_index(data),
            task_dir=busi_task_dir,
        )

    publish_algorithm_event(
        type=TYPE_UAV_PRESCRIPTION,
        event="succeeded",
        platform_task_id=str(platform_task_id),
        algorithm_task_id=str(algorithm_task_id),
        progress=100,
        message=str(data.get("message") or "处方生成已完成"),
        payload={
            "runId": str(run_id) if run_id is not None else None,
            "result": data,
        },
    )

    if run_id is not None and out:
        try:
            from service.rgb_zip_package_service import enqueue_zip_package

            enqueue_zip_package(
                prescription_task_id=platform_task_id,
                run_id=run_id,
                trigger="auto",
                output_dir=out,
            )
        except Exception as zip_exc:
            logger.exception(
                "uav zip enqueue failed platformTaskId=%s: %s",
                platform_task_id,
                zip_exc,
            )
