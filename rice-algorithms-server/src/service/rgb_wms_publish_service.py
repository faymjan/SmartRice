"""RGB GeoServer WMS 发布（主处方 + 专题/需氮/聚类多层）。"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from client.geoserver_client import GeoServerError
from common.rgb_legend import (
    build_legend_config_from_stats,
    legend_style_spec_for_layer_kind,
)
from common.snowflake_id import next_snowflake_id
from config.deps import get_pg_db
from config.geoserver_config import load_geoserver_config
from dao import rgb_analysis_run_dao, rgb_map_publish_dao, rgb_run_output_dao
from model.enums.rgb import RgbRunStatus, RgbStorageRole
from model.geoserver_params import WmsPublishRequest
from service.geoserver_publisher_service import GeoserverWmsPublisher, NAME_PREFIX_RGB

logger = logging.getLogger(__name__)

# 图层路径以 result.output_dir / 绝对路径为准（upload-temp-dir/{taskId}/output）

# 主层 GeoServer 名仍用 run_id；副层用 runId__layerKind 避免冲突
LAYER_SPECS: tuple[dict[str, Any], ...] = (
    {
        "filename": "fertilizer_rgb.tif",
        "result_keys": ("fertilizer_f_tif",),
        "storage_role": RgbStorageRole.PRESCRIPTION_MAP.code,
        "layer_kind": "prescription_map",
        "is_primary": True,
        "gs_id_mode": "run",
        "title": "处方施肥",
        "default_visible": True,
    },
    {
        "filename": "rice_n_req_rgb.tif",
        "result_keys": ("fertilizer_n_tif", "nitrogen_tif"),
        "storage_role": RgbStorageRole.NITROGEN_REQUIREMENT.code,
        "layer_kind": "nitrogen_requirement",
        "is_primary": False,
        "gs_id_mode": "suffix",
        "title": "需氮量",
        "default_visible": False,
    },
    {
        "filename": "agb_rgb.tif",
        "result_keys": (),
        "storage_role": RgbStorageRole.THEMATIC_AGB.code,
        "layer_kind": "thematic_agb",
        "is_primary": False,
        "gs_id_mode": "suffix",
        "title": "AGB 地上部生物量",
        "default_visible": False,
    },
    {
        "filename": "pnc_rgb.tif",
        "result_keys": (),
        "storage_role": RgbStorageRole.THEMATIC_PNC.code,
        "layer_kind": "thematic_pnc",
        "is_primary": False,
        "gs_id_mode": "suffix",
        "title": "PNC 植株含氮量",
        "default_visible": False,
    },
    {
        "filename": "nni_rgb.tif",
        "result_keys": (),
        "storage_role": RgbStorageRole.THEMATIC_NNI.code,
        "layer_kind": "thematic_nni",
        "is_primary": False,
        "gs_id_mode": "suffix",
        "title": "NNI 氮营养指数",
        "default_visible": False,
    },
    {
        "filename": "cluster_labels_rgb.tif",
        "result_keys": (),
        "storage_role": RgbStorageRole.THEMATIC_CLUSTER.code,
        "layer_kind": "thematic_cluster",
        "is_primary": False,
        "gs_id_mode": "suffix",
        "title": "聚类分区",
        "default_visible": False,
    },
)


def is_auto_publish_wms_enabled() -> bool:
    config = load_geoserver_config()
    return bool(config.enabled and config.auto_publish)


def attach_map_service_to_response(
    response_data: dict[str, Any],
    map_service: dict[str, Any] | None,
    *,
    map_services: list[dict[str, Any]] | None = None,
) -> None:
    services = list(map_services or [])
    if map_service and not any(
        str(s.get("layerKind") or "") == str(map_service.get("layerKind") or "prescription_map")
        for s in services
    ):
        services.insert(0, map_service)
    if not services and not map_service:
        return
    primary = map_service or next(
        (s for s in services if str(s.get("layerKind") or "") == "prescription_map"),
        services[0] if services else None,
    )
    if primary:
        response_data["map_service"] = primary
        response_data["mapService"] = primary
        if primary.get("wmsUrl"):
            response_data["wmsUrl"] = primary["wmsUrl"]
        if primary.get("wmsGetmapLayers"):
            response_data["wmsLayer"] = primary["wmsGetmapLayers"]
    if services:
        response_data["map_services"] = services
        response_data["mapServices"] = services


def row_to_rgb_map_service(row: dict[str, Any], *, title: str | None = None) -> dict[str, Any]:
    geoserver = row.get("geoserver") or {}
    if isinstance(geoserver, str):
        import json

        try:
            geoserver = json.loads(geoserver)
        except Exception:
            geoserver = {}
    legend = row.get("legend_snapshot") or geoserver.get("legend_snapshot") or {}
    if isinstance(legend, str):
        import json

        try:
            legend = json.loads(legend)
        except Exception:
            legend = {}
    lat_lon = list(geoserver.get("lat_lon_bbox") or [])
    layer_kind = str(row.get("layer_kind") or "prescription_map")
    spec_title = next(
        (str(s["title"]) for s in LAYER_SPECS if s["layer_kind"] == layer_kind),
        layer_kind,
    )
    return {
        "publishId": str(row["publish_id"]),
        "runId": str(row["run_id"]),
        "primaryOutputId": str(row["primary_output_id"]),
        "layerKind": layer_kind,
        "title": title or spec_title,
        "workspace": str(geoserver.get("workspace") or ""),
        "layerName": str(geoserver.get("layer_name") or ""),
        "wmsUrl": str(geoserver.get("wms_url") or ""),
        "wmsGetmapLayers": str(geoserver.get("wms_getmap_layers") or ""),
        "legendSnapshot": legend if isinstance(legend, dict) else {},
        "latLonBbox": lat_lon,
        "lat_lon_bbox": lat_lon,
        "isPublished": bool(row.get("is_published")),
        "defaultVisible": bool(
            next(
                (s.get("default_visible") for s in LAYER_SPECS if s["layer_kind"] == layer_kind),
                layer_kind == "prescription_map",
            )
        ),
        "otherParams": geoserver.get("other_params") or {},
    }


def _lat_lon_bbox_from_stats(stats: dict[str, Any] | None) -> list[float] | None:
    if not isinstance(stats, dict):
        return None
    bounds = stats.get("bounds")
    if not isinstance(bounds, list) or len(bounds) < 2:
        return None
    try:
        south, west = float(bounds[0][0]), float(bounds[0][1])
        north, east = float(bounds[1][0]), float(bounds[1][1])
        return [west, south, east, north]
    except Exception:
        return None


def _backfill_lat_lon_bbox(
    payload: dict[str, Any],
    *,
    result: dict[str, Any] | None = None,
    run_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    existing = payload.get("latLonBbox") or payload.get("lat_lon_bbox")
    if isinstance(existing, list) and len(existing) >= 4:
        return payload
    stats = None
    if isinstance(result, dict) and isinstance(result.get("stats"), dict):
        stats = result["stats"]
    elif isinstance(run_row, dict):
        snap = run_row.get("result_snapshot") or {}
        if isinstance(snap, dict) and isinstance(snap.get("stats"), dict):
            stats = snap["stats"]
    bbox = _lat_lon_bbox_from_stats(stats)
    if bbox:
        payload["latLonBbox"] = bbox
        payload["lat_lon_bbox"] = bbox
    return payload


def _entity_to_run_row(entity) -> dict[str, Any]:
    return {
        "run_id": entity.run_id,
        "status": entity.status,
        "task_dir": entity.task_dir,
        "result_snapshot": entity.result_snapshot or {},
        "input_snapshot": entity.input_snapshot or {},
    }


def _bounds_to_georeference(stats: dict[str, Any]) -> dict[str, Any]:
    bounds = stats.get("bounds")
    geo: dict[str, Any] = {"epsg": 4326}
    if isinstance(bounds, list) and len(bounds) >= 2:
        try:
            south, west = bounds[0][0], bounds[0][1]
            north, east = bounds[1][0], bounds[1][1]
            geo["bbox_wgs84"] = {
                "south": float(south),
                "west": float(west),
                "north": float(north),
                "east": float(east),
            }
        except Exception:
            pass
    return geo


def _resolve_tif_path(
    *,
    spec: dict[str, Any],
    result: dict[str, Any] | None,
    task_dir: str | None,
) -> str | None:
    result = result if isinstance(result, dict) else {}
    for key in spec.get("result_keys") or ():
        candidate = str(result.get(key) or "").strip()
        if candidate and os.path.isfile(candidate):
            return candidate
    filename = str(spec["filename"])
    out_dir = str(result.get("output_dir") or "").strip()
    if out_dir:
        p = Path(out_dir) / filename
        if p.is_file():
            return str(p)
    return None


def upsert_output_for_spec(
    *,
    run_id: int,
    spec: dict[str, Any],
    result: dict[str, Any] | None,
    task_dir: str | None = None,
) -> dict[str, Any] | None:
    pg = get_pg_db()
    role = str(spec["storage_role"])
    existing = rgb_run_output_dao.get_by_run_and_role(pg, run_id=run_id, storage_role=role)
    if existing:
        return existing

    abs_path = _resolve_tif_path(spec=spec, result=result, task_dir=task_dir)
    if not abs_path:
        return None

    stats: dict[str, Any] = {}
    if isinstance(result, dict) and isinstance(result.get("stats"), dict):
        stats = result["stats"]

    td = (task_dir or (result or {}).get("task_dir") or "").strip()
    rel = f"{td}/{spec['filename']}" if td else os.path.basename(abs_path)

    size_bytes = None
    try:
        size_bytes = os.path.getsize(abs_path)
    except OSError:
        pass

    output_id = next_snowflake_id()
    item = {
        "output_id": output_id,
        "storage_role": role,
        "file_path_abs": abs_path,
        "file_path_rel": rel,
        "cog_path_abs": abs_path,
        "mime_type": "image/tiff",
        "size_bytes": size_bytes,
        "is_primary": bool(spec.get("is_primary")),
        "wms_eligible": True,
        "georeference": _bounds_to_georeference(stats),
        "file_meta": {
            "source_filename": os.path.basename(abs_path),
            "layer_kind": spec["layer_kind"],
            "level_rates": stats.get("level_rates"),
            "prescription_unique_values": stats.get("prescription_unique_values"),
        },
    }
    rgb_run_output_dao.insert_one(pg, run_id=run_id, item=item)
    return rgb_run_output_dao.get_by_run_and_role(pg, run_id=run_id, storage_role=role)


def upsert_primary_prescription_output(
    *,
    run_id: int,
    result: dict[str, Any] | None,
    task_dir: str | None = None,
) -> dict[str, Any] | None:
    """兼容旧调用：登记主处方 fertilizer_rgb.tif。"""
    return upsert_output_for_spec(
        run_id=run_id,
        spec=LAYER_SPECS[0],
        result=result,
        task_dir=task_dir,
    )


def _geoserver_publish_id(run_id: int, spec: dict[str, Any]) -> str:
    if spec.get("gs_id_mode") == "run":
        return str(run_id)
    return f"{run_id}__{spec['layer_kind']}"


def _ensure_run_ready_for_publish(
    *,
    run_id_int: int,
    result: dict[str, Any] | None,
) -> tuple[Any, dict[str, Any]] | None:
    pg = get_pg_db()
    entity = rgb_analysis_run_dao.query_by_id(pg, run_id_int)
    if entity is None:
        logger.warning("[RGB WMS] run not found run_id=%s", run_id_int)
        return None

    run_row = _entity_to_run_row(entity)
    status = RgbRunStatus.from_legacy(entity.status)
    if status is RgbRunStatus.SUCCEEDED:
        return entity, run_row

    has_tif = False
    if isinstance(result, dict):
        p = str(result.get("fertilizer_f_tif") or "").strip()
        has_tif = bool(p and os.path.isfile(p))
        if not has_tif:
            out_dir = str(result.get("output_dir") or "").strip()
            if out_dir and (Path(out_dir) / "fertilizer_rgb.tif").is_file():
                has_tif = True
    if not has_tif:
        logger.warning(
            "[RGB WMS] run not succeeded run_id=%s status=%s",
            run_id_int,
            entity.status,
        )
        return None
    try:
        snap = dict(entity.result_snapshot or {})
        if isinstance(result, dict) and isinstance(result.get("stats"), dict):
            snap.setdefault("stats", result["stats"])
            legend_cfg = build_legend_config_from_stats(result["stats"])
            if legend_cfg:
                snap["legend_config"] = legend_cfg
        rgb_analysis_run_dao.update_status(
            pg,
            run_id=run_id_int,
            status=RgbRunStatus.SUCCEEDED.code,
            task_dir=entity.task_dir or (result.get("task_dir") if isinstance(result, dict) else None),
            result_snapshot=snap or None,
        )
        entity = rgb_analysis_run_dao.query_by_id(pg, run_id_int) or entity
        run_row = _entity_to_run_row(entity)
        logger.info("[RGB WMS] backfill marked succeeded run_id=%s", run_id_int)
        return entity, run_row
    except Exception as exc:
        logger.warning("[RGB WMS] backfill status update failed run_id=%s: %s", run_id_int, exc)
        return None


def _publish_one_layer(
    *,
    run_id_int: int,
    entity: Any,
    run_row: dict[str, Any],
    result: dict[str, Any] | None,
    spec: dict[str, Any],
    publisher: GeoserverWmsPublisher,
) -> dict[str, Any] | None:
    pg = get_pg_db()
    output = upsert_output_for_spec(
        run_id=run_id_int,
        spec=spec,
        result=result,
        task_dir=entity.task_dir,
    )
    if output is None:
        logger.info(
            "[RGB WMS] skip missing tif run_id=%s layer=%s file=%s",
            run_id_int,
            spec["layer_kind"],
            spec["filename"],
        )
        return None

    output_id = int(output["output_id"])
    existing = rgb_map_publish_dao.get_by_run_and_output(
        pg, run_id=run_id_int, primary_output_id=output_id
    )
    if existing and existing.get("is_published"):
        payload = row_to_rgb_map_service(existing, title=str(spec["title"]))
        return _backfill_lat_lon_bbox(payload, result=result, run_row=run_row)

    publish_id = int(existing["publish_id"]) if existing else next_snowflake_id()
    file_path = str(output.get("file_path_abs") or output.get("cog_path_abs") or "").strip()
    if not file_path or not os.path.isfile(file_path):
        logger.warning(
            "[RGB WMS] output file missing run_id=%s layer=%s path=%s",
            run_id_int,
            spec["layer_kind"],
            file_path,
        )
        return None

    gs_publish_id = _geoserver_publish_id(run_id_int, spec)
    legend = legend_style_spec_for_layer_kind(
        str(spec["layer_kind"]),
        run_row,
        publish_id=gs_publish_id,
    )
    legend_snapshot = legend.legend_snapshot()

    if existing is None:
        rgb_map_publish_dao.insert_pending(
            pg,
            publish_id=publish_id,
            run_id=run_id_int,
            primary_output_id=output_id,
            layer_kind=str(spec["layer_kind"]),
            legend_snapshot=legend_snapshot,
        )

    request = WmsPublishRequest(
        publish_id=gs_publish_id,
        file_path=file_path,
        legend=legend,
        name_prefix=NAME_PREFIX_RGB,
        layer_title=f"RGB {spec['title']} {gs_publish_id}",
    )
    try:
        logger.info(
            "[RGB WMS] publish start run_id=%s layer=%s file=%s gs_id=%s",
            run_id_int,
            spec["layer_kind"],
            file_path,
            gs_publish_id,
        )
        publish_result = publisher.publish(request)
    except GeoServerError as exc:
        state = {
            "status": "failed",
            "last_error": str(exc),
            "rest_trace": [{"detail": str(getattr(exc, "detail", "") or "")[:500]}],
        }
        rgb_map_publish_dao.mark_failed(pg, publish_id=publish_id, publish_state=state)
        logger.error(
            "[RGB WMS] geoserver publish failed run_id=%s layer=%s: %s",
            run_id_int,
            spec["layer_kind"],
            exc,
        )
        return None
    except Exception as exc:
        rgb_map_publish_dao.mark_failed(
            pg,
            publish_id=publish_id,
            publish_state={"status": "failed", "last_error": str(exc)},
        )
        logger.exception(
            "[RGB WMS] publish error run_id=%s layer=%s",
            run_id_int,
            spec["layer_kind"],
        )
        return None

    try:
        rgb_map_publish_dao.mark_succeeded(
            pg,
            publish_id=publish_id,
            geoserver=publish_result.geoserver,
            publish_state=publish_result.publish_state or {"status": "succeeded"},
            legend_snapshot=legend_snapshot,
        )
    except Exception as exc:
        logger.error(
            "[RGB WMS] authoritative ref save failed; rolling back layer run_id=%s layer=%s: %s",
            run_id_int,
            spec["layer_kind"],
            exc,
        )
        try:
            publisher.unpublish(publish_id=gs_publish_id, name_prefix=NAME_PREFIX_RGB)
        except Exception as cleanup_exc:
            logger.error("[RGB WMS] rollback unpublish failed gs_id=%s: %s", gs_publish_id, cleanup_exc)
        try:
            rgb_map_publish_dao.mark_failed(
                pg,
                publish_id=publish_id,
                publish_state={"status": "failed", "reason_code": "AUTHORITATIVE_REF_SAVE_FAILED"},
            )
        except Exception:
            pass
        return None
    row = rgb_map_publish_dao.get_by_run_and_output(
        pg, run_id=run_id_int, primary_output_id=output_id
    )
    if row is None:
        return None
    payload = row_to_rgb_map_service(row, title=str(spec["title"]))
    payload = _backfill_lat_lon_bbox(payload, result=result, run_row=run_row)
    logger.info(
        "[RGB WMS] publish succeeded run_id=%s layer=%s name=%s",
        run_id_int,
        spec["layer_kind"],
        payload.get("layerName") or payload.get("wmsGetmapLayers"),
    )
    return payload


def publish_all_run_wms(
    run_id: int | str,
    *,
    result: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """发布主处方 + 副图层；副层失败不阻断主层。返回已成功 mapService 列表。"""
    if not is_auto_publish_wms_enabled():
        logger.debug("[RGB WMS] auto publish disabled run_id=%s", run_id)
        return []

    try:
        run_id_int = int(str(run_id).strip())
    except (TypeError, ValueError):
        logger.warning("[RGB WMS] invalid run_id=%s", run_id)
        return []

    if isinstance(result, dict) and isinstance(result.get("tool_result_envelope"), dict):
        from service.canonical_algorithm_client import primary_prescription_artifact

        contracted_primary = primary_prescription_artifact(result)
        if not contracted_primary:
            logger.warning("[RGB WMS] V1 result has no valid PRIMARY_RESULT/PRESCRIPTION_GEOTIFF run_id=%s", run_id_int)
            return []
        result = dict(result)
        result["fertilizer_f_tif"] = contracted_primary

    ready = _ensure_run_ready_for_publish(run_id_int=run_id_int, result=result)
    if ready is None:
        return []
    entity, run_row = ready

    snap = dict(run_row.get("result_snapshot") or {})
    if not isinstance(snap.get("legend_config"), dict):
        stats = None
        if isinstance(result, dict) and isinstance(result.get("stats"), dict):
            stats = result["stats"]
        elif isinstance(snap.get("stats"), dict):
            stats = snap["stats"]
        if stats:
            legend_cfg = build_legend_config_from_stats(stats)
            if legend_cfg:
                snap["legend_config"] = legend_cfg
                run_row["result_snapshot"] = snap

    publisher = GeoserverWmsPublisher()
    services: list[dict[str, Any]] = []
    for spec in LAYER_SPECS:
        try:
            payload = _publish_one_layer(
                run_id_int=run_id_int,
                entity=entity,
                run_row=run_row,
                result=result,
                spec=spec,
                publisher=publisher,
            )
        except Exception as exc:
            logger.exception(
                "[RGB WMS] layer publish crashed run_id=%s layer=%s: %s",
                run_id_int,
                spec["layer_kind"],
                exc,
            )
            payload = None
        if payload:
            services.append(payload)
    return services


def publish_run_wms(run_id: int | str, *, result: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """发布全部图层；返回主处方 mapService（兼容旧调用方）。"""
    services = publish_all_run_wms(run_id, result=result)
    if not services:
        return None
    primary = next(
        (s for s in services if str(s.get("layerKind") or "") == "prescription_map"),
        services[0],
    )
    return primary


def auto_publish_run_wms_sync(
    run_id: int | str,
    *,
    result: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Worker 线程 / 成功回调用；异常吞掉返回 None。同时把 mapServices 挂到 result。"""
    try:
        services = publish_all_run_wms(run_id, result=result)
        primary = next(
            (s for s in services if str(s.get("layerKind") or "") == "prescription_map"),
            services[0] if services else None,
        )
        if isinstance(result, dict):
            attach_map_service_to_response(result, primary, map_services=services)
        return primary
    except Exception as exc:
        logger.exception("[RGB WMS] auto_publish_run_wms_sync error run_id=%s: %s", run_id, exc)
        return None


