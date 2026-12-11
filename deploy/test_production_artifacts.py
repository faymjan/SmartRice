"""Regression tests for production-only contracts (no live services)."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('production', Path(__file__).with_name('validate-production-artifacts.py'))
production = importlib.util.module_from_spec(spec)
spec.loader.exec_module(production)


class ProductionContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = production.render()

    def test_template_compose(self):
        production.check_runtime_pins()
        production.check_model(self.model)

    def test_runtime_image_template_rejects_superseded_rgb_pin(self):
        root = Path(__file__).resolve().parents[1]
        template = (root / '.env.production.example').read_text(encoding='utf-8')
        pins = json.loads((root / 'rice-algorithms-server/config/canonical-runtime-pins.json').read_text(encoding='utf-8'))
        production.check_template_image_pins(template, pins)
        with self.assertRaisesRegex(ValueError, 'rgb'):
            production.check_template_image_pins(template.replace('rgb-e1276f97', 'rgb-31e03e13'), pins)

    def test_real_16_asset_contract_and_styles(self):
        production.check_paddy()

    def reject(self, mutate):
        model = copy.deepcopy(self.model)
        mutate(model)
        with self.assertRaises(ValueError):
            production.check_model(model)

    def test_internal_port_cannot_be_published(self):
        self.reject(lambda m: m['services']['postgis'].update(ports=[{'published': '5432', 'target': 5432}]))

    def test_partial_digest_not_accepted(self):
        self.reject(lambda m: m['services']['web'].update(image='registry/web@sha256:digest'))

    def test_privileged_rejected(self):
        self.reject(lambda m: m['services']['web'].update(privileged=True))

    def test_root_db_role_rejected(self):
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_DB_USER='postgres'))

    def test_raster_write_mount_rejected(self):
        self.reject(lambda m: m['services']['geoserver']['volumes'][-1].update(read_only=False))

    def test_weather_egress_required(self):
        self.reject(lambda m: m['services']['cultivation']['networks'].pop('egress'))

    def test_data_edge_access_rejected(self):
        self.reject(lambda m: m['services']['redis']['networks'].update(edge={}))

    def test_windows_upload_path_rejected(self):
        self.reject(lambda m: m['services']['spring']['environment'].update(RICE_ALGORITHMS_UPLOAD_TEMP_DIR='G:/data'))

    def test_unbounded_or_inverted_io_timeout_rejected(self):
        self.reject(lambda m: m['services']['spring']['environment'].update(GEO_SERVICE_READ_TIMEOUT_MS='0'))
        self.reject(lambda m: m['services']['spring']['environment'].update(OBJECT_STORAGE_API_CALL_TIMEOUT_MS='300000'))

    def test_database_and_redis_pool_waits_are_bounded(self):
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_DB_POOL_CONNECTION_TIMEOUT_MS='0'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_DB_POOL_MAX_SIZE='10000'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SPRING_DATA_REDIS_LETTUCE_POOL_MAX_WAIT='-1ms'))
        self.reject(lambda m: m['services']['redis'].update(command=['redis-server', '--maxmemory-policy', 'allkeys-lru']))

    def test_auth_namespace_and_session_lifetimes_are_bounded(self):
        self.reject(lambda m: m['services']['spring']['environment'].pop('SMART_RICE_REDIS_KEY_NAMESPACE'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_REDIS_KEY_NAMESPACE='qa'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_SESSION_TIMEOUT_SECONDS='-1'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_SESSION_TIMEOUT_SECONDS='86401'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_SESSION_TIMEOUT_SECONDS='3600'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS='-1'))
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS='999999'))

    def test_release_policy_session_defaults_are_24h_absolute_and_8h_inactivity(self):
        spring = self.model['services']['spring']['environment']
        self.assertEqual('86400', str(spring['SMART_RICE_SESSION_TIMEOUT_SECONDS']))
        self.assertEqual('28800', str(spring['SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS']))

    def test_error_page_not_a_healthcheck(self):
        self.reject(lambda m: m['services']['spring']['healthcheck'].update(test=['CMD', 'curl', 'http://localhost/error']))

    def test_liveness_cannot_replace_dependency_readiness(self):
        self.reject(lambda m: m['services']['adapter']['healthcheck'].update(test=['CMD', 'curl', 'http://localhost/system/health']))

    def test_dirty_or_mismatched_smart_rice_identity_rejected(self):
        self.reject(lambda m: m['services']['spring']['environment'].update(SMART_RICE_SOURCE_DIRTY='true'))
        self.reject(lambda m: m['services']['adapter']['environment'].update(SMART_RICE_SOURCE_COMMIT='b' * 40))

    def test_bucket_policy_must_match(self):
        self.reject(lambda m: m['services']['minio-init']['environment'].update(MINIO_BUCKET='other'))

    def test_bucket_policy_is_canonical_and_least_privilege(self):
        root = Path(__file__).resolve().parents[1]
        policy = json.loads((root / 'deploy/minio/smart-rice-app-policy.json').read_text(encoding='utf-8'))
        self.assertEqual(
            [
                's3:GetBucketLocation',
                's3:ListBucket',
                's3:ListBucketMultipartUploads',
            ],
            policy['Statement'][0]['Action'],
        )
        self.assertEqual(['arn:aws:s3:::smart-rice-assets'], policy['Statement'][0]['Resource'])
        self.assertEqual(
            [
                's3:AbortMultipartUpload',
                's3:DeleteObject',
                's3:GetObject',
                's3:ListMultipartUploadParts',
                's3:PutObject',
            ],
            policy['Statement'][1]['Action'],
        )
        self.assertEqual(['arn:aws:s3:::smart-rice-assets/*'], policy['Statement'][1]['Resource'])
        serialized = json.dumps(policy, sort_keys=True)
        self.assertNotIn('smart-rice-prod', serialized)
        self.assertNotIn('geo-show-hub', serialized)

    def test_paddy_assets_use_authenticated_read_only_delivery(self):
        root = Path(__file__).resolve().parents[1]
        caddy = (root / 'deploy/Caddyfile.production').read_text(encoding='utf-8')
        spring = self.model['services']['spring']['environment']
        proxy = self.model['services']['proxy']
        self.assertIn('handle_path /paddy-assets/{$MINIO_BUCKET}/paddy-condition/preview/*', caddy)
        self.assertIn('forward_auth spring:12653', caddy)
        self.assertIn('uri /auth/me', caddy)
        self.assertIn('private, max-age=31536000, immutable', caddy)
        self.assertIn('handle /paddy-assets/*', caddy)
        self.assertEqual('/paddy-assets', spring['SMART_RICE_PADDY_ASSET_BASE_PATH'])
        self.assertEqual('smart-rice-assets', spring['SMART_RICE_PADDY_ASSET_BUCKET'])
        self.assertTrue(any(v['target'] == '/srv/smart-rice/data/paddy-condition' and v.get('read_only') for v in proxy['volumes']))
        init = ' '.join(self.model['services']['minio-init']['entrypoint'])
        self.assertNotIn('mc anonymous set', init)

    def test_release_manifest_declares_asset_delivery_contract(self):
        root = Path(__file__).resolve().parents[1]
        prepare = (root / 'scripts/prepare-production-data.ps1').read_text(encoding='utf-8')
        bootstrap = (root / 'scripts/bootstrap-production-data.sh').read_text(encoding='utf-8')
        verify = (root / 'scripts/verify-production-data.sh').read_text(encoding='utf-8')
        self.assertIn('PADDY_ASSET_DELIVERY_V1', prepare)
        self.assertIn('BEARER_FORWARD_AUTH', prepare)
        self.assertIn('backend_binary_proxy = $false', prepare)
        self.assertIn('$objectRelative = Join-Path $year (Join-Path $semanticKey ($sourceHash + $extension))', prepare)
        self.assertIn('storage_key = "paddy-condition/$prefix/$year/$semanticKey/$hash$extension"', prepare)
        self.assertIn('X-Amz-Meta-Sha256', bootstrap)
        self.assertIn('mc anonymous get', bootstrap)
        self.assertIn('expected 32 paddy image objects', verify)

    def test_production_requires_persistent_task_workers(self):
        self.reject(lambda m: m['services']['adapter']['environment'].update(USE_UAV_RQ='0'))
        self.reject(lambda m: m['services']['adapter-uav-worker'].update(command=['python', '-m', 'wrong']))
        self.reject(lambda m: m['services']['adapter-rgb-zip-worker']['environment'].update(REDIS_DB='0'))

    def test_raster_inputs_are_strict_and_resource_bounded(self):
        self.reject(lambda m: m['services']['adapter']['environment'].update(STRICT_TIFF_MAGIC='0'))
        self.reject(lambda m: m['services']['adapter']['environment'].update(RGB_COG_MAX_SOURCE_BYTES='0'))
        self.reject(lambda m: m['services']['adapter']['environment'].update(RGB_COG_MAX_SOURCE_PIXELS='999999999999'))
        self.reject(lambda m: m['services']['adapter']['environment'].update(RGB_COG_MAX_BANDS='64'))

    def test_adapter_image_copies_the_single_runtime_pin_source(self):
        root = Path(__file__).resolve().parents[1]
        dockerfile = (root / 'rice-algorithms-server' / 'Dockerfile').read_text(encoding='utf-8')
        pins = json.loads((root / 'rice-algorithms-server' / 'config' / 'canonical-runtime-pins.json').read_text(encoding='utf-8'))
        self.assertIn('COPY config/ config/', dockerfile)
        self.assertEqual('ACTIVE', pins['services']['rgb']['integrationStatus'])
        self.assertEqual('NOT_APPLICABLE', pins['services']['phenology']['integrationStatus'])

    def test_executable_storage_recovery_drills_are_versioned(self):
        root = Path(__file__).resolve().parents[1]
        storage = (root / 'deploy/storage-recovery-drill.py').read_text(encoding='utf-8')
        redis = (root / 'deploy/redis-recovery-drill.py').read_text(encoding='utf-8')
        self.assertIn('pg_restore', storage)
        self.assertIn('smart_rice_restore_drill_', storage)
        self.assertIn('smart-rice-restore-drill-', storage)
        self.assertNotIn('--clean', storage)
        self.assertIn('appendonly', redis)
        self.assertIn('noeviction', redis)


if __name__ == '__main__':
    unittest.main()
