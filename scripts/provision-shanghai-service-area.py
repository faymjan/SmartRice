#!/usr/bin/env python3
"""Validate and locally provision TianDiTu's Shanghai administrative boundary.

The script consumes already-downloaded provider payloads.  It never accepts,
prints, stores, or transmits a TianDiTu credential.  Database writes are local
only and require both --apply-local and SMART_RICE_DB_ADMIN_PASSWORD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from pyproj import Transformer
from shapely import normalize, wkt
from shapely.geometry import Point, mapping
from shapely.ops import transform
from shapely.validation import explain_validity


PROVIDER = "国家地理信息公共服务平台（天地图）"
SERVICE = "https://api.tianditu.gov.cn/v2/administrative"
SERVICE_VERSION = "v2/administrative"
ADMIN_CODE = "156310000"
ADMIN_NAME = "上海市"
SOURCE_CRS = "EPSG:4490"
TARGET_CRS = "EPSG:4326"


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load_json(path: Path) -> tuple[bytes, dict]:
    raw = path.read_bytes()
    return raw, json.loads(raw.decode("utf-8"))


def first_district(payload: dict) -> dict:
    if payload.get("status") != 200:
        raise ValueError("provider payload status is not 200")
    districts = payload.get("data", {}).get("district") or []
    if not districts:
        raise ValueError("provider payload has no district")
    district = districts[0]
    if district.get("gb") != ADMIN_CODE or district.get("name") != ADMIN_NAME:
        raise ValueError("provider payload is not Shanghai 156310000")
    return district


def first_poi(payload: dict, expected_name: str) -> Point:
    pois = payload.get("pois") or []
    if not pois or pois[0].get("name") != expected_name:
        raise ValueError(f"official POI evidence missing for {expected_name}")
    lon, lat = (float(part) for part in pois[0]["lonlat"].split(","))
    return Point(lon, lat)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--changxing-evidence", type=Path, required=True)
    parser.add_argument("--hengsha-evidence", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--retrieved-at", help="ISO-8601 provider retrieval time")
    parser.add_argument("--apply-local", action="store_true")
    args = parser.parse_args()

    raw, payload = load_json(args.payload)
    district = first_district(payload)
    source_geometry = wkt.loads(district.get("boundary") or "")
    if source_geometry.geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError("boundary is not Polygon/MultiPolygon")
    if source_geometry.is_empty or not source_geometry.is_valid:
        raise ValueError(f"invalid provider geometry: {explain_validity(source_geometry)}")

    _, changxing_payload = load_json(args.changxing_evidence)
    _, hengsha_payload = load_json(args.hengsha_evidence)
    island_checks = {
        "CHANGXING_ISLAND": source_geometry.covers(first_poi(changxing_payload, "长兴岛")),
        "HENGSHA_ISLAND": source_geometry.covers(first_poi(hengsha_payload, "横沙岛")),
    }
    chongming = next(
        (child for child in district.get("children", []) if child.get("gb") == "156310151"),
        None,
    )
    if not chongming:
        raise ValueError("Chongming district evidence is absent")
    center = chongming.get("center") or {}
    island_checks["CHONGMING_DISTRICT_CENTER"] = source_geometry.covers(
        Point(float(center["lng"]), float(center["lat"]))
    )
    if not all(island_checks.values()):
        raise ValueError("Shanghai boundary does not cover required island evidence")

    transformer = Transformer.from_crs(4490, 4326, always_xy=True)
    target_geometry = normalize(transform(transformer.transform, source_geometry))
    if target_geometry.geom_type == "Polygon":
        from shapely.geometry import MultiPolygon

        target_geometry = MultiPolygon([target_geometry])
    geometry_hash = sha256_bytes(target_geometry.wkb)
    payload_hash = sha256_bytes(raw)
    retrieved_at = args.retrieved_at or datetime.now(timezone.utc).isoformat()
    boundary_version = int(datetime.fromisoformat(retrieved_at.replace("Z", "+00:00")).strftime("%Y%m%d%H%M%S"))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    feature = {
        "type": "Feature",
        "properties": {
            "code": "SHANGHAI",
            "name": ADMIN_NAME,
            "provider": PROVIDER,
            "service": SERVICE,
            "adminCode": ADMIN_CODE,
            "sourceOriginalCrs": SOURCE_CRS,
            "targetCrs": TARGET_CRS,
            "serviceVersion": SERVICE_VERSION,
            "retrievedAt": retrieved_at,
            "sourcePayloadSha256": payload_hash,
            "geometrySha256": geometry_hash,
        },
        "geometry": mapping(target_geometry),
    }
    geojson_path = args.output_dir / "shanghai-service-area.authoritative.geojson"
    geojson_path.write_text(
        json.dumps(feature, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )
    metadata = {
        **feature["properties"],
        "geometryType": target_geometry.geom_type,
        "geometryValid": target_geometry.is_valid,
        "componentCount": len(target_geometry.geoms),
        "coordinateCount": sum(len(ring.coords) for polygon in target_geometry.geoms for ring in [polygon.exterior, *polygon.interiors]),
        "allShanghaiDistrictCentersCovered": all(
            source_geometry.covers(Point(float(child["center"]["lng"]), float(child["center"]["lat"])))
            for child in district.get("children", [])
            if child.get("center")
        ),
        "islandEvidence": island_checks,
        "authoritativeSourceLevel": "A",
    }
    metadata_path = args.output_dir / "shanghai-service-area.source-metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    if args.apply_local:
        password = os.environ.get("SMART_RICE_DB_ADMIN_PASSWORD")
        if not password:
            raise ValueError("SMART_RICE_DB_ADMIN_PASSWORD is required for --apply-local")
        import psycopg

        with psycopg.connect(
            host="127.0.0.1",
            port=5432,
            dbname="smart-rice-cultivation-management-cloud-service-platform",
            user="postgres",
            password=password,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO spatial_service_area (
                      id, area_code, area_name, boundary_geom, crs,
                      source_provider, source_service, source_admin_code,
                      source_original_crs, source_service_version,
                      source_retrieved_at, source_payload_hash, boundary_source,
                      boundary_version, boundary_hash, boundary_status, status,
                      create_time, update_time
                    ) VALUES (
                      156310000, 'SHANGHAI', %s,
                      ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)), %s,
                      %s, %s, %s, %s, %s, %s, %s,
                      %s, %s, %s, 'VALID', 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                    ON CONFLICT (area_code) DO UPDATE SET
                      area_name=EXCLUDED.area_name,
                      boundary_geom=EXCLUDED.boundary_geom,
                      crs=EXCLUDED.crs,
                      source_provider=EXCLUDED.source_provider,
                      source_service=EXCLUDED.source_service,
                      source_admin_code=EXCLUDED.source_admin_code,
                      source_original_crs=EXCLUDED.source_original_crs,
                      source_service_version=EXCLUDED.source_service_version,
                      source_retrieved_at=EXCLUDED.source_retrieved_at,
                      source_payload_hash=EXCLUDED.source_payload_hash,
                      boundary_source=EXCLUDED.boundary_source,
                      boundary_version=EXCLUDED.boundary_version,
                      boundary_hash=EXCLUDED.boundary_hash,
                      boundary_status='VALID', status='ACTIVE', update_time=CURRENT_TIMESTAMP
                    """,
                    (
                        ADMIN_NAME,
                        json.dumps(mapping(target_geometry), separators=(",", ":")),
                        TARGET_CRS,
                        PROVIDER,
                        SERVICE,
                        ADMIN_CODE,
                        SOURCE_CRS,
                        SERVICE_VERSION,
                        retrieved_at,
                        payload_hash,
                        "LEVEL_A: national TianDiTu official administrative division service",
                        boundary_version,
                        geometry_hash,
                    ),
                )

    print(json.dumps({"status": "PASS", "metadata": str(metadata_path), "geojson": str(geojson_path), "appliedLocal": args.apply_local}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