def get_map_service_for_run(run_id: int | str) -> dict[str, Any] | None:
    services = get_map_services_for_run(run_id)
    if not services:
        return None
    return next(
        (s for s in services if str(s.get("layerKind") or "") == "prescription_map"),
        services[0],
    )


def get_map_services_for_run(run_id: int | str) -> list[dict[str, Any]]:
    try:
        run_id_int = int(str(run_id).strip())
    except (TypeError, ValueError):
        return []
    pg = get_pg_db()
    rows = rgb_map_publish_dao.list_published_by_run_id(pg, run_id=run_id_int)
    entity = rgb_analysis_run_dao.query_by_id(pg, run_id_int)
    run_row = _entity_to_run_row(entity) if entity is not None else None
    out: list[dict[str, Any]] = []
    for row in rows:
        payload = row_to_rgb_map_service(row)
        payload = _backfill_lat_lon_bbox(payload, run_row=run_row)
        out.append(_refresh_legend_snapshot(payload, run_row=run_row))
    return out


def _refresh_legend_snapshot(
    payload: dict[str, Any],
    *,
    run_row: dict[str, Any] | None,
) -> dict[str, Any]:
    """用当前图例适配器重算 legendSnapshot（历史任务文案可随逻辑升级刷新）。"""
    if not run_row:
        return payload
    layer_kind = str(payload.get("layerKind") or payload.get("layer_kind") or "")
    publish_id = payload.get("publishId") or payload.get("publish_id")
    if not layer_kind or publish_id is None:
        return payload
    try:
        from common.rgb_legend import legend_style_spec_for_layer_kind

        snap = legend_style_spec_for_layer_kind(
            layer_kind, run_row, publish_id=publish_id
        ).legend_snapshot()
        if snap.get("zones"):
            payload["legendSnapshot"] = snap
            payload["legend_snapshot"] = snap
    except Exception:
        pass
    return payload


