from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from service import canonical_algorithm_client as client


def _canonical_responses(service: str, *, override: dict | None = None):
    expected = client.CANONICAL_CONTRACTS[service]
    manifest = {
        "id": expected["service_id"],
        "algorithm_key": expected["algorithm_key"],
        "contract_version": expected["contract_version"],
        "manifest_contract_sha256": expected["manifest_fingerprint"],
        "machine_rate_unit": expected["machine_rate_unit"],
        "rate_semantics": expected["rate_semantics"],
        "tool_version": "1.0.0",
        "capabilities": ["TEST"],
    }
    if expected["tool_contract_required"]:
        manifest.update({
            "tool_contract_version": "1",
            "tool_id": expected["tool_id"],
            "resource": {"resource_class": expected["resource_class"]},
            "scientific_governance": {"implementation_status": "IMPLEMENTED"},
            "execution": {
                "cancel_supported": True,
                "legacy_routes": {"cancel": "POST /api/tasks/{task_id}/cancel"},
            },
        })
    manifest.update(override or {})
    paths = {
        path: {method: {"responses": {"200": {}}}}
        for method, path in expected["endpoints"]
    }

    def respond(_method, url, **_kwargs):
        if url.endswith("/api/version"):
            return {
                "data": {
                    "id": expected["service_id"],
                    "source_repo": client.CANONICAL_SOURCE_REPO,
                    "source_commit": expected["expected_source_commit"],
                    "source_worktree_dirty": False,
                    "version": "test",
                    "process_id": 4242,
                    "entrypoint": f"{service}/app.py",
                }
            }
        if url.endswith("/api/health"):
            return {"data": {"ok": True}}
        if url.endswith("/api/manifest"):
            return {"data": manifest}
        if url.endswith("/openapi.json"):
            return {"paths": paths}
        raise AssertionError(url)

    return respond


def test_canonical_runtime_is_required_and_legacy_is_rejected(monkeypatch):
    monkeypatch.delenv("SMART_RICE_ALGORITHM_RUNTIME", raising=False)
    assert client.canonical_runtime_enabled() is True
    monkeypatch.setenv("SMART_RICE_ALGORITHM_RUNTIME", "legacy")
    with pytest.raises(client.CanonicalContractError, match="retired"):
        client.canonical_runtime_enabled()


@pytest.mark.parametrize("service", ["cultivation", "rgb", "uav", "satellite"])
def test_canonical_identity_contract_passes(monkeypatch, service):
    monkeypatch.setattr(client, "_request_json", _canonical_responses(service))
    identity = client.canonical_identity(service)
    assert identity["source_commit"] == client.CANONICAL_CONTRACTS[service]["expected_source_commit"]
    assert identity["source_repo"] == client.CANONICAL_SOURCE_REPO
    assert identity["runtime_instance_id"] == "4242"
    if client.CANONICAL_CONTRACTS[service]["tool_contract_required"]:
        assert identity["tool_contract_version"] == "1"
        assert identity["resource"]["resource_class"] == client.CANONICAL_CONTRACTS[service]["resource_class"]


def test_cultivation_runtime_instance_identity_is_required(monkeypatch):
    respond = _canonical_responses("cultivation")

    def without_process_id(method, url, **kwargs):
        payload = respond(method, url, **kwargs)
        if url.endswith("/api/version"):
            payload["data"].pop("process_id")
        return payload

    monkeypatch.setattr(client, "_request_json", without_process_id)
    with pytest.raises(client.CanonicalContractError, match="runtime instance identity missing"):
        client.canonical_identity("cultivation")


def test_cultivation_uses_its_own_accepted_commit_without_cross_service_fallback(monkeypatch):
    respond = _canonical_responses("cultivation")

    def rgb_commit(method, url, **kwargs):
        payload = respond(method, url, **kwargs)
        if url.endswith("/api/version"):
            payload["data"]["source_commit"] = client.CANONICAL_CONTRACTS["rgb"]["expected_source_commit"]
        return payload

    monkeypatch.setattr(client, "_request_json", rgb_commit)
    with pytest.raises(client.CanonicalContractError, match="source commit mismatch"):
        client.canonical_identity("cultivation")


def test_missing_service_pin_fails_closed(monkeypatch):
    monkeypatch.setattr(client, "_request_json", _canonical_responses("rgb"))
    monkeypatch.delitem(client.CANONICAL_CONTRACTS["rgb"], "expected_source_commit")
    with pytest.raises(client.CanonicalContractError, match="expected source pin missing"):
        client.canonical_identity("rgb")


