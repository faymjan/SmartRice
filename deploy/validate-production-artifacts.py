#!/usr/bin/env python3
"""Offline configuration checks; requires PyYAML and Compose, not a daemon.

Default tests interpolation with NONSECRET fixture values. --env-file validates
a protected release configuration. Neither mode proves image availability,
host readiness or restore. Rendered secrets are never printed or persisted.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit, unquote
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from paddy_legend_contract import validate_asset_legend
WORKER_SERVICES = {'adapter-uav-worker', 'adapter-satellite-worker', 'adapter-rgb-zip-worker'}
SERVICES = {'proxy', 'web', 'spring', 'adapter', 'cultivation', 'rgb', 'multispectral', 'satellite', 'postgis', 'redis', 'minio', 'minio-init', 'geoserver'} | WORKER_SERVICES
CONFIG_MOUNTS = {'/etc/caddy/Caddyfile', '/docker-entrypoint-initdb.d/001-create-app-role.sh', '/policy/smart-rice-app-policy.json'}
DIGEST = re.compile(r'^[^<>\s]+@sha256:[0-9a-f]{64}$')
SHA40 = re.compile(r'^[0-9a-f]{40}$')
SHA256 = re.compile(r'^[0-9a-f]{64}$')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_model(model, root=ROOT):
    services = model['services']
    require(set(services) == SERVICES, 'Service inventory mismatch')
    ports = sorted((n, str(p['published']), int(p['target'])) for n, s in services.items() for p in s.get('ports', []))
    require(ports == [('proxy', '443', 443), ('proxy', '80', 80)], 'Only proxy TCP 80/443 may be published')
    for s in services.values():
        require(all(p.get('protocol', 'tcp') == 'tcp' for p in s.get('ports', [])), 'Unexpected port protocol')
        require(not s.get('privileged') and s.get('network_mode') != 'host', 'Privileged/host network forbidden')
        require(s.get('logging', {}).get('options', {}).get('max-file') == '5', 'Log rotation missing')
        require(bool(DIGEST.fullmatch(s['image'])), 'Image must have a complete sha256 digest')
        for v in s.get('volumes', []):
            source, target = v.get('source', ''), v['target']
            require(v['type'] == 'bind' and target != '/var/run/docker.sock', 'Unsafe volume')
            if target in CONFIG_MOUNTS:
                require(v.get('read_only') and Path(source).is_file(), 'Missing/read-write config mount')
            else:
                require(source.startswith('/srv/smart-rice/') and '..' not in PurePosixPath(source).parts, 'Persistent volume outside controlled root')
        require(s.get('restart') in ('unless-stopped', 'no'), 'Restart policy missing')
    for name in SERVICES - {'minio-init', 'proxy'}:
        s = services[name]
        require(bool(s.get('healthcheck', {}).get('test')), 'Healthcheck missing: ' + name)
        require(bool(s.get('deploy', {}).get('resources', {}).get('limits')), 'Resource limit missing: ' + name)
    require(model['networks']['app']['internal'] and model['networks']['data']['internal'], 'Internal networks required')
    for name in ('postgis', 'redis', 'minio', 'minio-init', 'geoserver'):
        require(set(services[name]['networks']) == {'data'}, 'Data service exposed to edge')
    for name in ('cultivation', 'satellite'):
        require('egress' in services[name]['networks'] and not model['networks']['egress'].get('internal', False), 'Enabled provider requires outbound network')
    app_user = services['postgis']['environment']['POSTGRES_APP_USER']
    require(app_user == 'smart_rice_app', 'Least-privilege role identity mismatch')
    require(services['spring']['environment']['SMART_RICE_DB_USER'] == app_user, 'Spring DB identity mismatch')
    require(services['adapter']['environment']['RICE_ALGORITHMS_DB_USER'] == app_user, 'Adapter DB identity mismatch')
    init = (root / 'deploy/postgres/001-create-app-role.sh').read_text(encoding='utf-8')
    require('${POSTGRES_USER:?' in init and '$POSTGRES_ADMIN_USER' not in init, 'Postgres init environment mismatch')
    for flag in ('NOSUPERUSER', 'NOCREATEDB', 'NOCREATEROLE', 'NOBYPASSRLS'):
        require(flag in init, 'Missing DB runtime restriction')
    gis = services['geoserver']
    require(gis['environment']['GEOSERVER_DATA_DIR'] == '/opt/geoserver_data', 'GeoServer persistence mismatch')
    require(any(v['target'] == '/srv/smart-rice/data/paddy-condition' and v.get('read_only') for v in gis['volumes']), 'Curated raster mount must be read-only')
    require(services['adapter']['environment']['GEOSERVER_WORKSPACE'] == 'rice_algorithm_server', 'Dynamic workspace mismatch')
    require(services['spring']['environment']['RICE_ALGORITHMS_UPLOAD_TEMP_DIR'].startswith('/srv/'), 'Windows upload path')
    spring_env = services['spring']['environment']
    pool_contract = {
        'SMART_RICE_DB_POOL_MAX_SIZE': (1, 64),
        'SMART_RICE_DB_POOL_MIN_IDLE': (0, 32),
        'SMART_RICE_DB_POOL_CONNECTION_TIMEOUT_MS': (250, 30000),
        'SMART_RICE_DB_POOL_VALIDATION_TIMEOUT_MS': (250, 10000),
        'SMART_RICE_DB_POOL_IDLE_TIMEOUT_MS': (10000, 1800000),
        'SMART_RICE_DB_POOL_MAX_LIFETIME_MS': (30000, 3600000),
    }
    for name, bounds in pool_contract.items():
        value = str(spring_env.get(name, ''))
        require(value.isdigit() and bounds[0] <= int(value) <= bounds[1],
                'Missing/unbounded production DB pool setting: ' + name)
    require(int(spring_env['SMART_RICE_DB_POOL_MIN_IDLE']) <= int(spring_env['SMART_RICE_DB_POOL_MAX_SIZE']),
            'Database minimum idle exceeds pool maximum')
    redis_pool = {
        'SPRING_DATA_REDIS_CONNECT_TIMEOUT': '5s',
        'SPRING_DATA_REDIS_TIMEOUT': '10s',
        'SPRING_DATA_REDIS_LETTUCE_POOL_MAX_ACTIVE': '64',
        'SPRING_DATA_REDIS_LETTUCE_POOL_MAX_WAIT': '2s',
        'SPRING_DATA_REDIS_LETTUCE_POOL_MAX_IDLE': '16',
        'SPRING_DATA_REDIS_LETTUCE_POOL_MIN_IDLE': '2',
    }
    for name, expected in redis_pool.items():
        require(str(spring_env.get(name, '')) == expected, 'Redis pool/timeout drift: ' + name)
    require(spring_env.get('SMART_RICE_REDIS_KEY_NAMESPACE') == 'prod',
            'Production Redis key namespace must be explicit and isolated')
    require(str(spring_env.get('SMART_RICE_SESSION_TIMEOUT_SECONDS', '')).isdigit()
            and 300 <= int(spring_env['SMART_RICE_SESSION_TIMEOUT_SECONDS']) <= 86400,
            'Production absolute session timeout must be bounded')
    require(str(spring_env.get('SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS', '')).isdigit()
            and 300 <= int(spring_env['SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS']) <= 86400,
            'Production session inactivity timeout must be bounded')
    require(int(spring_env['SMART_RICE_SESSION_TIMEOUT_SECONDS']) >=
            int(spring_env['SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS']),
            'Absolute session timeout cannot be shorter than inactivity timeout')
    bounded_timeout_vars = (
        'CULTIVATION_TASK_TIMEOUT_MS',
        'RGB_COG_LEDGER_TIMEOUT_MS',
        'RGB_COG_STATUS_TIMEOUT_MS',
        'GEO_SERVICE_CONNECT_TIMEOUT_MS',
        'GEO_SERVICE_READ_TIMEOUT_MS',
        'OBJECT_STORAGE_CONNECT_TIMEOUT_MS',
        'OBJECT_STORAGE_ACQUISITION_TIMEOUT_MS',
        'OBJECT_STORAGE_SOCKET_TIMEOUT_MS',
        'OBJECT_STORAGE_API_CALL_ATTEMPT_TIMEOUT_MS',
        'OBJECT_STORAGE_API_CALL_TIMEOUT_MS',
    )
    for name in bounded_timeout_vars:
        require(str(spring_env.get(name, '')).isdigit() and int(spring_env[name]) > 0,
                'Missing/non-positive production timeout: ' + name)
    require(int(spring_env['OBJECT_STORAGE_API_CALL_TIMEOUT_MS']) >=
            int(spring_env['OBJECT_STORAGE_API_CALL_ATTEMPT_TIMEOUT_MS']),
            'Object storage total timeout shorter than attempt timeout')
    require('/health/ready' in ' '.join(services['spring']['healthcheck']['test']), 'Backend readiness healthcheck missing')
    require('/system/ready' in ' '.join(services['adapter']['healthcheck']['test']), 'Adapter readiness healthcheck missing')
    require(services['spring']['environment']['SMART_RICE_SOURCE_DIRTY'] == 'false', 'Spring image must declare clean source')
    require(services['adapter']['environment']['SMART_RICE_SOURCE_DIRTY'] == 'false', 'Adapter image must declare clean source')
    source_commit = services['spring']['environment']['SMART_RICE_SOURCE_COMMIT']
    require(bool(re.fullmatch(r'[0-9a-f]{40}', source_commit)), 'Smart Rice source commit must be exact')
    require(services['adapter']['environment']['SMART_RICE_SOURCE_COMMIT'] == source_commit, 'Smart Rice image identity drift')
    adapter_env = services['adapter']['environment']
    for flag in ('REQUIRE_REDIS_QUEUE', 'USE_UAV_RQ', 'USE_SATELLITE_RQ', 'USE_RGB_ZIP_RQ'):
        require(adapter_env.get(flag) == '1', 'Production task queue flag missing: ' + flag)
    require(adapter_env.get('STRICT_TIFF_MAGIC') == '1', 'Production TIFF magic validation must fail closed')
    raster_limits = {
        'RGB_COG_MAX_SOURCE_BYTES': (1, 64 * 1024**3),
        'RGB_COG_MAX_SOURCE_PIXELS': (1, 2_000_000_000),
        'RGB_COG_MAX_BANDS': (1, 16),
    }
    for name, bounds in raster_limits.items():
        value = str(adapter_env.get(name, ''))
        require(value.isdigit() and bounds[0] <= int(value) <= bounds[1],
                'Missing/unbounded production raster input limit: ' + name)
    require(adapter_env.get('CANONICAL_POLL_TRANSIENT_RETRY_LIMIT') == '30',
            'Canonical transient retry limit drift')
    require(adapter_env.get('CANONICAL_POLL_TRANSIENT_BACKOFF_SECONDS') == '1',
            'Canonical transient retry backoff drift')
    worker_contracts = {
        'adapter-uav-worker': 'bootstrap.uav_rq_worker',
        'adapter-satellite-worker': 'bootstrap.satellite_rq_worker',
        'adapter-rgb-zip-worker': 'bootstrap.rgb_zip_rq_worker',
    }
    for name, module in worker_contracts.items():
        worker = services[name]
        require(module in ' '.join(worker.get('command', [])), 'Wrong RQ worker entrypoint: ' + name)
        require(worker['environment'].get('REQUIRE_REDIS_QUEUE') == '1', 'Worker may not use local fallback: ' + name)
        require(worker['environment'].get('REDIS_DB') == '10', 'Worker Redis namespace drift: ' + name)
        require(worker['environment'].get('GEOSERVER_BASE_URL') == adapter_env.get('GEOSERVER_BASE_URL'),
                'Worker GeoServer endpoint drift: ' + name)
        require(worker['environment'].get('SMART_SERVICE_AREA_CODE') == 'SHANGHAI',
                'Worker service-area identity drift: ' + name)
        require(any(v['target'] == '/srv/smart-rice/algorithm-data' for v in worker.get('volumes', [])),
                'Worker artifact volume missing: ' + name)
    require(services['minio-init']['environment']['MINIO_BUCKET'] == 'smart-rice-assets', 'Bucket policy mismatch')
    redis_command = ' '.join(services['redis'].get('command', []))
    for token in ('--appendonly yes', '--appendfsync everysec', '--maxmemory 1536mb', '--maxmemory-policy noeviction'):
        require(token in redis_command, 'Redis persistence/memory fail-closed contract missing: ' + token)


def check_template_image_pins(template, pins):
    image_names = {
        'cultivation': ('SMART_RICE_CULTIVATION_IMAGE', 'cultivation'),
        'm3m': ('SMART_RICE_MULTISPECTRAL_IMAGE', 'multispectral'),
        'rgb': ('SMART_RICE_RGB_IMAGE', 'rgb'),
        'satellite': ('SMART_RICE_SATELLITE_IMAGE', 'satellite'),
    }
    for service, (key, image_name) in image_names.items():
        pattern = rf'^{key}=<registry/{image_name}-([0-9a-f]{{8}})@sha256:digest>$'
        match = re.search(pattern, template, re.M)
        require(match is not None and match.group(1) == pins['services'][service]['sourceCommit'][:8],
                'Production image template pin drift: ' + service)


def check_runtime_pins(root=ROOT):
    path = root / 'rice-algorithms-server/config/canonical-runtime-pins.json'
    pins = json.loads(path.read_text(encoding='utf-8'))
    require(pins.get('schemaVersion') == 1, 'Runtime pin schema mismatch')
    services = pins.get('services', {})
    for name in ('cultivation', 'm3m', 'rgb', 'satellite'):
        pin = services.get(name, {})
        require(pin.get('integrationStatus') == 'ACTIVE', 'Inactive runtime pin: ' + name)
        require(bool(SHA40.fullmatch(str(pin.get('sourceCommit', '')))), 'Invalid runtime commit: ' + name)
        require(bool(SHA256.fullmatch(str(pin.get('manifestFingerprint', '')))), 'Invalid runtime fingerprint: ' + name)
    phenology = services.get('phenology', {})
    require(phenology.get('integrationStatus') == 'NOT_APPLICABLE', 'Phenology integration status drift')
    require(phenology.get('sourceCommit') is None and phenology.get('manifestFingerprint') is None,
            'Unconsumed Phenology must not have an invented pin')
    check_template_image_pins((root / '.env.production.example').read_text(encoding='utf-8'), pins)
    return pins


def check_paddy(root=ROOT, data_root=None, source_root=None):
    base = root / 'deploy/paddy'
    manifest = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
    assets = manifest['assets']
    require(Counter(a['year'] for a in assets) == {2024: 6, 2025: 4, 2026: 6}, 'Annual asset count mismatch')
    require(len({(a['year'], a['semanticKey']) for a in assets}) == 16, 'Duplicate business key')
    require(len({a['destinationRelativePath'] for a in assets}) == 16, 'Duplicate destination')
    for a in assets:
        require(a['semanticKey'] != 'riceDistribution' and a['workspace'] == 'paddy_condition', 'Invalid curated asset')
        require(a['status'] == 'SOURCE_DATA_REQUIRED', 'Production availability cannot inherit local PASS')
        for key in ('sourceRelativePath', 'destinationRelativePath', 'styleFile'):
            p = PurePosixPath(a[key])
            require(not p.is_absolute() and '..' not in p.parts and ':' not in a[key] and '\\' not in a[key], 'Unsafe asset path')
        require(a['destinationRelativePath'].startswith(str(a['year']) + '/'), 'Wrong year directory')
        style = base / a['styleFile']
        require(hashlib.sha256(style.read_bytes()).hexdigest() == a['styleSha256'], 'SLD checksum mismatch: ' + a['styleFile'])
        ET.parse(style)
        validate_asset_legend(a, style.read_bytes())
        require(a['crs'] == 'EPSG:4326' and len(a['bbox']) == 4 and a['unit'], 'Incomplete metadata')
        for supplied, key in ((data_root, 'destinationRelativePath'), (source_root, 'sourceRelativePath')):
            if supplied:
                target = (supplied / a[key]).resolve()
                require(target.is_relative_to(supplied.resolve()), 'Symlink escapes asset root')
                require(target.stat().st_size == a['sizeBytes'], 'Raster size mismatch')
                with target.open('rb') as stream:
                    require(hashlib.file_digest(stream, 'sha256').hexdigest() == a['sha256'], 'Raster SHA256 mismatch')
    return manifest


def render(env_file=None):
    template = (ROOT / '.env.production.example').read_text(encoding='utf-8')
    keys = set(re.findall(r'^([A-Z][A-Z0-9_]*)=', template, re.M))
    compose_text = (ROOT / 'docker-compose.production.yml').read_text(encoding='utf-8')
    referenced = set(re.findall(r'(?<!\$)\$\{([A-Z][A-Z0-9_]*)', compose_text))
    require(referenced <= keys, 'Compose variable missing from env template')
    # Inherited local/DPAPI values must never override the audit file.
    clean_env = {k: v for k, v in os.environ.items() if k not in keys}
    with tempfile.TemporaryDirectory(prefix='smart-rice-config-') as temp:
        if env_file is None:
            lines = []
            for line in template.splitlines():
                if '=' in line and not line.startswith('#'):
                    key, value = line.split('=', 1)
                    if key.endswith('_IMAGE'):
                        value = 'example.invalid/audit/' + key.lower() + '@sha256:' + 'a' * 64
                    elif key == 'SMART_RICE_SOURCE_COMMIT':
                        value = 'a' * 40
                    elif '<' in value:
                        value = 'NONSECRET_VALIDATION_FIXTURE'
                    line = key + '=' + value
                lines.append(line)
            path = Path(temp) / 'fixture.env'
            path.write_text('\n'.join(lines), encoding='utf-8')
        else:
            path = env_file.resolve()
            require(path.is_file(), 'Release environment file missing')
            require(not path.is_relative_to(ROOT), 'Production secret file must be outside source checkout')
            if os.name != 'nt':
                require(path.stat().st_mode & 0o077 == 0, 'Secret file must be mode 0600')
        cmd = ['docker', 'compose', '--env-file', str(path), '-f', str(ROOT / 'docker-compose.production.yml'), 'config', '--format', 'json']
        result = subprocess.run(cmd, cwd=ROOT, env=clean_env, capture_output=True, text=True, encoding='utf-8', timeout=60)
        require(result.returncode == 0, 'Compose interpolation failed (output suppressed to protect secrets)')
        model = json.loads(result.stdout)
        if env_file:
            for service in model['services'].values():
                for value in service.get('environment', {}).values():
                    text = str(value or '')
                    require('<' not in text and 'NONSECRET_VALIDATION_FIXTURE' not in text, 'Release environment contains placeholders')
            services = model['services']
            pg = services['postgis']['environment']
            require(pg['POSTGRES_PASSWORD'] != pg['POSTGRES_APP_PASSWORD'], 'DB admin/app credentials must differ')
            require(pg['POSTGRES_USER'] != pg['POSTGRES_APP_USER'], 'DB admin/app identities must differ')
            mi = services['minio']['environment']
            app = services['minio-init']['environment']
            require(mi['MINIO_ROOT_USER'] != app['MINIO_APP_ACCESS_KEY'], 'MinIO root/app identities must differ')
            require(mi['MINIO_ROOT_PASSWORD'] != app['MINIO_APP_SECRET_KEY'], 'MinIO root/app credentials must differ')
            gis = services['geoserver']['environment']
            runtime = services['adapter']['environment']
            require(gis['GEOSERVER_ADMIN_USER'] != runtime['GEOSERVER_USER'], 'GeoServer admin/app identities must differ')
            require(gis['GEOSERVER_ADMIN_PASSWORD'] != runtime['GEOSERVER_PASSWORD'], 'GeoServer admin/app credentials must differ')
            uri = urlsplit(services['cultivation']['environment']['REDIS_URL'])
            require(uri.hostname == 'redis' and uri.port == 6379 and uri.path == '/13', 'Cultivation Redis route mismatch')
            require(unquote(uri.password or '') == services['redis']['environment']['REDIS_PASSWORD'], 'Cultivation Redis credential mismatch')
        return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--source-root', type=Path, help='Read-only authority source SHA256 check; never copies')
    parser.add_argument('--data-root', type=Path, help='Read-only staged destination SHA256 check')
    parser.add_argument('--caddy', help='Local Caddy executable for actual syntax/provision validate (never run)')
    args = parser.parse_args()
    yaml.safe_load((ROOT / 'docker-compose.production.yml').read_text(encoding='utf-8'))
    check_runtime_pins()
    check_model(render(args.env_file))
    check_paddy(data_root=args.data_root, source_root=args.source_root)
    if args.caddy:
        env = dict(os.environ, PRODUCTION_DOMAIN='audit.example.invalid', TLS_EMAIL='audit@example.invalid')
        result = subprocess.run([args.caddy, 'validate', '--config', str(ROOT / 'deploy/Caddyfile.production'), '--adapter', 'caddyfile'], env=env, capture_output=True, timeout=45)
        require(result.returncode == 0, 'Caddy syntax/provision validation failed')
    print('VALIDATION_MODE=' + ('RELEASE_CONFIG_ONLY' if args.env_file else 'NONSECRET_TEMPLATE'))
    for gate in ('PRODUCTION_COMPOSE_CONFIG_GATE', 'PRODUCTION_PORT_EXPOSURE_GATE', 'PRODUCTION_VOLUME_GATE', 'PRODUCTION_ENV_CONTRACT_GATE', 'CANONICAL_RUNTIME_PIN_SOURCE_GATE', 'PADDY_PRODUCTION_DATA_CONTRACT_GATE'):
        print(gate + '=PASS')
    print('REVERSE_PROXY_SYNTAX_GATE=' + ('PASS' if args.caddy else 'NOT_RUN'))
    print('PRODUCTION_READINESS_GATE=NOT_ASSESSED')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print('PRODUCTION_ARTIFACT_VALIDATION=FAIL: ' + str(exc))
        raise SystemExit(1)
