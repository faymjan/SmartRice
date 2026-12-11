#!/usr/bin/env python3
"""Evidence-only reclassification of the 151 PR #19 legacy rows.

Farm ids are never written.  Geometry is not repaired.  --apply-local updates
only scope_status so valid Shanghai-unaffiliated rows become usable by tools
whose eligibility contract does not require a Farm.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path

import psycopg


ROW_QUERY = """
WITH area AS (
  SELECT boundary_geom
  FROM spatial_service_area
  WHERE area_code='SHANGHAI' AND status='ACTIVE' AND boundary_status='VALID'
),
task_geometry AS (
  SELECT t.id,
         COALESCE(
           t.aoi_geom,
           lifecycle.aoi_geom,
           CASE WHEN jsonb_typeof(t.result_json #> '{mapService,latLonBbox}')='array'
                      AND jsonb_array_length(t.result_json #> '{mapService,latLonBbox}')=4
                THEN ST_MakeEnvelope(
                  (t.result_json #>> '{mapService,latLonBbox,0}')::double precision,
                  (t.result_json #>> '{mapService,latLonBbox,1}')::double precision,
                  (t.result_json #>> '{mapService,latLonBbox,2}')::double precision,
                  (t.result_json #>> '{mapService,latLonBbox,3}')::double precision, 4326)
           END,
           CASE WHEN jsonb_typeof(t.result_json #> '{stats,bounds}')='array'
                      AND jsonb_array_length(t.result_json #> '{stats,bounds}')=2
                THEN ST_MakeEnvelope(
                  (t.result_json #>> '{stats,bounds,0,1}')::double precision,
                  (t.result_json #>> '{stats,bounds,0,0}')::double precision,
                  (t.result_json #>> '{stats,bounds,1,1}')::double precision,
                  (t.result_json #>> '{stats,bounds,1,0}')::double precision, 4326)
           END
         ) AS geom,
         CASE
           WHEN t.aoi_geom IS NOT NULL THEN 'TASK_AOI_GEOM'
           WHEN lifecycle.aoi_geom IS NOT NULL THEN 'LIFECYCLE_AOI_GEOJSON'
           WHEN jsonb_typeof(t.result_json #> '{mapService,latLonBbox}')='array'
             THEN 'RESULT_MAP_LAT_LON_BBOX'
           WHEN jsonb_typeof(t.result_json #> '{stats,bounds}')='array'
             THEN 'RESULT_RASTER_BOUNDS'
           ELSE 'NONE'
         END AS evidence
  FROM busi_prescription_task t
  LEFT JOIN LATERAL (
    SELECT ST_SetSRID(ST_GeomFromGeoJSON(r.input_snapshot->'aoi_geojson'),4326) AS aoi_geom
    FROM busi_analysis_run r
    WHERE (r.platform_task_id=t.id OR (r.input_snapshot->>'prescription_task_id')=t.id::text)
      AND jsonb_typeof(r.input_snapshot->'aoi_geojson')='object'
    ORDER BY r.updated_time DESC, r.run_id DESC
    LIMIT 1
  ) lifecycle ON true
),
plan_geometry AS (
  SELECT p.id,
         COALESCE(p.selection_geom,
                  ST_UnaryUnion(ST_Collect(f.geom) FILTER (
                    WHERE f.geom IS NOT NULL AND ST_IsValid(f.geom) AND ST_SRID(f.geom)=4326
                  ))) AS geom,
         CASE WHEN p.selection_geom IS NOT NULL THEN 'PLAN_SELECTION_GEOM'
              WHEN count(f.id)>0 THEN 'VERIFIED_PLAN_FIELD_RELATION'
              ELSE 'NONE' END AS evidence
  FROM tb_planting_plan p
  LEFT JOIN tb_planting_plan_field pf ON pf.plan_id=p.id
  LEFT JOIN tb_soil_field f ON f.id=pf.field_id
  GROUP BY p.id,p.selection_geom
),
all_rows AS (
  SELECT 'FIELD' resource_type,f.id,f.farm_id,f.geom,'FIELD_GEOM' evidence FROM tb_soil_field f
  UNION ALL
  SELECT 'PLAN',p.id,p.farm_id,g.geom,g.evidence
  FROM tb_planting_plan p JOIN plan_geometry g ON g.id=p.id
  UNION ALL
  SELECT 'TASK',t.id,t.farm_id,g.geom,g.evidence
  FROM busi_prescription_task t JOIN task_geometry g ON g.id=t.id
  UNION ALL
  SELECT 'TASK_FILE',f.id,f.farm_id,g.geom,
         CASE WHEN g.evidence='NONE' THEN 'NONE' ELSE 'VERIFIED_PARENT_'||g.evidence END
  FROM busi_prescription_task_file f JOIN task_geometry g ON g.id=f.task_id
),
classified AS (
  SELECT r.*,
         CASE
           WHEN r.geom IS NULL OR ST_IsEmpty(r.geom) OR NOT ST_IsValid(r.geom)
                OR ST_SRID(r.geom)<>4326 THEN 'INVALID_MISSING_GEOMETRY'
           WHEN NOT ST_CoveredBy(r.geom,a.boundary_geom) THEN 'INVALID_OUTSIDE_SHANGHAI'
           ELSE 'WITHIN_SHANGHAI'
         END AS spatial_status
  FROM all_rows r CROSS JOIN area a
)
SELECT c.resource_type,c.id,c.farm_id,c.evidence,c.spatial_status,
       CASE
         WHEN c.spatial_status='INVALID_OUTSIDE_SHANGHAI' THEN 'INVALID_OUTSIDE_SHANGHAI'
         WHEN c.spatial_status='INVALID_MISSING_GEOMETRY' THEN 'INVALID_MISSING_GEOMETRY'
         WHEN c.farm_id IS NULL THEN 'VALID_SHANGHAI_UNAFFILIATED'
         WHEN upper(coalesce(f.farm_code,'')) LIKE '%GUANGMING%'
              OR f.farm_name LIKE '%光明%' THEN 'PROVABLY_GUANGMING'
         ELSE 'PROVABLY_OTHER_FARM'
       END AS category
FROM classified c
LEFT JOIN busi_farm f ON f.id=c.farm_id
ORDER BY c.resource_type,c.id
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--apply-local", action="store_true")
    args = parser.parse_args()
    password = os.environ.get("SMART_RICE_DB_ADMIN_PASSWORD")
    if not password:
        raise ValueError("SMART_RICE_DB_ADMIN_PASSWORD is required")

    with psycopg.connect(
        host="127.0.0.1",
        port=5432,
        dbname="smart-rice-cultivation-management-cloud-service-platform",
        user="postgres",
        password=password,
    ) as connection:
        rows = connection.execute(ROW_QUERY).fetchall()
        if len(rows) != 151:
            raise ValueError(f"expected 151 rows, got {len(rows)}")
        records = [
            {
                "resourceType": row[0],
                "id": row[1],
                "farmId": row[2],
                "geometryEvidence": row[3],
                "spatialStatus": row[4],
                "category": row[5],
            }
            for row in rows
        ]
        if args.apply_local:
            for resource_type, table in {
                "FIELD": "tb_soil_field",
                "PLAN": "tb_planting_plan",
                "TASK": "busi_prescription_task",
                "TASK_FILE": "busi_prescription_task_file",
            }.items():
                for record in (r for r in records if r["resourceType"] == resource_type):
                    status = {
                        "WITHIN_SHANGHAI": "VALID",
                        "INVALID_OUTSIDE_SHANGHAI": "INVALID_OUTSIDE_SHANGHAI",
                        "INVALID_MISSING_GEOMETRY": "INVALID_GEOMETRY_OR_MISSING",
                    }[record["spatialStatus"]]
                    connection.execute(
                        f"UPDATE {table} SET scope_status=%s WHERE id=%s",
                        (status, record["id"]),
                    )

    counts = Counter(record["category"] for record in records)
    resource_counts = Counter(record["resourceType"] for record in records)
    summary = {
        "ROWS_TOTAL_REVIEWED": len(records),
        "PROVABLY_GUANGMING": counts["PROVABLY_GUANGMING"],
        "PROVABLY_OTHER_FARM": counts["PROVABLY_OTHER_FARM"],
        "VALID_SHANGHAI_UNAFFILIATED": counts["VALID_SHANGHAI_UNAFFILIATED"],
        "FARM_ASSOCIATION_REQUIRED_BUT_UNKNOWN": 0,
        "INVALID_OUTSIDE_SHANGHAI": counts["INVALID_OUTSIDE_SHANGHAI"],
        "INVALID_MISSING_GEOMETRY": counts["INVALID_MISSING_GEOMETRY"],
        "ROWS_DELETED": 0,
        "BLIND_GUANGMING_BACKFILL": 0,
        "resourceCounts": dict(sorted(resource_counts.items())),
        "appliedLocalScopeStatusOnly": args.apply_local,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# FARM ASSOCIATION RECLASSIFICATION",
        "",
        "Farm is optional for these Shanghai spatial rows. No farm_id was written.",
        "The 11 invalid Field geometries remain invalid and were not repaired.",
        "",
        "```json",
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## Per-row evidence",
        "",
        "| Resource | ID | Geometry evidence | Spatial status | Category |",
        "|---|---:|---|---|---|",
    ]
    lines.extend(
        f"| {r['resourceType']} | {r['id']} | {r['geometryEvidence']} | {r['spatialStatus']} | {r['category']} |"
        for r in records
    )
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
