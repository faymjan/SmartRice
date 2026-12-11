"""UAV 命令 Handler：消费 start，调用消息化真算入口。"""
from __future__ import annotations

import json
from typing import Any

from common.algorithm_message_router import build_envelope, emit_event, register_handler
from common.logging_utils import get_logger

logger = get_logger("uav_command_handler")

TYPE_UAV = "uav_prescription"

_REQUIRED_SINGLE_BAND_KEYS = ("image_r", "image_g", "image_re", "image_nir")


def start_uav_from_busi(
    *,
    prescription_task_id: str,
    output_dir: str,
    upload_mode: str,
    image_path: str | None = None,
    band_paths: dict[str, str] | None = None,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """供 Handler / 单测注入；默认委托 service 真算入口。"""
    from service.uav_busi_message_service import start_uav_from_busi as _impl

    return _impl(
        prescription_task_id=prescription_task_id,
        output_dir=output_dir,
        upload_mode=upload_mode,
        image_path=image_path,
        band_paths=band_paths,
        input_params=input_params,
    )


def _parse_input_params(raw: Any) -> dict[str, Any]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return {}
    return raw if isinstance(raw, dict) else {}


def _normalize_upload_mode(payload: dict[str, Any], params: dict[str, Any]) -> str:
    mode = (
        payload.get("uploadMode")
        or payload.get("upload_mode")
        or params.get("uploadMode")
        or params.get("upload_mode")
        or "multi_band"
    )
    return str(mode).strip().lower() or "multi_band"


def handle_uav_command(envelope: dict[str, Any]) -> None:
    action = str(envelope.get("action") or "")
    platform_task_id = str(envelope.get("platformTaskId") or "")
    payload = envelope.get("payload") or {}
    if action == "cancel":
        from common.algorithm_cancel_registry import publish_cancelled_event, request_cancel

        if request_cancel(platform_task_id):
            logger.info("uav cancel requested platformTaskId=%s", platform_task_id)
            return
        publish_cancelled_event(
            platform_task_id=platform_task_id,
            algorithm_type=TYPE_UAV,
        )
        return
    if action != "start":
        logger.warning("unsupported uav action=%s", action)
        return

    output_dir = payload.get("outputDir") or payload.get("output_dir")
    if not output_dir or not str(output_dir).strip():
        emit_event(
            build_envelope(
                type=TYPE_UAV,
                action="failed",
                platform_task_id=platform_task_id,
                message="missing outputDir in start payload",
            )
        )
        return

    raw_params = _parse_input_params(payload.get("inputParams") or payload.get("input_params"))
    raw_params["_service_area_scope"] = payload.get("serviceAreaScope") or payload.get("service_area_scope")
    upload_mode = _normalize_upload_mode(payload, raw_params)

    image_path = payload.get("imagePath") or payload.get("image_path")
    band_paths = payload.get("bandPaths") or payload.get("band_paths")
    if not isinstance(band_paths, dict):
        band_paths = {}

    if upload_mode == "single_band":
        missing = [k for k in _REQUIRED_SINGLE_BAND_KEYS if not str(band_paths.get(k) or "").strip()]
        if missing:
            emit_event(
                build_envelope(
                    type=TYPE_UAV,
                    action="failed",
                    platform_task_id=platform_task_id,
                    message=f"missing bandPaths for single_band: {', '.join(missing)}",
                )
            )
            return
        image_path = None
    else:
        if not image_path or not str(image_path).strip():
            emit_event(
                build_envelope(
                    type=TYPE_UAV,
                    action="failed",
                    platform_task_id=platform_task_id,
                    message="missing imagePath for multi_band",
                )
            )
            return
        band_paths = None

    try:
        result = start_uav_from_busi(
            prescription_task_id=platform_task_id,
            output_dir=str(output_dir).strip(),
            upload_mode=upload_mode,
            image_path=str(image_path).strip() if image_path else None,
            band_paths=band_paths if band_paths else None,
            input_params=raw_params,
        )
        logger.info(
            "UAV start accepted platformTaskId=%s algorithmTaskId=%s runId=%s",
            platform_task_id,
            (result or {}).get("task_id"),
            (result or {}).get("run_id"),
        )
    except Exception as exc:
        logger.exception("UAV start failed platformTaskId=%s", platform_task_id)
        emit_event(
            build_envelope(
                type=TYPE_UAV,
                action="failed",
                platform_task_id=platform_task_id,
                message=str(exc),
            )
        )


def register() -> None:
    register_handler(TYPE_UAV, handle_uav_command)


register()
