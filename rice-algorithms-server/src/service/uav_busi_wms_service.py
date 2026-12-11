"""UAV 消息化 WMS：对齐 WmsPublishRequest + uav_legend + busi_map_publish。"""
from __future__ import annotations

import os
from typing import Any

import numpy as np
import rasterio
from rasterio.windows import Window, bounds as window_bounds
from rasterio.warp import transform_bounds

from common.logging_utils import get_logger
from common.snowflake_id import next_snowflake_id
from common.uav_legend import (
    DEFAULT_ZONE_COLORS,
    DEFAULT_ZONE_COLORS_4,
    DEFAULT_ZONE_COLORS_5,
    PRESENTATION_PALETTE,
    build_legend_config_from_result_snapshot,
    enrich_result_snapshot_legend_config,
    legend_style_spec_from_uav_legend,
    resolve_legend_config_from_run,
)
from config.deps import get_pg_db
from dao import busi_map_publish_dao
from model.geoserver_params import WmsPublishRequest
from service.geoserver_publisher_service import GeoserverWmsPublisher, NAME_PREFIX_UAV
from service.satellite_busi_wms_service import _lat_lon_bbox_from_response, is_auto_publish_wms_enabled

logger = get_logger("uav_busi_wms_service")


def valid_prescription_lat_lon_bbox(path: str) -> dict[str, Any] | None:
    """Read only the published primary raster mask, blockwise and without clipping.

    Returns the exact valid-pixel footprint for camera fitting. It never
    rewrites pixels, thresholds, transform, CRS, or output precision.
    """
    try:
        with rasterio.open(path) as dataset:
            if dataset.crs is None:
                return None
            min_row, min_col = dataset.height, dataset.width
            max_row, max_col = -1, -1
            for _, window in dataset.block_windows(1):
                valid = dataset.dataset_mask(window=window) > 0
                rows, cols = np.nonzero(valid)
                if not rows.size:
                    continue
                min_row = min(min_row, int(window.row_off) + int(rows.min()))
                max_row = max(max_row, int(window.row_off) + int(rows.max()))
                min_col = min(min_col, int(window.col_off) + int(cols.min()))
                max_col = max(max_col, int(window.col_off) + int(cols.max()))
            if max_row < min_row or max_col < min_col:
                return None
            valid_window = Window(min_col, min_row, max_col - min_col + 1, max_row - min_row + 1)
            source_bounds = window_bounds(valid_window, dataset.transform)
            bbox = transform_bounds(dataset.crs, 'EPSG:4326', *source_bounds)
            return {
                'validLatLonBbox': list(bbox),
                'validExtentSource': 'PRIMARY_PRESCRIPTION_RASTER_MASK',
                'prescriptionCrs': str(dataset.crs),
                'prescriptionTransform': list(dataset.transform)[:6],
            }
    except Exception as exc:
        logger.warning('[UAV-BUSI-WMS] valid raster extent unavailable errorClass=%s', type(exc).__name__)
        return None


def _result_snapshot_from_response(response_data: dict[str, Any] | None) -> dict[str, Any]:
    data = dict(response_data or {})
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    statistics = data.get("statistics") if isinstance(data.get("statistics"), dict) else {}
    merged = {**statistics, **stats, **data}
    return enrich_result_snapshot_legend_config(merged)


def _legend_for_publish(
    *,
    style_name: str,
    response_data: dict[str, Any] | None,
) -> tuple[Any, dict[str, Any]]:
    snapshot = _result_snapshot_from_response(response_data)
    cfg = snapshot.get("legend_config")
    if not isinstance(cfg, dict) or not cfg.get("kind"):
        cfg = build_legend_config_from_result_snapshot(snapshot)
    if not cfg:
        cfg = resolve_legend_config_from_run({"result_snapshot": snapshot})
    # The legacy demo ramp is presentation, not a Canonical rate/classification
    # contract. Normalize it once for both GeoServer SLD and persisted legend;
    # preserve an explicit non-demo business palette unchanged.
    if cfg.get('palette') in (None, '', 'RdYlGn_r') and isinstance(cfg.get('zones'), list):
        zones = cfg['zones']
        colors = DEFAULT_ZONE_COLORS_5 if len(zones) >= 5 else DEFAULT_ZONE_COLORS_4 if len(zones) == 4 else DEFAULT_ZONE_COLORS
        cfg = {**cfg, 'palette': PRESENTATION_PALETTE,
               'zones': [{**zone, 'color': colors[index % len(colors)]}
                         for index, zone in enumerate(zones) if isinstance(zone, dict)]}
    spec = legend_style_spec_from_uav_legend(cfg, style_name=style_name)
    snapshot = spec.legend_snapshot()
    # Retain the exact unit/rates used to style the primary raster. The UI
    # must not relabel Canonical machine kg/mu statistics as kg/ha.
    snapshot['unit'] = cfg.get('unit', 'kg/ha')
    for zone, configured in zip(snapshot['zones'], cfg.get('zones') or []):
        if 'rate' in configured:
            zone.update(rate=configured['rate'], unit=snapshot['unit'])
    return spec, snapshot


def publish_busi_uav_wms(
    *,
    run_id: int,
    platform_task_id: str,
    tif_abs: str,
    response_data: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not is_auto_publish_wms_enabled():
        return None
    from service.canonical_algorithm_client import resolve_primary_prescription_for_publish

    path = str(resolve_primary_prescription_for_publish(tif_abs, response_data) or "").strip()
    if not path or not os.path.isfile(path):
        logger.warning("[UAV-BUSI-WMS] tif missing run_id=%s path=%s", run_id, path)
        return None

    valid_extent = valid_prescription_lat_lon_bbox(path)

    try:
        pg = get_pg_db()
    except Exception as exc:
        logger.warning("[UAV-BUSI-WMS] pg unavailable: %s", exc)
        return None

    publish_id = next_snowflake_id()
    gs_publish_id = f"uav_{platform_task_id}"
    legend, legend_snapshot = _legend_for_publish(
        style_name=f"uav_rx_style_{gs_publish_id}",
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
        logger.error("[UAV-BUSI-WMS] insert_pending failed; publish aborted run_id=%s: %s", run_id, exc)
        return None

    request = WmsPublishRequest(
        publish_id=gs_publish_id,
        file_path=path,
        legend=legend,
        name_prefix=NAME_PREFIX_UAV,
        layer_title=f"UAV RX {gs_publish_id}",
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
        logger.exception("[UAV-BUSI-WMS] publish failed run_id=%s: %s", run_id, exc)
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
        logger.error("[UAV-BUSI-WMS] mark_succeeded failed; rolling back layer run_id=%s: %s", run_id, exc)
        try:
            publisher.unpublish(
                publish_id=gs_publish_id,
                name_prefix=NAME_PREFIX_UAV,
            )
        except Exception as cleanup_exc:
            logger.error("[UAV-BUSI-WMS] rollback unpublish failed run_id=%s: %s", run_id, cleanup_exc)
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
        "title": "无人机多光谱处方",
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
    if valid_extent:
        payload.update(valid_extent)
        payload['validExtentStatus'] = 'AVAILABLE'
    else:
        payload['validExtentStatus'] = 'UNAVAILABLE'
    if not payload["wmsUrl"] or not payload["wmsGetmapLayers"]:
        logger.warning("[UAV-BUSI-WMS] publish result missing wms fields run_id=%s", run_id)
        return None
    logger.info(
        "[UAV-BUSI-WMS] succeeded run_id=%s layer=%s",
        run_id,
        payload["wmsGetmapLayers"],
    )
    return payload
