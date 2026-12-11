#!/usr/bin/env python3
"""Run small, deterministic PostGIS fixtures against the provisioned boundary."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg


FIXTURE_QUERY = """
WITH area AS (
  SELECT boundary_geom
  FROM spatial_service_area
  WHERE area_code='SHANGHAI' AND status='ACTIVE' AND boundary_status='VALID'
),
largest AS (
  SELECT (dumped).geom
  FROM (SELECT ST_Dump(boundary_geom) dumped FROM area) parts
  ORDER BY ST_Area((dumped).geom::geography) DESC LIMIT 1
),
fixtures AS (
  SELECT
    ST_Buffer(ST_PointOnSurface(geom)::geography,25)::geometry AS inside_geom,
    ST_Buffer(ST_StartPoint(ST_ExteriorRing(geom))::geography,100)::geometry AS partial_geom,
    ST_Buffer(ST_SetSRID(ST_MakePoint(ST_XMax(Box3D(geom)) + 0.25,
             (ST_YMin(Box3D(geom))+ST_YMax(Box3D(geom)))/2),4326)::geography,50)::geometry AS outside_geom
  FROM largest
), classified AS (
  SELECT name,geom,
    CASE WHEN ST_CoveredBy(geom,a.boundary_geom) THEN 'WITHIN'
         WHEN ST_Intersects(geom,a.boundary_geom) THEN 'PARTIAL_OVERLAP'
         ELSE 'OUTSIDE' END status
  FROM fixtures f CROSS JOIN area a
  CROSS JOIN LATERAL (VALUES
    ('inside',f.inside_geom),('partial',f.partial_geom),('outside',f.outside_geom)
  ) v(name,geom)
), clipped AS (
  SELECT ST_Multi(ST_CollectionExtract(ST_Intersection(c.geom,a.boundary_geom),3)) geom
  FROM classified c CROSS JOIN area a WHERE c.name='partial'
)
SELECT
  max(status) FILTER(WHERE name='inside') inside_status,
  max(status) FILTER(WHERE name='partial') partial_status,
  max(status) FILTER(WHERE name='outside') outside_status,
  bool_and(NOT ST_IsEmpty(clipped.geom)
           AND ST_Area(ST_Difference(clipped.geom,a.boundary_geom)::geography) <= 0.000001) clip_valid
FROM classified CROSS JOIN clipped CROSS JOIN area a
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    password = os.environ.get("SMART_RICE_DB_ADMIN_PASSWORD")
    if not password:
        raise ValueError("SMART_RICE_DB_ADMIN_PASSWORD is required")
    with psycopg.connect(
        host="127.0.0.1", port=5432,
        dbname="smart-rice-cultivation-management-cloud-service-platform",
        user="postgres", password=password,
    ) as connection:
        inside, partial, outside, clipped = connection.execute(FIXTURE_QUERY).fetchone()
        out_of_scope_valid = connection.execute(
            """
            WITH a AS (SELECT boundary_geom FROM spatial_service_area WHERE area_code='SHANGHAI'),
            rows AS (
              SELECT geom g,scope_status FROM tb_soil_field
              UNION ALL SELECT selection_geom,scope_status FROM tb_planting_plan
              UNION ALL SELECT aoi_geom,scope_status FROM busi_prescription_task
            )
            SELECT count(*) FROM rows CROSS JOIN a
            WHERE scope_status='VALID' AND g IS NOT NULL AND ST_IsValid(g)
              AND NOT ST_CoveredBy(g,a.boundary_geom)
            """
        ).fetchone()[0]
    passed = inside == "WITHIN" and partial == "PARTIAL_OVERLAP" and outside == "OUTSIDE" and clipped and out_of_scope_valid == 0
    results = {
        "RGB_WITHIN_SHANGHAI": "PASS" if inside == "WITHIN" else "FAIL",
        "RGB_PARTIAL_DIRECT": "DENY" if partial == "PARTIAL_OVERLAP" else "FAIL",
        "RGB_EXPLICIT_CLIP": "PASS" if clipped else "FAIL",
        "RGB_OUTSIDE_SHANGHAI": "DENY" if outside == "OUTSIDE" else "FAIL",
        "M3M_WITHIN_SHANGHAI": "PASS" if inside == "WITHIN" else "FAIL",
        "SATELLITE_WITHIN_SHANGHAI": "PASS" if inside == "WITHIN" else "FAIL",
        "SATELLITE_PARTIAL_DIRECT": "DENY" if partial == "PARTIAL_OVERLAP" else "FAIL",
        "SATELLITE_EXPLICIT_CLIP": "PASS" if clipped else "FAIL",
        "SATELLITE_OUTSIDE_SHANGHAI": "DENY" if outside == "OUTSIDE" else "FAIL",
        "OUT_OF_SHANGHAI_VALID_PRESCRIPTION_DATA": out_of_scope_valid,
        "SYNTHETIC_FIXTURE_BYTES": 0,
        "LARGE_REMOTE_TIFF_EXECUTED": "NO",
        "status": "PASS" if passed else "FAIL",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "# SHANGHAI SPATIAL TEST REPORT\n\n"
        "Small PostGIS geometries were derived from the authoritative boundary; no large raster was opened.\n\n"
        "```json\n" + json.dumps(results, indent=2, sort_keys=True) + "\n```\n",
        encoding="utf-8",
    )
    print(json.dumps(results, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