def ensure_map_service_for_progress(
    run_id: int | str | None,
    result: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """progress 查询：已有则返回；否则 best-effort 发布。"""
    if run_id is None:
        return None
    existing_list = get_map_services_for_run(run_id)
    if existing_list:
        primary = next(
            (s for s in existing_list if str(s.get("layerKind") or "") == "prescription_map"),
            existing_list[0],
        )
        if primary.get("wmsUrl"):
            if isinstance(result, dict):
                attach_map_service_to_response(result, primary, map_services=existing_list)
            return _backfill_lat_lon_bbox(primary, result=result)
    return auto_publish_run_wms_sync(run_id, result=result if isinstance(result, dict) else None)


def unpublish_all_run_wms(run_id: int | str) -> dict[str, Any]:
    """按账本批量卸载本 run 的全部 GeoServer 图层（含主层 run_id 兼容名）。"""
    try:
        run_id_int = int(str(run_id).strip())
    except (TypeError, ValueError):
        return {"ok": False, "reason": "invalid_run_id"}

    publisher = GeoserverWmsPublisher()
    traces: list[dict[str, Any]] = []
    pg = get_pg_db()
    rows = rgb_map_publish_dao.list_by_run_id(pg, run_id=run_id_int)
    seen_gs_ids: set[str] = set()

    for row in rows:
        layer_kind = str(row.get("layer_kind") or "prescription_map")
        spec = next((s for s in LAYER_SPECS if s["layer_kind"] == layer_kind), None)
        gs_id = _geoserver_publish_id(run_id_int, spec) if spec else str(run_id_int)
        if gs_id in seen_gs_ids:
            continue
        seen_gs_ids.add(gs_id)
        try:
            traces.append(publisher.unpublish(publish_id=gs_id, name_prefix=NAME_PREFIX_RGB))
        except Exception as exc:
            traces.append({"publish_id": gs_id, "error": str(exc)})

    # 兜底：旧逻辑只按 run_id 建店名
    if str(run_id_int) not in seen_gs_ids:
        try:
            traces.append(
                publisher.unpublish(publish_id=str(run_id_int), name_prefix=NAME_PREFIX_RGB)
            )
        except Exception as exc:
            traces.append({"publish_id": str(run_id_int), "error": str(exc)})

    return {"ok": True, "runId": str(run_id_int), "traces": traces}
