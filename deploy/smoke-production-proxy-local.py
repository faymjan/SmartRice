#!/usr/bin/env python3
"""Loopback-only Caddy route smoke against built Web + existing local QA backend.

No Docker, remote server, DNS, certificates, secrets or business writes.
This is NOT a selected production image/runtime acceptance test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def get(path, headers=None):
    try:
        response = urlopen(Request('http://127.0.0.1:16680' + path, headers=headers or {}), timeout=12)
    except HTTPError as error:
        response = error
    with response:
        return response.status, response.headers.get('Content-Type', ''), response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--caddy', required=True)
    args = parser.parse_args()
    assert (ROOT / 'web/dist/index.html').is_file(), 'Build the candidate Web first'
    for port in (16680, 16681):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))  # refuse to share an occupied port
    original = (ROOT / 'deploy/Caddyfile.production').read_text(encoding='utf-8')
    config = original.replace('{\n', '{\n  auto_https off\n  persist_config off\n  default_bind 127.0.0.1\n', 1)
    config = config.replace('{$TLS_EMAIL}', 'audit@example.invalid').replace('{$PRODUCTION_DOMAIN}', 'http://127.0.0.1:16680')
    config = config.replace('spring:12653', '127.0.0.1:12654').replace('web:8080', '127.0.0.1:16681')
    config += '\nhttp://127.0.0.1:16681 {\n root * "' + (ROOT / 'web/dist').as_posix() + '"\n try_files {path} /index.html\n file_server\n}\n'
    with tempfile.TemporaryDirectory(prefix='smart-rice-proxy-smoke-') as temporary:
        directory = Path(temporary)
        fixture = directory / 'Caddyfile'
        fixture.write_text(config, encoding='utf-8')
        with (directory / 'access.log').open('wb') as log, (directory / 'runtime.log').open('wb') as err:
            process = subprocess.Popen([args.caddy, 'run', '--config', str(fixture), '--adapter', 'caddyfile'], stdout=log, stderr=err,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            try:
                for _ in range(40):
                    try:
                        root = get('/')
                        break
                    except (URLError, TimeoutError):
                        if process.poll() is not None:
                            raise RuntimeError('Local Caddy did not start')
                        time.sleep(0.25)
                else:
                    raise RuntimeError('Local proxy startup timeout')
                assert root[0] == 200 and b'<html' in root[2]
                nested = get('/screen/full-area-paddy-condition')
                assert nested[0] == 200 and nested[2] == root[2], 'SPA history fallback failed'
                assets = re.findall(rb'(?:src|href)="(/(?:assets|cesium)/[^"?]+\.(?:js|css))"', root[2])
                assert assets
                for asset in assets:
                    status, mime, body = get(asset.decode())
                    assert status == 200 and len(body) > 20 and 'text/html' not in mime, 'Asset routing failed'
                status, mime, body = get('/api/auth/me?token=SMOKE_NONSECRET_QUERY', {'satoken': 'SMOKE_NONSECRET_HEADER'})
                assert status == 401 and json.loads(body)['code'] == 401, 'API prefix/auth route failed'
                for path in ('/geoserver/wms', '/oss-server/private-object'):
                    status, mime, body = get(path)
                    assert status == 404 and b'not available' in body, 'Private service route opened'
            finally:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        records = [json.loads(line) for line in (directory / 'access.log').read_text(encoding='utf-8').splitlines() if line]
        assert records and all('headers' not in r.get('request', {}) and 'uri' not in r.get('request', {}) for r in records)
        assert 'SMOKE_NONSECRET' not in json.dumps(records), 'Access log token leak'
        print(json.dumps({'gate': 'PASS', 'scope': 'LOOPBACK_ROUTE_SMOKE_NOT_RELEASE_IMAGE',
                          'frontendRoot': 200, 'spaFallback': 200, 'assetCount': len(assets),
                          'authProxy': 401, 'directGeoServer': 404, 'directObjectStorage': 404,
                          'accessLogCredentialFilter': 'PASS', 'productionConfigSha256': hashlib.sha256(original.encode()).hexdigest(),
                          'serverTouched': False, 'tlsIssued': False, 'temporaryProxyStopped': True}, indent=2))


if __name__ == '__main__':
    main()
