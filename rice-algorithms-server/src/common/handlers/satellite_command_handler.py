"""卫星命令 Handler：消费 start，调用 STAC 真算入口（非 stub）。"""
from __future__ import annotations

import json
from typing import Any

from common.algorithm_message_router import build_envelope, emit_event, register_handler
from common.logging_utils import get_logger

logger = get_logger("satellite_command_handler")

TYPE_SATELLITE = "satellite_prescription"


def build_gen_rx_kwargs(
    *,
    aoi_geojson: Any,
    prescription_task_id: str,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """将 Facade payload（camelCase inputParams）映射为 GenRxFromAutoDTO 字段。"""
    params = dict(input_params or {})

    def pick(*keys: str, default: Any = None) -> Any:
        for k in keys:
            if k in params and params[k] is not None and params[k] != "":
                return params[k]
        return default

    return {
        "aoi_geojson": aoi_geojson,
        "date_start": pick("dateStart", "date_start"),
        "date_end": pick("dateEnd", "date_end"),
        "max_cloud_cover": pick("maxCloudCover", "max_cloud_cover", default=15),
        "fertilizer_type": pick("fertilizerType", "fertilizer_type", default="urea"),
        "nitrogen_percent": pick("nitrogenPercent", "nitrogen_percent"),
        "Ns": pick("ns", "Ns", default=100.0),
        "DAT": pick("dat", "DAT", default=30),
        "R_product": pick("rProduct", "R_product", default=15.0),
        "crop_type": pick("cropType", "crop_type", default="rice"),
        "target_fertilization_date": pick("targetFertilizationDate", "target_fertilization_date"),
        "max_scene_age_days": pick("maxSceneAgeDays", "max_scene_age_days", default=10),
        "qualitative_cloud_threshold": pick(
            "qualitativeCloudThreshold", "qualitative_cloud_threshold", default=25.0
        ),
        "preferred_scene_id": pick("preferredSceneId", "preferred_scene_id"),
        "push_mode": pick("pushMode", "push_mode", default="local_qr"),
        "drone_sn": pick("droneSn", "drone_sn", default="") or "",
        "region_code": pick("regionCode", "region_code"),
        "prescription_task_id": str(prescription_task_id),
    }


def start_satellite_from_busi(
    *,
    aoi_geojson: Any,
    prescription_task_id: str,
    output_dir: str,
    input_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """供 Handler / 单测注入；默认委托 service 真算入口。"""
    from service.satellite_busi_message_service import start_satellite_from_busi as _impl

    return _impl(
        aoi_geojson=aoi_geojson,
        prescription_task_id=prescription_task_id,
        output_dir=output_dir,
        input_params=input_params,
    )


def _parse_input_params(raw: Any) -> dict[str, Any]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return {}
    return raw if isinstance(raw, dict) else {}


def handle_satellite_command(envelope: dict[str, Any]) -> None:
    action = str(envelope.get("action") or envelope.get("event") or "")
    platform_task_id = str(envelope.get("platformTaskId") or "")
    payload = envelope.get("payload") or {}
    if action == "cancel":
        from common.algorithm_cancel_registry import publish_cancelled_event, request_cancel

        if request_cancel(platform_task_id):
            logger.info("satellite cancel requested platformTaskId=%s", platform_task_id)
            return
        publish_cancelled_event(
            platform_task_id=platform_task_id,
            algorithm_type=TYPE_SATELLITE,
        )
        return
    if action != "start":
        logger.warning("unsupported satellite action=%s", action)
        return

    aoi = payload.get("aoiGeojson") or payload.get("aoi_geojson")
    if isinstance(aoi, str):
        try:
            aoi = json.loads(aoi)
        except Exception:
            aoi = None
    if not aoi:
        emit_event(
            build_envelope(
                type=TYPE_SATELLITE,
                action="failed",
                platform_task_id=platform_task_id,
                message="missing aoiGeojson in start payload",
            )
        )
        return

    output_dir = payload.get("outputDir") or payload.get("output_dir")
    if not output_dir or not str(output_dir).strip():
        emit_event(
            build_envelope(
                type=TYPE_SATELLITE,
                action="failed",
                platform_task_id=platform_task_id,
                message="missing outputDir in start payload",
            )
        )
        return

    raw_params = _parse_input_params(
        payload.get("inputParams") or payload.get("input_params") or {}
    )
    raw_params["_service_area_scope"] = payload.get("serviceAreaScope") or payload.get("service_area_scope")
    preferred = payload.get("preferredSceneId") or payload.get("preferred_scene_id")
    if preferred and "preferredSceneId" not in raw_params and "preferred_scene_id" not in raw_params:
        raw_params["preferredSceneId"] = preferred
    mapped = build_gen_rx_kwargs(
        aoi_geojson=aoi,
        prescription_task_id=platform_task_id,
        input_params=raw_params,
    )
    if not mapped.get("date_start") or not mapped.get("date_end"):
        emit_event(
            build_envelope(
                type=TYPE_SATELLITE,
                action="failed",
                platform_task_id=platform_task_id,
                message="missing dateStart/dateEnd in inputParams",
            )
        )
        return

    try:
        result = start_satellite_from_busi(
            aoi_geojson=aoi,
            prescription_task_id=platform_task_id,
            output_dir=str(output_dir).strip(),
            input_params=raw_params,
        )
        logger.info(
            "satellite start accepted platformTaskId=%s algorithmTaskId=%s runId=%s",
            platform_task_id,
            (result or {}).get("task_id"),
            (result or {}).get("run_id"),
        )
    except Exception as exc:
        logger.exception("satellite start failed platformTaskId=%s", platform_task_id)
        emit_event(
            build_envelope(
                type=TYPE_SATELLITE,
                action="failed",
                platform_task_id=platform_task_id,
                message=str(exc),
            )
        )


def register() -> None:
    register_handler(TYPE_SATELLITE, handle_satellite_command)


register()
