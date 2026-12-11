import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("health", ROOT / "deploy/production-health.py")
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)


class ProductionControlTest(unittest.TestCase):
    def healthy(self):
        rows = []
        for name in health.REQUIRED:
            rows.append({
                "Service": name,
                "State": "exited" if name == "minio-init" else "running",
                "Health": "" if name == "minio-init" else "healthy",
                "ExitCode": 0,
            })
        return rows

    def test_healthy_inventory_passes(self):
        self.assertEqual((True, []), health.evaluate(self.healthy()))

    def test_missing_unhealthy_and_incomplete_init_fail_closed(self):
        rows = self.healthy()
        rows = [item for item in rows if item["Service"] != "redis"]
        next(item for item in rows if item["Service"] == "rgb")["Health"] = "unhealthy"
        next(item for item in rows if item["Service"] == "minio-init")["ExitCode"] = 2
        ok, failures = health.evaluate(rows)
        self.assertFalse(ok)
        self.assertIn("redis:MISSING", failures)
        self.assertIn("rgb:NOT_HEALTHY", failures)
        self.assertIn("minio-init:NOT_COMPLETED", failures)

    def test_control_never_removes_volumes_or_prunes(self):
        source = (ROOT / "deploy/production-control.sh").read_text(encoding="utf-8")
        self.assertNotIn("down -v", source)
        self.assertNotIn("docker system prune", source.lower())
        for action in ("start", "stop", "restart", "status", "health"):
            self.assertIn(action, source)

    def test_release_build_requires_digest_pins_clean_source_and_secret_mount(self):
        source = (ROOT / "deploy/build-release-images.sh").read_text(encoding="utf-8")
        self.assertIn("@sha256:[0-9a-f]{64}", source)
        self.assertIn("status --porcelain", source)
        self.assertIn("--secret id=smart_rice_rsa_public_key", source)
        self.assertNotIn("--build-arg VITE_SMART_RICE_RSA_PUBLIC_KEY", source)
        self.assertIn("SMART_RICE_SOURCE_COMMIT", source)

    def test_web_release_build_requires_all_browser_contract_inputs(self):
        dockerfile = (ROOT / "web/Dockerfile.production").read_text(encoding="utf-8")
        build = (ROOT / "deploy/build-release-images.sh").read_text(encoding="utf-8")
        bundle_gate = (ROOT / "web/scripts/assert-production-bundle.mjs").read_text(encoding="utf-8")
        self.assertIn("smart_rice_rsa_public_key", dockerfile)
        self.assertIn("smart_rice_tdt_access_key", dockerfile)
        self.assertIn("VITE_MINIO_BUCKET_NAME", dockerfile)
        self.assertIn("--secret id=smart_rice_tdt_access_key", build)
        self.assertIn("--build-arg VITE_MINIO_BUCKET_NAME", build)
        self.assertIn("/oss-server/undefined", bundle_gate)
        self.assertIn("OWNER_REQUIRED_DOMAIN_RESTRICTED_BROWSER_KEY", bundle_gate)


if __name__ == "__main__":
    unittest.main()
