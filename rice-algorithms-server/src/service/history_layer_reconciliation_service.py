"""LOCAL_ONLY reconciliation for Smart Rice history and GeoServer layers.

Dry-run is read-only. Apply changes only lifecycle metadata and republishes an
existing local prescription GeoTIFF; it never deletes history or scientific
results and never reads RemoteTIFF.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse
import xml.etree.ElementTree as ET

import requests

from config.deps import PgDBConfig, get_pg_db
from config.geoserver_config import load_geoserver_config
from dao import busi_map_publish_dao


TASKS_SQL = """
SELECT t.id, t.task_name, t.status, t.algorithm_mode, t.algorithm_run_id,
       t.artifact_manifest, t.result_summary, t.result_json,
       r.status, r.task_dir, r.result_snapshot, r.outputs_index
FROM public.busi_prescription_task t
LEFT JOIN public.busi_analysis_run r ON r.run_id = t.algorithm_run_id
WHERE t.algorithm_mode IN ('satellite', 'rgb', 'uav_multispectral')
ORDER BY t.create_time, t.id
"""

UPDATE_MANIFEST_SQL = """
UPDATE public.busi_prescription_task
SET artifact_manifest = %s::jsonb, update_time = NOW()
WHERE id = %s AND artifact_manifest IS DISTINCT FROM %s::jsonb
"""

STATES = {
    "PUBLISH_PENDING",
    "PUBLISHED",
    "PUBLISH_FAILED",
    "LAYER_MISSING",
    "SOURCE_MISSING",
}

_CAPABILITY_BBOX: dict[str, list[str]] | None = None


def _json(value: Any, default: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if value in (None, ""):
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _loopback(url: str) -> bool:
    try:
        return (urlparse(url).hostname or "").lower() in {"127.0.0.1", "localhost", "::1"}
    except Exception:
        return False


def assert_local_only() -> None:
    gs = load_geoserver_config()
    if not _loopback(gs.base_url):
        raise RuntimeError("LOCAL_ONLY_REQUIRED: GeoServer is not loopback")
    backend = os.getenv("SMART_RICE_BACKEND_URL", "http://127.0.0.1:12653")
    if not _loopback(backend):
        raise RuntimeError("LOCAL_ONLY_REQUIRED: backend is not loopback")
    db_host = os.getenv("RICE_ALGORITHMS_DB_HOST", "127.0.0.1").strip().lower()
    if db_host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("LOCAL_ONLY_REQUIRED: database is not loopback")


def validate_admin_token(token: str) -> dict[str, Any]:
    """Let Spring/Sa-Token be the final authority for apply."""
    assert_local_only()
    value = str(token or "").strip()
    if not value:
        raise PermissionError("ADMIN_TOKEN_REQUIRED")
    base = os.getenv("SMART_RICE_BACKEND_URL", "http://127.0.0.1:12653").rstrip("/")
    response = requests.get(
        f"{base}/sys-user/page",
        params={"pageNum": 1, "pageSize": 1},
        headers={"Authorization": f"Bearer {value}", "satoken": value},
        timeout=15,
    )
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code != 200 or body.get("code") != 200:
        raise PermissionError(
            f"ADMIN_ONLY_DENIED: http={response.status_code} code={body.get('code')}"
        )
    return {"http": response.status_code, "business_code": body.get("code")}


def _task(row: Any) -> dict[str, Any]:
    return {
        "task_id": int(row[0]),
        "task_name": str(row[1] or ""),
        "task_status": str(row[2] or ""),
        "algorithm_mode": str(row[3] or ""),
        "run_id": int(row[4]) if row[4] is not None else None,
        "artifact_manifest": _json(row[5], {}),
        "result_summary": _json(row[6], {}),
        "result_json": _json(row[7], {}),
        "run_status": str(row[8] or ""),
        "task_dir": str(row[9] or ""),
        "result_snapshot": _json(row[10], {}),
        "outputs_index": _json(row[11], []),
    }


def _map_rows(pg: PgDBConfig, run_id: int | None) -> list[dict[str, Any]]:
    if run_id is None:
        return []
    rows = busi_map_publish_dao.list_by_run_id(pg, int(run_id))
    result: list[dict[str, Any]] = []
    for raw in rows:
        if isinstance(raw, dict):
            item = dict(raw)
        else:
            columns = (
                "publish_id", "run_id", "layer_kind", "output_role",
                "geoserver", "publish_state", "legend_snapshot",
                "is_published", "created_time", "updated_time",
            )
            item = {name: raw[index] for index, name in enumerate(columns) if index < len(raw)}
        for key in ("geoserver", "publish_state", "legend_snapshot"):
            item[key] = _json(item.get(key), {})
        result.append(item)
    return result


def _manifest_services(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    raw = manifest.get("mapServices") or manifest.get("map_services") or []
    if isinstance(raw, list):
        return [dict(x) for x in raw if isinstance(x, dict)]
    one = manifest.get("mapService") or manifest.get("map_service")
    return [dict(one)] if isinstance(one, dict) else []


def _row_service(row: dict[str, Any]) -> dict[str, Any]:
    gs = row.get("geoserver") or {}
    kind = str(row.get("layer_kind") or "prescription_map")
    layer = str(gs.get("wms_getmap_layers") or gs.get("layer_name") or "")
    return {
        "publishId": str(row.get("publish_id") or ""),
        "runId": str(row.get("run_id") or ""),
        "layerKind": kind,
        "title": {
            "prescription_map": "处方施肥",
            "nitrogen_requirement": "需氮量",
            "thematic_agb": "AGB 地上部生物量",
            "thematic_pnc": "PNC 植株含氮量",
            "thematic_nni": "NNI 氮营养指数",
            "thematic_cluster": "聚类分区",
        }.get(kind, kind),
        "workspace": str(gs.get("workspace") or "rice_algorithm_server"),
        "layerName": str(gs.get("layer_name") or layer.split(":")[-1]),
        "wmsUrl": str(gs.get("wms_url") or ""),
        "wmsGetmapLayers": layer,
        "legendSnapshot": row.get("legend_snapshot") or {},
        "latLonBbox": list(gs.get("lat_lon_bbox") or []),
        "isPublished": bool(row.get("is_published")),
        "defaultVisible": kind == "prescription_map",
        "otherParams": gs.get("other_params") or {},
    }


def _layer_name(service: dict[str, Any]) -> str:
    value = str(
        service.get("wmsGetmapLayers")
        or service.get("wms_getmap_layers")
        or service.get("layerName")
        or service.get("layer_name")
        or ""
    ).strip()
    return value.split(":", 1)[-1] if value else ""


def _layer_available(service: dict[str, Any]) -> bool:
    layer = _layer_name(service)
    if not layer:
        return False
    cfg = load_geoserver_config()
    qualified = f"{cfg.workspace}:{layer}"
    url = f"{cfg.rest_base}/layers/{quote(qualified, safe='')}.json"
    try:
        response = requests.get(url, auth=(cfg.user, cfg.password), timeout=cfg.timeout_sec)
        if response.status_code != 200:
            return False
        global _CAPABILITY_BBOX
        if _CAPABILITY_BBOX is None:
            capabilities = requests.get(
                cfg.wms_base_url,
                params={"service": "WMS", "version": "1.1.1", "request": "GetCapabilities"},
                timeout=cfg.timeout_sec,
            )
            capabilities.raise_for_status()
            root = ET.fromstring(capabilities.content)
            _CAPABILITY_BBOX = {}
            for node in root.iter():
                if node.tag.split("}")[-1] != "Layer":
                    continue
                name_node = next((c for c in node if c.tag.split("}")[-1] == "Name"), None)
                bbox_node = next((c for c in node if c.tag.split("}")[-1] == "LatLonBoundingBox"), None)
                if name_node is None or bbox_node is None or not (name_node.text or "").strip():
                    continue
                _CAPABILITY_BBOX[(name_node.text or "").strip().split(":")[-1]] = [
                    bbox_node.attrib[k] for k in ("minx", "miny", "maxx", "maxy")
                ]
        bbox = (_CAPABILITY_BBOX or {}).get(layer)
        if not bbox:
            return False
        response = requests.get(
            cfg.wms_base_url,
            params={
                "service": "WMS", "version": "1.1.1", "request": "GetMap",
                "layers": qualified, "styles": "", "bbox": ",".join(map(str, bbox[:4])),
                "width": 32, "height": 32, "srs": "EPSG:4326",
                "format": "image/png", "transparent": "true",
            },
            timeout=cfg.timeout_sec,
        )
        return response.status_code == 200 and response.headers.get("content-type", "").lower().startswith("image/")
    except requests.RequestException:
        return False


def _safe_local_tifs(task: dict[str, Any]) -> list[str]:
    candidates: list[str] = []
    for item in task.get("outputs_index") or []:
        if not isinstance(item, dict):
            continue
        for key in ("file_path_abs", "cog_path_abs", "path_abs"):
            if item.get(key):
                candidates.append(str(item[key]))
        rel = str(item.get("path_rel") or item.get("file_path_rel") or "").strip()
        if rel and task.get("task_dir"):
            candidates.extend([str(Path(task["task_dir"]) / rel), str(Path(task["task_dir"]) / "output" / rel)])
    task_dir = str(task.get("task_dir") or "").strip()
    if task_dir:
        for name in ("fertilizer_rgb.tif", "prescription.tif", "fertilizer.tif"):
            candidates.extend([str(Path(task_dir) / name), str(Path(task_dir) / "output" / name)])
        output = Path(task_dir) / "output"
        if output.is_dir():
            candidates.extend(str(p) for p in output.glob("*.tif"))
    found: list[str] = []
    for raw in candidates:
        try:
            path = Path(raw).resolve()
            if "remotetiff" in str(path).lower():
                continue
            if path.is_file() and path.suffix.lower() in {".tif", ".tiff"}:
                text = str(path)
                if text not in found:
                    found.append(text)
        except OSError:
            continue
    return found


def _primary_tif(task: dict[str, Any], tifs: list[str]) -> str | None:
    preferred = "fertilizer_rgb.tif"
    for path in tifs:
        if Path(path).name.lower() == preferred:
            return path
    return tifs[0] if tifs else None


def build_plan(pg: PgDBConfig | None = None) -> dict[str, Any]:
    assert_local_only()
    db = pg or get_pg_db()
    rows = [_task(row) for row in (db.query(TASKS_SQL) or [])]
    items: list[dict[str, Any]] = []
    for task in rows:
        map_rows = _map_rows(db, task["run_id"])
        services = [_row_service(row) for row in map_rows]
        if not services:
            services = _manifest_services(task["artifact_manifest"])
        checks = [{"layer": _layer_name(s), "available": _layer_available(s)} for s in services]
        tifs = _safe_local_tifs(task)
        if not services:
            classification = "DB_LAYER_REF_MISSING"
        elif checks and all(x["available"] for x in checks):
            classification = "HEALTHY"
        elif tifs:
            classification = "STALE_LAYER_REF_REPUBLISHABLE"
        else:
            classification = "STALE_LAYER_REF_SOURCE_MISSING"
        items.append({
            "task_id": str(task["task_id"]),
            "task_name": task["task_name"],
            "algorithm_key": task["algorithm_mode"],
            "task_status": task["task_status"],
            "run_id": str(task["run_id"]) if task["run_id"] is not None else None,
            "classification": classification,
            "layers": checks,
            "source_artifacts": tifs,
            "planned_action": {
                "HEALTHY": "SYNC_PUBLISHED_METADATA",
                "STALE_LAYER_REF_REPUBLISHABLE": "REPUBLISH_LOCAL_ARTIFACT",
                "STALE_LAYER_REF_SOURCE_MISSING": "MARK_SOURCE_MISSING",
                "DB_LAYER_REF_MISSING": "MARK_PUBLISH_FAILED_OR_NOT_APPLICABLE",
            }[classification],
            "_task": task,
            "_map_rows": map_rows,
        })
    return {
        "mode": "dry-run",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "local_only": True,
        "items": items,
    }


def _public_plan(plan: dict[str, Any]) -> dict[str, Any]:
    clean = dict(plan)
    clean["items"] = [
        {k: v for k, v in item.items() if not k.startswith("_")}
        for item in plan["items"]
    ]
    counts: dict[str, int] = {}
    for item in clean["items"]:
        key = item["classification"]
        counts[key] = counts.get(key, 0) + 1
    clean["counts"] = counts
    return clean


def _save_manifest(pg: PgDBConfig, task_id: int, manifest: dict[str, Any]) -> int:
    payload = json.dumps(manifest, ensure_ascii=False)
    return int(pg.execute(UPDATE_MANIFEST_SQL, (payload, task_id, payload)) or 0)


def _lifecycle_manifest(
    manifest: dict[str, Any], *, state: str, available: bool, republishable: bool,
    reason: str | None, old_refs: list[str], services: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if state not in STATES:
        raise ValueError(f"invalid lifecycle state: {state}")
    out = dict(manifest)
    if available and services:
        out["mapServices"] = services
        out["mapService"] = next((s for s in services if s.get("layerKind") == "prescription_map"), services[0])
        out["wmsUrl"] = out["mapService"].get("wmsUrl")
    elif not available:
        for key in ("mapServices", "map_services", "mapService", "map_service", "wmsUrl", "wmsLayer"):
            out.pop(key, None)
    previous = out.get("mapLifecycle") if isinstance(out.get("mapLifecycle"), dict) else {}
    reconciled_at = datetime.now(timezone.utc).isoformat()
    if (
        previous.get("state") == state
        and bool(previous.get("layerAvailable")) == available
        and bool(previous.get("republishable")) == republishable
        and previous.get("reasonCode") == reason
        and list(previous.get("oldLayerRefs") or []) == old_refs
    ):
        reconciled_at = str(previous.get("reconciledAt") or reconciled_at)
    lifecycle = {
        "state": state,
        "layerAvailable": available,
        "republishable": republishable,
        "reasonCode": reason,
        "oldLayerRefs": old_refs,
        "reconciledAt": reconciled_at,
    }
    for key in ("newLayerRefs", "sourceArtifact"):
        if previous.get(key) is not None:
            lifecycle[key] = previous[key]
    out["mapLifecycle"] = lifecycle
    return out


def _republish(task: dict[str, Any], source: str) -> list[dict[str, Any]]:
    global _CAPABILITY_BBOX
    run_id = int(task["run_id"])
    mode = task["algorithm_mode"]
    result = dict(task.get("result_snapshot") or {})
    result.setdefault("output_dir", str(Path(source).parent))
    if mode == "rgb":
        from service.rgb_wms_publish_service import publish_all_run_wms

        services = publish_all_run_wms(run_id, result=result)
        _CAPABILITY_BBOX = None
        return services
    if mode == "uav_multispectral":
        from service.uav_busi_wms_service import publish_busi_uav_wms

        one = publish_busi_uav_wms(
            run_id=run_id,
            platform_task_id=str(task["task_id"]),
            tif_abs=source,
            response_data=result,
        )
        _CAPABILITY_BBOX = None
        return [one] if one else []
    if mode == "satellite":
        from service.satellite_busi_wms_service import publish_busi_satellite_wms

        one = publish_busi_satellite_wms(run_id=run_id, tif_abs=source, response_data=result)
        _CAPABILITY_BBOX = None
        return [one] if one else []
    return []


def apply_plan(*, admin_token: str, pg: PgDBConfig | None = None) -> dict[str, Any]:
    auth = validate_admin_token(admin_token)
    db = pg or get_pg_db()
    plan = build_plan(db)
    results: list[dict[str, Any]] = []
    for item in plan["items"]:
        task = item["_task"]
        rows = item["_map_rows"]
        old_refs = sorted({_layer_name(_row_service(row)) for row in rows if _layer_name(_row_service(row))})
        classification = item["classification"]
        changed = 0
        republished = False
        if classification == "STALE_LAYER_REF_REPUBLISHABLE":
            lineage = {
                "status": "layer_missing",
                "reason_code": "LAYER_NOT_IN_LOCAL_GEOSERVER",
                "reconciliation": {"old_layer_refs": old_refs},
            }
            for row in rows:
                busi_map_publish_dao.mark_lifecycle(
                    db, int(row["publish_id"]), publish_state=lineage, is_published=False
                )
            services = _republish(task, _primary_tif(task, item["source_artifacts"]) or "")
            services = [s for s in services if isinstance(s, dict) and _layer_available(s)]
            if not services:
                manifest = _lifecycle_manifest(
                    task["artifact_manifest"], state="PUBLISH_FAILED", available=False,
                    republishable=True, reason="REPUBLISH_FAILED", old_refs=old_refs,
                )
            else:
                manifest = _lifecycle_manifest(
                    task["artifact_manifest"], state="PUBLISHED", available=True,
                    republishable=True, reason=None, old_refs=old_refs, services=services,
                )
                manifest["mapLifecycle"]["newLayerRefs"] = sorted({_layer_name(s) for s in services})
                manifest["mapLifecycle"]["sourceArtifact"] = _primary_tif(task, item["source_artifacts"])
                republished = True
            changed += _save_manifest(db, task["task_id"], manifest)
        elif classification == "STALE_LAYER_REF_SOURCE_MISSING":
            for row in rows:
                busi_map_publish_dao.mark_lifecycle(
                    db,
                    int(row["publish_id"]),
                    publish_state={
                        "status": "source_missing",
                        "reason_code": "LOCAL_SOURCE_ARTIFACT_MISSING",
                        "reconciliation": {"old_layer_refs": old_refs},
                    },
                    is_published=False,
                )
            manifest = _lifecycle_manifest(
                task["artifact_manifest"], state="SOURCE_MISSING", available=False,
                republishable=False, reason="LOCAL_SOURCE_ARTIFACT_MISSING", old_refs=old_refs,
            )
            changed += _save_manifest(db, task["task_id"], manifest)
        elif classification == "DB_LAYER_REF_MISSING":
            state = "PUBLISH_FAILED" if task["task_status"] == "failed" else "LAYER_MISSING"
            manifest = _lifecycle_manifest(
                task["artifact_manifest"], state=state, available=False,
                republishable=False, reason="NO_LAYER_REFERENCE", old_refs=[],
            )
            changed += _save_manifest(db, task["task_id"], manifest)
        else:
            services = [_row_service(row) for row in rows if bool(row.get("is_published"))]
            services = [s for s in services if _layer_available(s)]
            manifest = _lifecycle_manifest(
                task["artifact_manifest"], state="PUBLISHED", available=True,
                republishable=bool(item["source_artifacts"]), reason=None,
                old_refs=old_refs, services=services,
            )
            changed += _save_manifest(db, task["task_id"], manifest)
        results.append({
            "task_id": item["task_id"], "classification": classification,
            "republished": republished, "db_rows_changed": changed,
        })
    return {
        "mode": "apply",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "local_only": True,
        "admin_gate": auth,
        "results": results,
        "republished_history_rows": sum(bool(x["republished"]) for x in results),
        "republish_failures": sum(
            x["classification"] == "STALE_LAYER_REF_REPUBLISHABLE" and not x["republished"]
            for x in results
        ),
    }


def reconcile(*, apply: bool = False, admin_token: str = "", pg: PgDBConfig | None = None) -> dict[str, Any]:
    if apply:
        return apply_plan(admin_token=admin_token, pg=pg)
    return _public_plan(build_plan(pg))