def test_unknown_service_fails_closed():
    with pytest.raises(client.CanonicalContractError, match="unsupported canonical service"):
        client.canonical_identity("phenology")


def test_global_commit_environment_cannot_override_service_pin(monkeypatch):
    monkeypatch.setenv("CANONICAL_SOURCE_COMMIT", "a" * 40)
    monkeypatch.setattr(client, "_request_json", _canonical_responses("cultivation"))
    identity = client.canonical_identity("cultivation")
    assert identity["source_commit"] == client.CANONICAL_CONTRACTS["cultivation"]["expected_source_commit"]


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("tool_contract_version", "99"),
        ("tool_id", "wrong-tool"),
    ],
)
def test_canonical_contract_drift_fails_closed(monkeypatch, field, bad_value):
    monkeypatch.setattr(
        client,
        "_request_json",
        _canonical_responses("rgb", override={field: bad_value}),
    )
    with pytest.raises(client.CanonicalContractError, match="contract mismatch"):
        client.canonical_identity("rgb")


def test_manifest_fingerprint_mismatch_fails_closed(monkeypatch):
    monkeypatch.setattr(
        client,
        "_request_json",
        _canonical_responses("satellite", override={"manifest_contract_sha256": "0" * 64}),
    )
    with pytest.raises(client.CanonicalContractError, match="manifest_contract_sha256"):
        client.canonical_identity("satellite")


def test_missing_required_endpoint_fails_closed(monkeypatch):
    respond = _canonical_responses("rgb")

    def without_start(method, url, **kwargs):
        payload = respond(method, url, **kwargs)
        if url.endswith("/openapi.json"):
            payload["paths"].pop("/api/start-prescription")
        return payload

    monkeypatch.setattr(client, "_request_json", without_start)
    with pytest.raises(client.CanonicalContractError, match="endpoint contract missing"):
        client.canonical_identity("rgb")


def test_dirty_canonical_build_fails_closed(monkeypatch):
    respond = _canonical_responses("rgb")

    def dirty(method, url, **kwargs):
        payload = respond(method, url, **kwargs)
        if url.endswith("/api/version"):
            payload["data"]["source_worktree_dirty"] = True
        return payload

    monkeypatch.setattr(client, "_request_json", dirty)
    with pytest.raises(client.CanonicalContractError, match="worktree is dirty"):
        client.canonical_identity("rgb")


def test_unreviewed_canonical_source_commit_fails_closed(monkeypatch):
    respond = _canonical_responses("rgb")

    def wrong_commit(method, url, **kwargs):
        payload = respond(method, url, **kwargs)
        if url.endswith("/api/version"):
            payload["data"]["source_commit"] = "a" * 40
        return payload

    monkeypatch.setattr(client, "_request_json", wrong_commit)
    with pytest.raises(client.CanonicalContractError, match="source commit mismatch"):
        client.canonical_identity("rgb")


def test_canonical_network_failure_never_invokes_legacy(monkeypatch):
    monkeypatch.setattr(
        client,
        "_request_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            client.CanonicalAlgorithmError("network down")
        ),
    )
    with pytest.raises(client.CanonicalAlgorithmError, match="network down"):
        client.canonical_identity("rgb")


def test_finished_task_without_result_fails_closed(monkeypatch):
    monkeypatch.setattr(
        client,
        "_request_json",
        lambda *_args, **_kwargs: {"data": {"status": "finished"}},
    )
    with pytest.raises(client.CanonicalAlgorithmError, match="without result object"):
        client._poll("rgb", "test-task", None, timeout_seconds=1)


def test_missing_primary_artifact_fails_closed(tmp_path: Path):
    source = tmp_path / "canonical-empty"
    source.mkdir()
    with pytest.raises(client.CanonicalAlgorithmError, match="missing primary artifact"):
        client._materialize(
            {"output_dir": str(source)},
            str(tmp_path / "smart"),
            primary_candidates=("fertilizer_rgb.tif",),
        )


def test_materialize_rebases_and_aliases_primary_artifact(tmp_path: Path):
    source = tmp_path / "canonical"
    target = tmp_path / "smart"
    source.mkdir()
    primary = source / "rice_prescription_ms.tif"
    primary.write_bytes(b"TIFF_TEST_ONLY")
    result = client._materialize(
        {"output_dir": str(source), "output_file": str(primary)},
        str(target),
        primary_candidates=("rice_prescription_ms.tif",),
        primary_alias="fertilizer_rgb.tif",
    )
    assert Path(result["output_file"]).read_bytes() == b"TIFF_TEST_ONLY"
    assert Path(result["output_file"]).name == "fertilizer_rgb.tif"
    assert Path(result["output_dir"]) == target.resolve()


