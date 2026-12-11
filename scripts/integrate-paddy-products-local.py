#!/usr/bin/env python3
"""Publish the ten owner-confirmed 2025/2026 rasters into the existing LOCAL runtime.

Requires an audited 16-source CSV, local DPAPI-loaded environment credentials,
and explicit --apply. No remote endpoint or raster modification is supported.
"""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import numpy as np
import psycopg
from psycopg.types.json import Jsonb
import rasterio
import requests
from PIL import Image
from paddy_legend_contract import derive_statistics, legend_contract, sld_text

PRODUCTS = [
    (2025, 'grainProteinContent', '籽粒蛋白质含量', '%', None, '2025SH_gpc_tiff.tif', 2024, 'grain_quality'),
    (2025, 'yield', '籽粒产量', '公斤/亩', None, '2025SH_gy_tiff.tif', 2024, 'yield'),
    (2025, 'tilleringLai', '分蘖期叶面积指数', 'm²/m²', 'TILLERING', '2025SH_lai_tiff07.tif', 2024, 'jointing_lai'),
    (2025, 'tilleringLna', '分蘖期叶片氮积累量', 'kg/ha', 'TILLERING', '2025SH_lna_tiff07.tif', 2024, 'jointing_lna'),
    (2026, 'grainProteinContent', '籽粒蛋白质含量', '%', 'FILLING', '2026SH_GPC_Filling.tif', 2025, 'grainProteinContent'),
    (2026, 'yield', '籽粒产量', '公斤/亩', 'FILLING', '2026SH_Yield_Filling.tif', 2025, 'yield'),
    (2026, 'jointingLai', '拔节期叶面积指数', 'm²/m²', 'JOINTING', '2026SH_LAI_Jointing.tif', 2024, 'jointing_lai'),
    (2026, 'bootingLai', '孕穗期叶面积指数', 'm²/m²', 'BOOTING', '2026SH_LAI_Booting.tif', 2024, 'booting_lai'),
    (2026, 'jointingLna', '拔节期叶片氮积累量', 'kg/ha', 'JOINTING', '2026SH_LNA_Jointing.tif', 2024, 'jointing_lna'),
    (2026, 'bootingLna', '孕穗期叶片氮积累量', 'kg/ha', 'BOOTING', '2026SH_LNA_Booting.tif', 2024, 'booting_lna'),
]
BASE = 'http://127.0.0.1:8080/geoserver'
CONTRACT = 'FULL_AREA_PADDY_CONDITION_V1'


