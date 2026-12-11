"""卫星消息化 WMS：不依赖旧 alg_analysis_run，按本地 tif + busi_map_publish 发布。"""
from __future__ import annotations

import os
from typing import Any

from common.logging_utils import get_logger
from common.snowflake_id import next_snowflake_id
from config.deps import get_pg_db
from dao import busi_map_publish_dao
from model.geoserver_params import LegendStyleSpec, LegendZone, WmsPublishRequest
from service.geoserver_publisher_service import GeoserverWmsPublisher, NAME_PREFIX_SATELLITE

logger = get_logger("satellite_busi_wms_service")


def is_auto_publish_wms_enabled() -> bool:
    from config.geoserver_config import load_geoserver_config

    return bool(load_geoserver_config().enabled)


def _lat_lon_bbox_from_response(response_data: dict[str, Any] | None) -> list[float] | None:
    data = response_data or {}
    stats = data.get("statistics") if isinstance(data.get("statistics"), dict) else {}
    for key in ("bounds", "bbox", "latLonBbox", "lat_lon_bbox"):
        raw = stats.get(key) if key in stats else data.get(key)
        if isinstance(raw, (list, tuple)) and len(raw) >= 4:
            try:
                vals = [float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3])]
                # 若疑似 lat,lon,lat,lon → 转 lon,lat,lon,lat
                if abs(vals[0]) <= 90 and abs(vals[2]) <= 90 and abs(vals[1]) > 90:
                    return [vals[1], vals[0], vals[3], vals[2]]
                return vals
            except (TypeError, ValueError):
                continue
    return None


def _default_legend(style_name: str) -> LegendStyleSpec:
    zones = (
        LegendZone(id=1, name="zone_1", color="#2b83ba", label="低"),
        LegendZone(id=2, name="zone_2", color="#abdda4", label="中"),
        LegendZone(id=3, name="zone_3", color="#d7191c", label="高"),
    )
    return LegendStyleSpec(kind="prescription_map", style_name=style_name, zones=zones)


def _legend_for_publish(
    *,
    style_name: str,
    response_data: dict[str, Any] | None,
) -> tuple[LegendStyleSpec, dict[str, Any]]:
    """带量图例：优先 response_data；失败回退默认三档。"""
    try:
        from service.satellite_busi_legend import (
            build_satellite_dose_legend_config,
            legend_snapshot_with_rates,
            legend_style_spec_from_dose_config,
        )

        cfg = build_satellite_dose_legend_config(response_data or {})
        spec = legend_style_spec_from_dose_config(cfg, style_name=style_name)
        snap = legend_snapshot_with_rates(cfg, style_name=style_name)
        return spec, snap
    except Exception as exc:
        logger.warning("[SAT-BUSI-WMS] dose legend fallback: %s", exc)
        legend = _default_legend(style_name)
        return legend, legend.legend_snapshot()


def publish_busi_satellite_wms(
    *,
    run_id: int,
    tif_abs: str,
    response_data: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Best-effort：把处方 GeoTIFF 发到 GeoServer，并写 busi_map_publish。"""
    if not is_auto_publish_wms_enabled():
        logger.debug("[SAT-BUSI-WMS] disabled run_id=%s", run_id)
        return None
    from service.canonical_algorithm_client import resolve_primary_prescription_for_publish

    path = str(resolve_primary_prescription_for_publish(tif_abs, response_data) or "").strip()
    if not path or not os.path.isfile(path):
        logger.warning("[SAT-BUSI-WMS] tif missing run_id=%s path=%s", run_id, path)
        return None

    try:
        pg = get_pg_db()
    except Exception as exc:
        logger.warning("[SAT-BUSI-WMS] pg unavailable run_id=%s: %s", run_id, exc)
        return None

    publish_id = next_snowflake_id()
    gs_publish_id = str(run_id)
    legend, legend_snapshot = _legend_for_publish(
        style_name=f"rx_style_{gs_publish_id}",
        response_data=response_data,
    )

    try:
        busi_map_publish_dao.insert_pending(
            pg,
            publish_id=publish_id,
            run_id=int(run_id),
            layer_kind="prescription_map",
            output_role="prescription_map",
            publish_state={"status": "pending"},
            legend_snapshot=legend_snapshot,
        )
    except Exception as exc:
        logger.error("[SAT-BUSI-WMS] insert_pending failed; publish aborted run_id=%s: %s", run_id, exc)
        return None

    request = WmsPublishRequest(
        publish_id=gs_publish_id,
        file_path=path,
        legend=legend,
        name_prefix=NAME_PREFIX_SATELLITE,
        layer_title=f"Satellite RX rx_{run_id}",
    )
    try:
        publisher = GeoserverWmsPublisher()
        publish_result = publisher.publish(request)
    except Exception as exc:
        try:
            busi_map_publish_dao.mark_failed(
                pg,
                publish_id=publish_id,
                publish_state={"status": "failed", "last_error": str(exc)[:500]},
            )
        except Exception:
            pass
        logger.exception("[SAT-BUSI-WMS] geoserver publish failed run_id=%s", run_id)
        return None

    geoserver = dict(publish_result.geoserver or {})
    lat = list(geoserver.get("lat_lon_bbox") or []) or _lat_lon_bbox_from_response(response_data) or []
    if lat and "lat_lon_bbox" not in geoserver:
        geoserver["lat_lon_bbox"] = lat

    try:
        busi_map_publish_dao.mark_succeeded(
            pg,
            publish_id=publish_id,
            geoserver=geoserver,
            publish_state=publish_result.publish_state or {"status": "succeeded"},
            legend_snapshot=legend_snapshot,
        )
    except Exception as exc:
        logger.error("[SAT-BUSI-WMS] mark_succeeded failed; rolling back layer run_id=%s: %s", run_id, exc)
        try:
            publisher.unpublish_run(run_id, name_prefix=NAME_PREFIX_SATELLITE)
        except Exception as cleanup_exc:
            logger.error("[SAT-BUSI-WMS] rollback unpublish failed run_id=%s: %s", run_id, cleanup_exc)
        try:
            busi_map_publish_dao.mark_failed(
                pg,
                publish_id=publish_id,
                publish_state={"status": "failed", "reason_code": "AUTHORITATIVE_REF_SAVE_FAILED"},
            )
        except Exception:
            pass
        return None

    payload = {
        "publishId": str(publish_id),
        "runId": str(run_id),
        "layerKind": "prescription_map",
        "title": "卫星处方",
        "workspace": str(geoserver.get("workspace") or ""),
        "layerName": str(geoserver.get("layer_name") or ""),
        "wmsUrl": str(geoserver.get("wms_url") or ""),
        "wmsGetmapLayers": str(geoserver.get("wms_getmap_layers") or ""),
        "legendSnapshot": legend_snapshot,
        "latLonBbox": lat,
        "lat_lon_bbox": lat,
        "isPublished": True,
        "defaultVisible": True,
        "otherParams": geoserver.get("other_params") or {},
    }
    if not payload["wmsUrl"] or not payload["wmsGetmapLayers"]:
        logger.warning("[SAT-BUSI-WMS] publish result missing wms fields run_id=%s", run_id)
        return None
    logger.info(
        "[SAT-BUSI-WMS] succeeded run_id=%s layer=%s",
        run_id,
        payload["wmsGetmapLayers"],
    )
    return payload
