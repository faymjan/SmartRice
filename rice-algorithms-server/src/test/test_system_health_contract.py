from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api import system_api


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(system_api.router)
    return TestClient(app)


def test_liveness_never_probes_dependencies(monkeypatch):
    monkeypatch.setattr(system_api, "_probe_local_dependencies", lambda: (_ for _ in ()).throw(AssertionError()))
    response = _client().get("/system/live")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ALIVE"


def test_readiness_passes_only_when_all_dependencies_and_identities_pass(monkeypatch):
    monkeypatch.setattr(
        system_api,
        "_probe_local_dependencies",
        lambda: {"postgres": {"ok": True}, "redis": {"ok": True}},
    )
    monkeypatch.setattr(system_api, "_probe_canonical", lambda service: (service, {"ok": True}))
    response = _client().get("/system/ready")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "READY"


def test_readiness_classifies_identity_mismatch_and_returns_503(monkeypatch):
    monkeypatch.setattr(
        system_api,
        "_probe_local_dependencies",
        lambda: {"postgres": {"ok": True}, "redis": {"ok": True}},
    )
    monkeypatch.setattr(
        system_api,
        "_probe_canonical",
        lambda service: (
            service,
            {"ok": False, "error_class": "IDENTITY_MISMATCH"} if service == "rgb" else {"ok": True},
        ),
    )
    response = _client().get("/system/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["code"] == 503
    assert body["data"]["checks"]["rgb"]["error_class"] == "IDENTITY_MISMATCH"


def test_required_queue_mode_without_rq_flags_fails_readiness(monkeypatch):
    monkeypatch.setenv("REQUIRE_REDIS_QUEUE", "1")
    monkeypatch.delenv("USE_UAV_RQ", raising=False)
    monkeypatch.delenv("USE_SATELLITE_RQ", raising=False)
    monkeypatch.delenv("USE_RGB_ZIP_RQ", raising=False)
    checks = system_api._probe_required_task_queues()
    assert set(checks) == {"uav_queue", "satellite_queue", "rgb_zip_queue"}
    assert all(item["ok"] is False for item in checks.values())
    assert all(item["error_class"] == "QUEUE_MODE_MISCONFIGURED" for item in checks.values())


def test_task_queue_checks_are_not_required_in_local_inprocess_mode(monkeypatch):
    monkeypatch.setenv("REQUIRE_REDIS_QUEUE", "0")
    assert system_api._probe_required_task_queues() == {}


def test_identity_fails_closed_when_commit_or_cleanliness_is_unknown(monkeypatch):
    monkeypatch.setattr(
        system_api,
        "_source_identity",
        lambda: {
            "service_id": "rice-algorithms-server",
            "source_commit": None,
            "source_worktree_dirty": None,
            "entrypoint": "rice-algorithms-server/src/main.py",
            "version": "test",
        },
    )
    response = _client().get("/system/identity")
    assert response.status_code == 503
    assert response.json()["data"]["ok"] is False


def test_identity_accepts_component_clean_when_global_worktree_is_dirty(monkeypatch):
    monkeypatch.setenv("SMART_RICE_SOURCE_COMMIT", "a" * 40)
    monkeypatch.setenv("SMART_RICE_SOURCE_DIRTY", "false")
    monkeypatch.setenv("SMART_RICE_SOURCE_GLOBAL_DIRTY", "true")
    monkeypatch.setenv("SMART_RICE_SOURCE_SCOPE", "rice-algorithms-server,scripts/start-adapter-local-secure.ps1")
    response = _client().get("/system/identity")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["source_worktree_dirty"] is False
    assert data["source_global_worktree_dirty"] is True
    assert data["source_identity_scope"].startswith("rice-algorithms-server")