def image_gate(response, target, require_color=False):
    response.raise_for_status()
    assert response.headers.get('Content-Type', '').startswith('image/'), response.text[:300]
    target.write_bytes(response.content)
    pixels = np.asarray(Image.open(io.BytesIO(response.content)).convert('RGBA'))
    visible = pixels[pixels[:, :, 3] > 0]
    assert len(visible) > 0, f'Empty WMS image: {target.name}'
    colors = len(np.unique(visible[:, :3], axis=0))
    if require_color:
        assert colors >= 2, f'Insufficient raster color variation: {colors}'
    return {'nonemptyPixels': len(visible), 'colors': colors, 'http': response.status_code}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-audit', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with args.source_audit.open(encoding='utf-8-sig', newline='') as f:
        audit = list(csv.DictReader(f))
    assert len(audit) == 16
    session = requests.Session()
    session.auth = ('admin', os.environ.pop('GEOSERVER_LOCAL_PASSWORD'))
    session.get(BASE + '/rest/about/version.json', timeout=20).raise_for_status()
    session.get(BASE + '/wms', params={'service': 'WMS', 'request': 'GetCapabilities'}, timeout=30).raise_for_status()
    results = []
    for index, (year, key, label, unit, stage, filename, ref_year, ref_key) in enumerate(PRODUCTS):
        matches = [row for row in audit if int(row['YEAR']) == year and Path(row['SOURCE_PATH']).name == filename]
        assert len(matches) == 1, filename
        source = Path(matches[0]['SOURCE_PATH'])
        assert source.is_file() and source.stat().st_size == int(matches[0]['SIZE_BYTES'])
        with source.open('rb') as f:
            checksum = hashlib.file_digest(f, 'sha256').hexdigest()
        assert checksum == matches[0]['SHA256'].lower(), f'Source changed: {filename}'
        with rasterio.open(source) as raster:
            assert raster.crs.to_epsg() == 4326 and raster.count == 1
            bbox = ','.join(f'{v:.9f}' for v in raster.bounds)
            nodata = raster.nodata
        name = f'paddy_{year}_{key}'
        thresholds, statistics = derive_statistics(source)
        statistics['sourceSha256'] = checksum
        legend = legend_contract(year, key, label, thresholds, statistics)
        sld = sld_text(name, legend)
        (args.output / f'{name}.sld').write_text(sld, encoding='utf-8')
        metadata = dict(contract=CONTRACT, year=year, semanticKey=key, displayLabel=label,
            unit=unit, growthStage=stage, status='ACTIVE_VERIFIED', source='学校权威遥感专题 GeoTIFF',
            sourceProvenance=f'OWNER_SUPPLIED_{year}_SHANGHAI_RASTER', productOriginType='OWNER_SUPPLIED_AUTHORITATIVE_RASTER',
            crs='EPSG:4326', bbox=bbox, checksumSha256=checksum, sourceRaster=str(source),
            generationMethod='AUTHORITATIVE_SOURCE_PRODUCT_METHOD_NOT_EMBEDDED', sourceDescription=filename,
            intendedArea='上海市稻作区', styleReferenceYear=ref_year, styleReferenceProduct=ref_key,
            styleStatistics=statistics, legend=legend)
        result = {'year': year, 'semanticKey': key, 'layer': name, 'metadata': metadata, 'paletteMatch': True, 'legendLayoutMatch': True}
        if args.apply:
            style_url = f'{BASE}/rest/workspaces/paddy_condition/styles/{name}.sld'
            existing = session.get(style_url, timeout=20)
            if existing.status_code == 404:
                response = session.post(f'{BASE}/rest/workspaces/paddy_condition/styles', params={'name': name},
                    data=sld.encode(), headers={'Content-Type': 'application/vnd.ogc.sld+xml'}, timeout=30)
            else:
                existing.raise_for_status()
                response = session.put(style_url, data=sld.encode(), headers={'Content-Type': 'application/vnd.ogc.sld+xml'}, timeout=30)
            response.raise_for_status()
            store_url = f'{BASE}/rest/workspaces/paddy_condition/coveragestores/{name}'
            response = session.get(store_url + '.json', timeout=20)
            if response.status_code == 404:
                response = session.post(f'{BASE}/rest/workspaces/paddy_condition/coveragestores',
                    json={'coverageStore': {'name': name, 'type': 'GeoTIFF', 'enabled': True,
                          'workspace': {'name': 'paddy_condition'}, 'url': 'file:/' + source.as_posix()}}, timeout=60)
                if response.status_code >= 400:
                    raise RuntimeError(f'GeoServer external raster publish: HTTP {response.status_code}: {response.text[:800]}')
            else:
                response.raise_for_status()
                assert source.name in requests.utils.unquote(response.json()['coverageStore']['url'])
            coverage = session.get(store_url + f'/coverages/{name}.json', timeout=30)
            if coverage.status_code == 404:
                response = session.post(store_url + '/coverages', json={'coverage': {'name': name,
                    'nativeName': source.stem, 'title': label, 'srs': 'EPSG:4326', 'enabled': True}}, timeout=120)
                if response.status_code >= 400:
                    raise RuntimeError(f'GeoServer coverage publish: HTTP {response.status_code}: {response.text[:800]}')
            else:
                coverage.raise_for_status()
            session.put(f'{BASE}/rest/layers/paddy_condition:{name}',
                data=f'<layer><defaultStyle><name>{name}</name><workspace>paddy_condition</workspace></defaultStyle></layer>'.encode(),
                headers={'Content-Type': 'application/xml'}, timeout=30).raise_for_status()
            wms = {'service': 'WMS', 'version': '1.1.1', 'layers': f'paddy_condition:{name}', 'styles': name,
                   'format': 'image/png', 'transparent': 'true', 'srs': 'EPSG:4326', 'bbox': bbox, 'width': 768, 'height': 768, 'request': 'GetMap'}
            result['map'] = image_gate(session.get(BASE+'/wms', params=wms, timeout=120), args.output/f'{name}-map.png', True)
            result['legend'] = image_gate(session.get(BASE+'/wms', params={'service': 'WMS', 'request': 'GetLegendGraphic',
                'version': '1.0.0', 'layer': f'paddy_condition:{name}', 'style': name, 'format': 'image/png'}, timeout=60), args.output/f'{name}-legend.png')
            # Register only after both real map and legend images have passed.
            with psycopg.connect(host='127.0.0.1', port=5432, dbname='smart-rice-cultivation-management-cloud-service-platform',
                user='postgres', password=os.environ['SMART_RICE_DB_ADMIN_PASSWORD']) as db:
                existing_rows = db.execute("SELECT id FROM tb_wms_service WHERE other_params->>'contract'=%s AND (other_params->>'year')::int=%s AND COALESCE(other_params->>'semanticKey',other_params->>'indicatorKey')=%s", (CONTRACT,year,key)).fetchall()
                assert len(existing_rows) <= 1
                if existing_rows:
                    db.execute("UPDATE tb_wms_service SET name=%s, style_name=%s, geoserver_layer_name=%s,other_params=%s,scope_status='VALID',status=1,update_time=now() WHERE id=%s",
                               (label,name,name,Jsonb(metadata),existing_rows[0][0]))
                else:
                    row_id = 2101190000000000000 + year * 100 + index
                    db.execute("""INSERT INTO tb_wms_service(id,node_type,name,style_name,geoserver_workspace,geoserver_layer_name,
                        geoserver_wms_url,other_params,status,sort,scope_status,create_by,update_by,remark)
                        VALUES(%s,2,%s,%s,'paddy_condition',%s,%s,%s,1,%s,'VALID','local-paddy-integration','local-paddy-integration','Owner-confirmed Shanghai raster')""",
                        (row_id,label,name,name,BASE+'/paddy_condition/wms',Jsonb(metadata),(index+1)*10))
        results.append(result)
        (args.output/'product-integration.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'{year}/{key}: {"ACTIVE_VERIFIED" if args.apply else "PREVIEW"}', flush=True)


if __name__ == '__main__':
    main()