def test_satellite_relative_artifact_is_downloaded_locally(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(client, "_request_bytes", lambda *_args, **_kwargs: b"SAT_TIFF")
    result = client._materialize_satellite_result(
        {"prescription_url": "/_out/demo.tif", "statistics": {"unit": "kg/mu"}},
        str(tmp_path / "smart"),
    )
    assert Path(result["output_file"]).read_bytes() == b"SAT_TIFF"
    assert result["statistics"]["unit"] == "kg/mu"


def test_v1_result_normalization_selects_primary_by_type_and_role(tmp_path: Path):
    primary = tmp_path / "rx.tif"
    primary.write_bytes(b"TIFF")
    result = {"output_file": str(primary), "statistics": {"mean": 1}}
    normalized = client._attach_v1_result_contract(
        result,
        service="rgb",
        task_id="task-v1",
        identity={"source_commit": "a" * 40, "tool_version": "1.0.0", "scientific_governance": {}},
    )
    assert normalized["tool_result_envelope"]["tool_contract_version"] == "1"
    assert client.primary_prescription_artifact(normalized) == str(primary)
    artifact = normalized["artifacts"][0]
    assert (artifact["artifact_type"], artifact["role"]) == ("PRESCRIPTION_GEOTIFF", "PRIMARY_RESULT")


def test_invalidated_v1_artifact_is_not_publishable():
    result = {"tool_result_envelope": {"artifacts": [{
        "artifact_type": "PRESCRIPTION_GEOTIFF", "role": "PRIMARY_RESULT",
        "reference": "x.tif", "validity": "INVALIDATED",
    }]}}
    assert client.primary_prescription_artifact(result) is None
    assert client.resolve_primary_prescription_for_publish("legacy.tif", result) is None


def test_poll_forwards_local_cancel_to_canonical_service(monkeypatch):
    calls = []

    def response(method, url, **_kwargs):
        calls.append((method, url))
        if method == "GET":
            return {"data": {"status": "RUNNING", "progress": 20, "message": "working"}}
        return {"data": {"cancel_requested": True}}

    class LocalCancelled(RuntimeError):
        pass

    monkeypatch.setattr(client, "_request_json", response)
    with pytest.raises(LocalCancelled):
        client._poll("rgb", "task-cancel", lambda *_args: (_ for _ in ()).throw(LocalCancelled()), timeout_seconds=1)
    assert any(method == "POST" and url.endswith("/api/tasks/task-cancel/cancel") for method, url in calls)


def test_poll_preserves_v1_result_envelope_and_domain_result(monkeypatch):
    envelope = {
        "tool_contract_version": "1",
        "tool_id": "rgb_fertilization",
        "task_id": "task-v1",
        "status": "SUCCEEDED",
        "artifacts": [{
            "artifact_type": "PRESCRIPTION_GEOTIFF",
            "role": "PRIMARY_RESULT",
            "reference": "/api/artifacts/rx.tif",
            "validity": "VALID",
        }],
        "domain_result": {"statistics": {"mean": 12.0}},
    }
    monkeypatch.setattr(client, "_request_json", lambda *_args, **_kwargs: {"data": envelope})

    result = client._poll("rgb", "task-v1", None, timeout_seconds=1)

    assert result["statistics"]["mean"] == 12.0
    assert result["tool_result_envelope"]["artifacts"][0]["role"] == "PRIMARY_RESULT"


def test_poll_recovers_from_bounded_transient_dependency_failure(monkeypatch):
    attempts = []

    def response(*_args, **_kwargs):
        attempts.append(1)
        if len(attempts) < 3:
            raise client.CanonicalAlgorithmError("down", retryable=True)
        return {"data": {"status": "SUCCESS", "result": {"ok": True}}}

    monkeypatch.setenv("CANONICAL_POLL_TRANSIENT_RETRY_LIMIT", "3")
    monkeypatch.setattr(client, "_request_json", response)
    monkeypatch.setattr(client.time, "sleep", lambda _seconds: None)
    assert client._poll("rgb", "recoverable", None, timeout_seconds=1) == {"ok": True}
    assert len(attempts) == 3


def test_poll_never_retries_non_retryable_business_failure(monkeypatch):
    attempts = []

    def response(*_args, **_kwargs):
        attempts.append(1)
        raise client.CanonicalAlgorithmError("invalid input", retryable=False)

    monkeypatch.setattr(client, "_request_json", response)
    with pytest.raises(client.CanonicalAlgorithmError, match="invalid input"):
        client._poll("rgb", "invalid", None, timeout_seconds=1)
    assert len(attempts) == 1


def test_poll_transient_retry_limit_is_bounded(monkeypatch):
    attempts = []

    def response(*_args, **_kwargs):
        attempts.append(1)
        raise client.CanonicalAlgorithmError("still down", retryable=True)

    monkeypatch.setenv("CANONICAL_POLL_TRANSIENT_RETRY_LIMIT", "2")
    monkeypatch.setattr(client, "_request_json", response)
    monkeypatch.setattr(client.time, "sleep", lambda _seconds: None)
    with pytest.raises(client.CanonicalAlgorithmError, match="still down"):
        client._poll("rgb", "bounded", None, timeout_seconds=1)
    assert len(attempts) == 3


def test_attached_v1_envelope_is_json_serializable_without_a_result_cycle():
    result = {
        "statistics": {"mean": 12.0},
        "output_file": "C:/runtime/result.tif",
    }

    attached = client._attach_v1_result_contract(
        result,
        service="uav",
        task_id="task-cycle-regression",
        identity={"source_commit": "a" * 40, "tool_version": "1.0.0"},
    )

    assert attached["tool_result_envelope"]["domain_result"] is not attached
    assert attached["tool_result_envelope"]["domain_result"]["statistics"]["mean"] == 12.0
    json.dumps(attached, ensure_ascii=False)


def test_v1_resource_error_keeps_non_retryable_resource_change_semantics(monkeypatch):
    response = SimpleNamespace(
        status_code=507,
        json=lambda: {
            "tool_contract_version": "1",
            "error": {
                "category": "TEMP_STORAGE_INSUFFICIENT",
                "code": "TEMP_TASK_BUDGET_TOO_LOW",
                "message": "configured task cap is too low",
                "retryable": False,
                "retry_after_resource_change": True,
            },
        },
    )
    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def request(self, *_args, **_kwargs):
            return response

    monkeypatch.setattr(client.httpx, "Client", lambda **_kwargs: FakeClient())

    try:
        with pytest.raises(client.CanonicalAlgorithmError) as exc:
            client._request_json("POST", "http://canonical/api/tasks/t1")
    finally:
        client._close_http_clients()

    assert exc.value.category == "TEMP_STORAGE_INSUFFICIENT"
    assert exc.value.code == "TEMP_TASK_BUDGET_TOO_LOW"
    assert exc.value.retryable is False
    assert exc.value.retry_after_resource_change is True


def test_http_client_is_reused_for_same_timeout_profile(monkeypatch):
    created = []

    class FakeClient:
        def __init__(self, **_kwargs):
            created.append(self)

        def close(self):
            pass

    client._close_http_clients()
    monkeypatch.setattr(client.httpx, "Client", FakeClient)
    try:
        assert client._http_client(120.0) is client._http_client(120.0)
        assert client._http_client(900.0) is not client._http_client(120.0)
        assert len(created) == 2
    finally:
        client._close_http_clients()


def test_cultivation_identity_cache_reuses_recent_full_gate(monkeypatch):
    calls = []
    identity = {"source_commit": "accepted", "contract_fingerprint": "fingerprint"}
    client._IDENTITY_CACHE.clear()
    monkeypatch.setattr(client, "canonical_identity", lambda service: calls.append(service) or identity)

    try:
        assert client._cached_canonical_identity("cultivation") == identity
        assert client._cached_canonical_identity("cultivation") == identity
        assert calls == ["cultivation"]
    finally:
        client._IDENTITY_CACHE.clear()


def test_cultivation_lightweight_calls_have_bounded_http_timeout(monkeypatch):
    calls = []
    identity = {"source_commit": "accepted", "contract_fingerprint": "fingerprint"}
    monkeypatch.setattr(client, "_cached_canonical_identity", lambda _service: identity)
    monkeypatch.setattr(
        client,
        "_request_json",
        lambda method, url, **kwargs: calls.append((method, url, kwargs))
        or ({"data": {"task_id": "task-1"}} if method == "POST" else {"data": {"status": "RUNNING"}}),
    )

    client.cultivation_submit({"fieldId": "1"})
    client.cultivation_progress("task-1")

    assert [call[2]["read_seconds"] for call in calls] == [30.0, 30.0]


def test_legacy_result_still_uses_supplied_publish_path():
    assert client.resolve_primary_prescription_for_publish("legacy.tif", {"statistics": {}}) == "legacy.tif"
