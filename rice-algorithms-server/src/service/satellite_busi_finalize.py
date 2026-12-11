"""卫星消息化成功收尾（轻量模块，避免拉起 geopandas/sklearn）。

供 ZIP 入队、busi 账本落盘；``satellite_rx_service`` 在运行时调用。
"""
from __future__ import annotations

from typing import Any

from common.logging_utils import get_logger

logger = get_logger("satellite_busi_finalize")


def build_result_snapshot(response_data: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "message",
        "mode",
        "mode_decision",
        "decision",
        "scene_metadata",
        "statistics",
        "nitrogen_statistics",
        "recommendation_summary",
        "recommendation_units",
        "quality_trace",
        "actionable_explain",
        "download_assets",
        "execution_layer",
        "diagnosis_layer",
        "prescription_semantics",
        "crop_strategy",
        "primary_index_policy",
        "agronomy_config_version",
        "agronomy_threshold_snapshot",
        "crop_calibration",
        "region_code",
        "index_type",
        "push_mode",
        "push_message",
        "allow_quant",
        "crop_type",
        "legend_config",
        "output_dir",
        "thematic_files",
        "pdf_file",
        "display_artifacts",
        "canonical_execution",
        "scientific_validity",
        "satellite_source_provenance",
        "satellite_result_provenance_gap",
    )
    return {key: response_data.get(key) for key in keys if key in response_data}


def build_outputs_index(response_data: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def _append(
        role: str,
        path_rel: str | None,
        download_url: str | None,
        mime_type: str = "image/tiff",
    ) -> None:
        if not path_rel and not download_url:
            return
        items.append(
            {
                "role": role,
                "path_rel": path_rel or "",
                "download_url": download_url or "",
                "mime_type": mime_type,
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
    if response_data.get("download_task_url"):
        _append("qr_download", None, response_data.get("download_task_url"), "text/uri-list")

    return items


def resolve_auto_rx_wms_publisher(platform_task_id: str | None) -> tuple[str, str]:
    """返回 (kind, fn_name)。消息化必须带 platform_task_id，否则失败。"""
    ptid = str(platform_task_id or "").strip()
    if not ptid:
        raise ValueError("消息化卫星任务缺少 platform_task_id，无法发布 WMS")
    return ("busi", "publish_busi_satellite_wms")


def finalize_busi_auto_rx_success(
    *,
    platform_task_id: str,
    algorithm_task_id: str,
    run_id: int | None,
    response_data: dict[str, Any],
    output_dir: str | None,
    busi_task_dir: str | None = None,
) -> None:
    """消息化成功收尾：busi 账本 + 事件 + ZIP 入队（ZIP 失败不阻断）。"""
    from common.algorithm_progress_bus import (
        TYPE_SATELLITE_PRESCRIPTION,
        publish_algorithm_event,
    )
    from service.satellite_busi_message_service import _persist_busi_finish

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
        type=TYPE_SATELLITE_PRESCRIPTION,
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
                "satellite zip enqueue failed (analysis already succeeded) platformTaskId=%s: %s",
                platform_task_id,
                zip_exc,
            )
    elif run_id is not None:
        logger.warning(
            "satellite skip zip enqueue: missing output_dir platformTaskId=%s run_id=%s",
            platform_task_id,
            run_id,
        )
