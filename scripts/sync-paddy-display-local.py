"""Synchronize display-only registry metadata from the formal 16-product manifest.

Loopback PostgreSQL only. Dry-run by default; preserve every other JSON field,
all source identities, raster values, WMS layers, styles and sample bindings.
"""
import argparse
import copy
import json
import os
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = 'FULL_AREA_PADDY_CONDITION_V1'


def revised_metadata(metadata, asset):
    result = copy.deepcopy(metadata)
    expected = asset['unit']
    accepted = {'m²/m²': {'m²/m²', '无量纲'}, 'kg/ha': {'kg/ha', 'kg N/ha'},
                '公斤/亩': {'公斤/亩', 'kg/亩'}, '%': {'%'}}[expected]
    if metadata.get('unit') not in accepted:
        raise ValueError(f'Conflicting source unit: {asset["year"]}/{asset["semanticKey"]}')
    result['displayLabel'] = asset['displayLabel']
    if 'indicatorLabel' in result:
        result['indicatorLabel'] = asset['displayLabel']
    result['unit'] = expected
    result['legend']['legend_title'] = asset['displayLabel']
    result['legend']['legend_unit'] = expected
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    assert '.runtime' in args.output.resolve().parts and not args.output.exists()
    args.output.mkdir(parents=True)
    assets = json.loads((ROOT/'deploy/paddy/manifest.json').read_text(encoding='utf-8'))['assets']
    assert len(assets) == 16
    records = []
    with psycopg.connect(host='127.0.0.1', port=5432,
                        dbname='smart-rice-cultivation-management-cloud-service-platform',
                        user='postgres', password=os.environ.pop('SMART_RICE_DB_ADMIN_PASSWORD')) as db:
        for asset in assets:
            rows = db.execute("SELECT id, other_params, geoserver_layer_name, style_name FROM tb_wms_service "
                              "WHERE other_params->>'contract'=%s AND (other_params->>'year')::int=%s "
                              "AND COALESCE(other_params->>'semanticKey', other_params->>'indicatorKey')=%s FOR UPDATE",
                              (CONTRACT, asset['year'], asset['semanticKey'])).fetchall()
            assert len(rows) == 1, 'Registry identity missing or duplicated'
            row_id, before, layer, style = rows[0]
            assert layer == asset['layer'] and style == asset['style']
            after = revised_metadata(before, asset)
            assert after['legend']['legend_classes'] == asset['legend']['legend_classes']
            records.append(dict(id=row_id, year=asset['year'], semanticKey=asset['semanticKey'], before=before, after=after))
        (args.output/'registry-display-plan.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
        if args.apply:
            for record in records:
                updated = db.execute('UPDATE tb_wms_service SET other_params=%s WHERE id=%s AND other_params=%s',
                                     (Jsonb(record['after']), record['id'], Jsonb(record['before'])))
                assert updated.rowcount == 1, 'Concurrent registry mutation'
            db.commit()
        else:
            db.rollback()
    print(json.dumps(dict(mode='APPLY' if args.apply else 'DRY_RUN', productCount=len(records),
                          displayMetadataGate='PASS', sourceIdentityChanged=0, rasterChanged=0)))


if __name__ == '__main__':
    main()
