"""RGB 命令 Handler：消费 start，调用真算入口（非 stub）。"""
from __future__ import annotations

from typing import Any

from common.algorithm_message_router import build_envelope, emit_event, register_handler
from common.logging_utils import get_logger

logger = get_logger("rgb_command_handler")

TYPE_RGB = "rgb_prescription"


def start_prescription_from_path(
    *,
    image_path: str,
    prescription_task_id: str,
    output_dir: str,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """供 Handler / 单测注入；默认委托 service 真算入口。"""
    from service.rgb_algorithm_service import start_prescription_from_path as _impl

    return _impl(
        image_path=image_path,
        prescription_task_id=prescription_task_id,
        output_dir=output_dir,
        input_params=input_params,
    )


def handle_rgb_command(envelope: dict[str, Any]) -> None:
    action = str(envelope.get("action") or "")
    platform_task_id = str(envelope.get("platformTaskId"))
    payload = envelope.get("payload") or {}
    if action == "cancel":
        from common.algorithm_cancel_registry import publish_cancelled_event, request_cancel

        if request_cancel(platform_task_id):
            logger.info("rgb cancel requested platformTaskId=%s", platform_task_id)
            return
        publish_cancelled_event(
            platform_task_id=platform_task_id,
            algorithm_type=TYPE_RGB,
        )
        return
    if action != "start":
        logger.warning("unsupported rgb action=%s", action)
        return

    image_path = payload.get("imagePath") or payload.get("image_path")
    if not image_path:
        emit_event(
            build_envelope(
                type=TYPE_RGB,
                action="failed",
                platform_task_id=platform_task_id,
                message="missing imagePath in start payload",
            )
        )
        return

    output_dir = payload.get("outputDir") or payload.get("output_dir")
    if not output_dir or not str(output_dir).strip():
        emit_event(
            build_envelope(
                type=TYPE_RGB,
                action="failed",
                platform_task_id=platform_task_id,
                message="missing outputDir in start payload",
            )
        )
        return

    raw_params = payload.get("inputParams") or payload.get("input_params") or {}
    if isinstance(raw_params, str):
        import json

        try:
            raw_params = json.loads(raw_params)
        except Exception:
            raw_params = {}
    if not isinstance(raw_params, dict):
        raw_params = {}
    raw_params["_service_area_scope"] = payload.get("serviceAreaScope") or payload.get("service_area_scope")

    try:
        result = start_prescription_from_path(
            image_path=str(image_path),
            prescription_task_id=platform_task_id,
            output_dir=str(output_dir).strip(),
            input_params=raw_params,
        )
        logger.info(
            "RGB start accepted platformTaskId=%s algorithmTaskId=%s runId=%s",
            platform_task_id,
            (result or {}).get("task_id"),
            (result or {}).get("run_id"),
        )
    except Exception as exc:
        logger.exception("RGB start failed platformTaskId=%s", platform_task_id)
        emit_event(
            build_envelope(
                type=TYPE_RGB,
                action="failed",
                platform_task_id=platform_task_id,
                message=str(exc),
            )
        )


def register() -> None:
    register_handler(TYPE_RGB, handle_rgb_command)


register()
