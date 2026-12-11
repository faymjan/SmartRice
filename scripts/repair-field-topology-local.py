#!/usr/bin/env python3
"""Audit all local business field geometries and repair only safe self-intersections.

Original EWKB is backed up before --apply; nonpolygon, missing, wrong-SRID,
out-of-service-area, and large area-change candidates fail closed.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import psycopg
import redis
from psycopg.rows import dict_row

QUERY = """SELECT f.id,f.name,f.scope_status,ST_IsValidReason(f.geom) reason,
  encode(ST_AsEWKB(f.geom),'hex') original_ewkb,
  ST_IsValid(f.geom) valid,ST_IsEmpty(f.geom) empty,ST_SRID(f.geom) srid,
  GeometryType(f.geom) geometry_type,ST_Area(f.geom) original_area,
  ST_IsValid(r.fixed) fixed_valid, ST_IsEmpty(r.fixed) fixed_empty,
  ST_Area(r.fixed) fixed_area, ST_CoveredBy(r.fixed,a.boundary_geom) in_service_area,
  ST_AsGeoJSON(ST_PointOnSurface(r.fixed)) point,ST_AsGeoJSON(ST_Envelope(r.fixed)) bbox
  FROM tb_soil_field f CROSS JOIN spatial_service_area a
  CROSS JOIN LATERAL (SELECT CASE WHEN f.geom IS NOT NULL AND ST_SRID(f.geom)=4326
    AND GeometryType(f.geom) IN ('POLYGON','MULTIPOLYGON')
    THEN ST_Multi(ST_CollectionExtract(ST_MakeValid(f.geom),3)) END fixed) r
  WHERE NOT f.test_only AND a.area_code='SHANGHAI' ORDER BY f.id"""


def category(row):
    if row['original_ewkb'] is None: return 'A_NULL_GEOMETRY'
    if row['empty']: return 'B_EMPTY_GEOMETRY'
    if row['srid'] != 4326: return 'D_WRONG_SRID'
    if row['geometry_type'] not in ('POLYGON','MULTIPOLYGON'): return 'G_GEOMETRY_TYPE_UNSUPPORTED'
    if not row['valid']: return 'C_INVALID_GEOMETRY'
    if not row['in_service_area']: return 'F_OUT_OF_SERVICE_AREA'
    if row['scope_status'] != 'VALID': return 'H_API_SERIALIZATION_OR_FILTER_BUG'
    return 'VALID'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(host='127.0.0.1',port=5432,dbname='smart-rice-cultivation-management-cloud-service-platform',
        user='postgres',password=os.environ.pop('SMART_RICE_DB_ADMIN_PASSWORD'),row_factory=dict_row) as db:
        before = db.execute(QUERY).fetchall()
        candidates = [r for r in before if category(r)=='C_INVALID_GEOMETRY']
        for row in candidates:
            assert row['reason'].startswith('Self-intersection')
            assert row['fixed_valid'] and not row['fixed_empty'] and row['in_service_area']
            assert row['original_area'] > 0 and abs(row['fixed_area']/row['original_area']-1) < .001
        backup = args.output/'field-original-ewkb.json'
        if args.apply and candidates:
            # Exclusive creation prevents overwriting the recovery evidence on reruns.
            with backup.open('x',encoding='utf-8') as f:
                json.dump(candidates,f,ensure_ascii=False,indent=2)
            for row in candidates:
                result = db.execute("""UPDATE tb_soil_field SET
                    geom=ST_Multi(ST_CollectionExtract(ST_MakeValid(geom),3)),scope_status='VALID',update_time=now()
                    WHERE id=%s AND encode(ST_AsEWKB(geom),'hex')=%s AND NOT test_only RETURNING id""",
                    (row['id'],row['original_ewkb'])).fetchone()
                assert result is not None, 'Concurrent geometry change; rolling back'
        after = db.execute(QUERY).fetchall()
        after_by_id = {r['id']:r for r in after}
        audit = []
        for row in before:
            post = after_by_id[row['id']]
            audit.append(dict(FIELD_ID=row['id'],FIELD_NAME=row['name'],CURRENT_GEOMETRY_STATUS=category(row),
                ROOT_CAUSE=row['reason'] if category(row)!='VALID' else 'NONE',
                AUTHORITATIVE_RECOVERY_SOURCE='Existing tb_soil_field.geom EWKB',
                FIX_ACTION='ST_MakeValid + polygon extraction + scope revalidation' if row in candidates and args.apply else 'NONE',
                POST_FIX_LOCATABLE=category(post)=='VALID',POST_FIX_VISIBLE='BROWSER_PENDING',POST_FIX_CLICKABLE='BROWSER_PENDING',
                POINT=post['point'],BBOX=post['bbox']))
        with (args.output/'field-spatial-audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(audit[0]));writer.writeheader();writer.writerows(audit)
        valid=sum(category(r)=='VALID' for r in after)
        summary=dict(BUSINESS_FIELD_TOTAL=len(after),FIELD_LOCATABLE_COUNT=valid,
            FORMERLY_BROKEN_FIELD_FIXED_COUNT=len(candidates) if args.apply else 0,
            UNRESOLVED_FIELD_IDS=[r['id'] for r in after if category(r)!='VALID'])
        (args.output/'field-spatial-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    if args.apply:
        invalidated = 0
        for database in (11, 12):
            cache = redis.Redis(host='127.0.0.1', port=6379, db=database, socket_timeout=5)
            keys = list(cache.scan_iter(match='screen:field-list::*'))
            if keys:
                invalidated += cache.delete(*keys)
        summary['INVALIDATED_LOCAL_MAP_CACHE_KEYS'] = invalidated
    print(json.dumps(summary))


if __name__=='__main__': main()
