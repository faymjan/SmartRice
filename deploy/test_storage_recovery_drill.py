import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("storage_drill", ROOT / "deploy/storage-recovery-drill.py")
drill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drill)
redis_spec = importlib.util.spec_from_file_location("redis_drill", ROOT / "deploy/redis-recovery-drill.py")
redis_drill = importlib.util.module_from_spec(redis_spec)
redis_spec.loader.exec_module(redis_drill)


class StorageRecoveryDrillTest(unittest.TestCase):
    def test_redis_drill_rejects_business_ports(self):
        for port in (6379, 12653, 16539, 18088, 80, 70000):
            with self.subTest(port=port), self.assertRaises(ValueError):
                redis_drill.require_isolated_port(port)

    def test_redis_drill_is_bounded_and_noeviction(self):
        source = (ROOT / "deploy/redis-recovery-drill.py").read_text(encoding="utf-8")
        self.assertIn('"--maxmemory-policy", "noeviction"', source)
        self.assertIn("time.monotonic() + 20", source)
        self.assertIn("socket_connect_timeout=1", source)
        self.assertIn("redis.ConnectionError, redis.TimeoutError", source)

    def test_local_geoserver_custom_port_overrides_start_ini(self):
        source = (ROOT / "scripts/start-geoserver-local.ps1").read_text(encoding="utf-8")
        jar = source.index("'start.jar'")
        port = source.index('"jetty.http.port=$Port"')
        self.assertGreater(port, jar)
        self.assertNotIn('"-Djetty.http.port=$Port"', source)

    def test_database_restore_target_is_strictly_isolated(self):
        drill.require_db_drill_name("smart_rice_restore_drill_20260914010203")
        for unsafe in ("postgres", "smart-rice", "smart_rice_restore_drill_", "smart_rice_restore_drill_2026;drop"):
            with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                drill.require_db_drill_name(unsafe)

    def test_application_role_name_contract_rejects_injection(self):
        self.assertTrue(drill.ROLE_NAME.fullmatch("smart_rice_app"))
        for unsafe in ("postgres;drop", "SmartRice", "role-name", "role name"):
            self.assertFalse(drill.ROLE_NAME.fullmatch(unsafe))

    def test_restore_grants_never_reset_application_password(self):
        source = (ROOT / "deploy/storage-recovery-drill.py").read_text(encoding="utf-8")
        grant_block = source[source.index("def pg_apply_runtime_grants"):source.index("def run_postgres_drill")]
        self.assertIn("GRANT SELECT, INSERT, UPDATE, DELETE", grant_block)
        sql_block = grant_block[grant_block.index('sql = f"""'):]
        self.assertNotIn("PASSWORD", sql_block.upper())
        self.assertNotIn("ALTER ROLE", sql_block.upper())

    def test_database_drill_contains_real_transaction_rollback_gate(self):
        source = (ROOT / "deploy/storage-recovery-drill.py").read_text(encoding="utf-8")
        self.assertIn("ROLLBACK TO SAVEPOINT before_update", source)
        self.assertIn('"transactionRollback": "PASS"', source)

    def test_bucket_restore_target_is_strictly_isolated(self):
        drill.require_bucket_drill_name("smart-rice-restore-drill-20260914-a1")
        for unsafe in ("smart-rice-images", "production", "smart-rice-restore-drill-../prod"):
            with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                drill.require_bucket_drill_name(unsafe)

    def test_sensitive_object_metadata_is_rejected_without_echoing_value(self):
        with self.assertRaisesRegex(RuntimeError, "Sensitive object metadata key") as raised:
            drill.safe_metadata({"Metadata": {"access-token": "must-not-appear"}})
        self.assertNotIn("must-not-appear", str(raised.exception))

    def test_rustfs_cleanup_uses_individual_deletes(self):
        class Paginator:
            def paginate(self, **kwargs):
                return [{"Contents": [{"Key": "one"}, {"Key": "two"}]}]

        class Client:
            def __init__(self):
                self.deleted = []
                self.bucket_deleted = False

            def get_paginator(self, name):
                self.paginator_name = name
                return Paginator()

            def delete_object(self, **kwargs):
                self.deleted.append(kwargs)

            def delete_bucket(self, **kwargs):
                self.bucket_deleted = kwargs

        client = Client()
        bucket = "smart-rice-restore-drill-20260914-a1"
        drill.delete_bucket_created_by_drill(client, bucket)
        self.assertEqual(["one", "two"], [item["Key"] for item in client.deleted])
        self.assertEqual({"Bucket": bucket}, client.bucket_deleted)

    def test_archive_restore_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            archive = root / "bad.zip"
            with zipfile.ZipFile(archive, "w") as target:
                target.writestr("../outside.txt", "bad")
            with self.assertRaisesRegex(RuntimeError, "Unsafe restore archive entry"):
                drill.extract_zip_safely(archive, root / "restore")
            self.assertFalse((root / "outside.txt").exists())

    def test_tree_manifest_proves_exact_roundtrip(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "source"
            source.mkdir()
            (source / "a.txt").write_text("alpha", encoding="utf-8")
            nested = source / "nested"
            nested.mkdir()
            (nested / "b.bin").write_bytes(b"\x00\x01")
            archive = root / "data.zip"
            with zipfile.ZipFile(archive, "w") as target:
                for item in drill.tree_manifest(source):
                    target.write(source / item["path"], item["path"])
            restored = root / "restored"
            drill.extract_zip_safely(archive, restored)
            self.assertEqual(drill.tree_manifest(source), drill.tree_manifest(restored))

    def test_windows_scale_geoserver_layer_path_roundtrip(self):
        raw = tempfile.mkdtemp()
        try:
            root = Path(raw)
            segment = "rgb_rx_store_2091392170257944576__nitrogen_requirement"
            relative = Path("workspaces") / segment / segment / "coverage.xml"
            archive = root / "long.zip"
            with zipfile.ZipFile(archive, "w") as target:
                target.writestr(relative.as_posix(), "<coverage/>")
            restored = root / ("evidence-" + "x" * 80) / "restored-data"
            drill.extract_zip_safely(archive, restored)
            self.assertEqual("<coverage/>", drill.filesystem_path(restored / relative).read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(drill.filesystem_path(Path(raw)), ignore_errors=False)


if __name__ == "__main__":
    unittest.main()
