"""Apply audited legend assets only to the existing loopback GeoServer/registry.

Back up all 16 styles and rows before mutation; roll back styles on any failed
gate. PostgreSQL changes commit together only after all real WMS checks pass.
Never changes layers, coverage stores, geometry, raster bytes or production.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path

import numpy as np
import psycopg
from psycopg.types.json import Jsonb
import rasterio
from rasterio.windows import Window, bounds
import requests
from PIL import Image

BASE = 'http://127.0.0.1:8080/geoserver'
ROOT = Path(__file__).resolve().parents[1]
CONTRACT = 'FULL_AREA_PADDY_CONDITION_V1'


def png(response, target):
    response.raise_for_status()
    assert response.headers.get('Content-Type', '').startswith('image/png'), 'Non-PNG WMS response'
    array = np.asarray(Image.open(io.BytesIO(response.content)).convert('RGBA'))
    assert np.count_nonzero(array[:, :, 3]), f'Empty {target.name}'
    target.write_bytes(response.content)
    return array


def verify(session, asset, source, output):
    layer = f'paddy_condition:{asset["layer"]}'
    common = dict(service='WMS', version='1.1.1', layers=layer, styles=asset['style'],
                  format='image/png', transparent='true', srs='EPSG:4326', request='GetMap')
    image = png(session.get(BASE+'/wms', params=dict(common, bbox=','.join(map(str,asset['bbox'])), width=768, height=768), timeout=120), output/(asset['style']+'-map.png'))
    palette = np.array([tuple(bytes.fromhex(c['color'][1:])) for c in asset['legend']['legend_classes']])
    visible = image[image[:,:,3] == 255, :3].astype(int)
    assert len(visible) > 0
    assert np.all(np.min(np.max(np.abs(visible[:,None,:]-palette),axis=2),axis=1) <= 1), 'Map uses noncanonical colors'
    png(session.get(BASE+'/wms', params=dict(service='WMS', request='GetLegendGraphic', version='1.0.0', layer=layer, style=asset['style'], format='image/png'), timeout=60), output/(asset['style']+'-legend.png'))
    # Read-only native-grid WMS probe: compare real source values to actual pixels,
    # not just style XML or visually plausible map colors.
    with rasterio.open(source) as raster:
        sample = raster.read(1, out_shape=(256,256), masked=True)
        valid = np.argwhere(~np.ma.getmaskarray(sample) & np.isfinite(sample.data))
        assert len(valid)
        y, x = valid[len(valid)//2]
        size = 128
        col = min(max(0, int((x+.5)*raster.width/256)-size//2), raster.width-size)
        row = min(max(0, int((y+.5)*raster.height/256)-size//2), raster.height-size)
        window = Window(col,row,size,size)
        values = raster.read(1, window=window, masked=True)
        box = bounds(window,raster.transform)
        probe = png(session.get(BASE+'/wms', params=dict(common,bbox=','.join(map(str,box)),width=size,height=size),timeout=120), output/(asset['style']+'-native-probe.png'))
        valid_pixels = ~np.ma.getmaskarray(values) & np.isfinite(values.data)
        classes = asset['legend']['legend_classes']
        thresholds = [c['max'] for c in classes[:3]]
        bins = (values.data >= thresholds[0]).astype(int)+(values.data >= thresholds[1])+(values.data > thresholds[2])
        expected = palette[bins]
        matches = np.max(np.abs(probe[:,:,:3].astype(int)-expected),axis=2) <= 1
        assert valid_pixels.sum() > 0
        assert np.all(probe[:,:,3][valid_pixels] == 255), 'Valid source pixels became transparent'
        assert np.all(matches[valid_pixels]), f'Native-grid break/color mismatch: {int((valid_pixels & ~matches).sum())}'
        assert np.all(probe[:,:,3][~valid_pixels] == 0), 'NoData became visible'
    return dict(year=asset['year'], semanticKey=asset['semanticKey'], getMap='PASS', getLegendGraphic='PASS',
                canonicalColors='PASS', nativeGridBreaks='PASS', nativePixels=int(valid_pixels.sum()),
                noDataPreserved=True, sourceSha256=asset['sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true', required=True)
    args = parser.parse_args()
    assert '.runtime' in args.output.resolve().parts and not args.output.exists(), 'Use a new .runtime evidence directory'
    args.output.mkdir(parents=True)
    assets = json.loads((ROOT/'deploy/paddy/manifest.json').read_text(encoding='utf-8'))['assets']
    assert len(assets) == 16
    session = requests.Session()
    session.auth = ('admin', os.environ.pop('GEOSERVER_LOCAL_PASSWORD'))
    backup = []
    changed = []
    with psycopg.connect(host='127.0.0.1',port=5432,dbname='smart-rice-cultivation-management-cloud-service-platform',user='postgres',password=os.environ.pop('SMART_RICE_DB_ADMIN_PASSWORD')) as db:
        for asset in assets:
            source = args.source_root/asset['sourceRelativePath']
            with source.open('rb') as stream:
                assert hashlib.file_digest(stream,'sha256').hexdigest() == asset['sha256'], 'Authority source changed'
            rows = db.execute("SELECT id,other_params,style_name,geoserver_layer_name FROM tb_wms_service WHERE other_params->>'contract'=%s AND (other_params->>'year')::int=%s AND COALESCE(other_params->>'semanticKey',other_params->>'indicatorKey')=%s",(CONTRACT,asset['year'],asset['semanticKey'])).fetchall()
            assert len(rows)==1 and rows[0][2]==asset['style'] and rows[0][3]==asset['layer'], 'Registry identity mismatch'
            url = f'{BASE}/rest/workspaces/paddy_condition/styles/{asset["style"]}.sld'
            response = session.get(url,timeout=30)
            response.raise_for_status()
            (args.output/(asset['style']+'-before.sld')).write_bytes(response.content)
            backup.append(dict(id=rows[0][0],metadata=rows[0][1],style=asset['style']))
        (args.output/'registry-before.json').write_text(json.dumps(backup,ensure_ascii=False,indent=2),encoding='utf-8')
        results=[]
        try:
            for asset, before in zip(assets,backup):
                style=(ROOT/'deploy/paddy'/asset['styleFile']).read_bytes()
                assert hashlib.sha256(style).hexdigest()==asset['styleSha256']
                url=f'{BASE}/rest/workspaces/paddy_condition/styles/{asset["style"]}.sld'
                changed.append((url,args.output/(asset['style']+'-before.sld')))
                session.put(url,data=style,headers={'Content-Type':'application/vnd.ogc.sld+xml'},timeout=30).raise_for_status()
                result=verify(session,asset,args.source_root/asset['sourceRelativePath'],args.output)
                metadata=dict(before['metadata'],legend=asset['legend'])
                cursor=db.execute('UPDATE tb_wms_service SET other_params=%s WHERE id=%s AND other_params=%s',(Jsonb(metadata),before['id'],Jsonb(before['metadata'])))
                assert cursor.rowcount==1, 'Concurrent registry change; refusing overwrite'
                results.append(result)
                print(f'{asset["year"]}/{asset["semanticKey"]}: WMS + native pixel gates PASS',flush=True)
            db.commit()
        except BaseException:
            db.rollback()
            restore_errors=[]
            for url,path in reversed(changed):
                try:
                    session.put(url,data=path.read_bytes(),headers={'Content-Type':'application/vnd.ogc.sld+xml'},timeout=30).raise_for_status()
                except Exception as error:
                    restore_errors.append(error)
            if restore_errors:
                raise ExceptionGroup('Local style rollback incomplete; use saved backups',restore_errors)
            raise
        (args.output/'integration.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__': main()
