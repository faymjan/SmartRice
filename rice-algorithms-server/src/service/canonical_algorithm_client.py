"""Thin LOCAL_ONLY client for the canonical ``rice-algorithms`` services.

This module owns protocol translation and artifact materialisation only.  It
must never implement agronomic/scientific calculations.  The canonical
services remain the single source of algorithm results.
"""
from __future__ import annotations

import os
import re
import shutil
import atexit
import threading
import time
from pathlib import Path
from typing import Any, Callable

import httpx

from service.runtime_pins import manifest_fingerprint, source_commit

CANONICAL_SOURCE_REPO = "https://github.com/faymjan/rice-algorithms"
DEFAULT_BASE_URLS = {
    "cultivation": "http://127.0.0.1:18001",
    "rgb": "http://127.0.0.1:18256",
    "uav": "http://127.0.0.1:18255",
    "satellite": "http://127.0.0.1:24255",
}

# The adapter pins both the public service contract and the audited scientific
# source commit.  Advancing either requires an explicit downstream resync.
CANONICAL_CONTRACTS: dict[str, dict[str, Any]] = {
    "cultivation": {
        "expected_source_commit": source_commit("cultivation"),
        "service_id": "cultivation_algorithm",
        "algorithm_key": "cultivation",
        "contract_version": "cultivation-service/1.0",
        "manifest_fingerprint": manifest_fingerprint("cultivation"),
        "machine_rate_unit": "NOT_APPLICABLE",
        "rate_semantics": None,
        "tool_id": "cultivation",
        "resource_class": "LIGHT",
        "tool_contract_required": False,
        "endpoints": (
            ("get", "/api/health"),
            ("get", "/api/version"),
            ("get", "/api/manifest"),
            ("post", "/api/full-plan/pdf/save"),
            ("get", "/api/progress/{task_id}"),
            ("get", "/api/download/json/{report_id}"),
            ("get", "/api/download/pdf/{report_id}"),
        ),
    },
    "rgb": {
        "expected_source_commit": source_commit("rgb"),
        "service_id": "rgb_fertilizer",
        "algorithm_key": "rgb_fertilization",
        "contract_version": "fertilizer-dose-control/1.0",
        "manifest_fingerprint": manifest_fingerprint("rgb"),
        "machine_rate_unit": "kg/mu",
        "rate_semantics": "fertilizer_product",
        "tool_id": "rgb_fertilization",
        "resource_class": "HEAVY_RASTER",
        "tool_contract_required": True,
        "endpoints": (
            ("get", "/api/health"),
            ("get", "/api/version"),
            ("get", "/api/manifest"),
            ("post", "/api/start-prescription"),
            ("get", "/api/progress/{task_id}"),
            ("get", "/api/download-zip/{task_basename}"),
            ("post", "/api/tasks/{task_id}/cancel"),
        ),
    },
    "uav": {
        "expected_source_commit": source_commit("m3m"),
        "service_id": "uav_multispectral_fertilizer",
        "algorithm_key": "multispectral_fertilization",
        "contract_version": "fertilizer-dose-control/1.0",
        "manifest_fingerprint": manifest_fingerprint("m3m"),
        "machine_rate_unit": "kg/mu",
        "rate_semantics": "fertilizer_product",
        "tool_id": "multispectral_fertilization",
        "resource_class": "HEAVY_RASTER",
        "tool_contract_required": True,
        "endpoints": (
            ("get", "/api/health"),
            ("get", "/api/version"),
            ("get", "/api/manifest"),
            ("post", "/api/start-prescription"),
            ("get", "/api/progress/{task_id}"),
            ("get", "/api/report/{task_id}"),
            ("post", "/api/tasks/{task_id}/cancel"),
        ),
    },
    "satellite": {
        "expected_source_commit": source_commit("satellite"),
        "service_id": "satellite_fertilizer",
        "algorithm_key": "satellite_fertilization",
        "contract_version": "fertilizer-dose-control/1.0",
        "manifest_fingerprint": manifest_fingerprint("satellite"),
        "machine_rate_unit": "kg/mu",
        "rate_semantics": "fertilizer_product",
        "tool_id": "satellite_fertilization",
        "resource_class": "HEAVY_RASTER",
        "tool_contract_required": True,
        "endpoints": (
            ("get", "/api/health"),
            ("get", "/api/version"),
            ("get", "/api/manifest"),
            ("post", "/api/generate-prescription-local"),
            ("post", "/api/gen-rx-from-auto"),
            ("post", "/api/tasks/{task_id}/cancel"),
        ),
    },
}

ProgressCallback = Callable[[int | None, str, int | None], None]


class CanonicalAlgorithmError(RuntimeError):
    """Canonical service request or contract failure."""

    def __init__(
        self,
        message: str,
        *,
        category: str = "INTERNAL_ERROR",
        code: str | None = None,
        retryable: bool = False,
        retry_after_resource_change: bool = False,
    ) -> None:
        super().__init__(message)
        self.category = category
        self.code = code or category
        self.retryable = retryable
        self.retry_after_resource_change = retry_after_resource_change


class CanonicalContractError(CanonicalAlgorithmError):
    """Canonical service identity, schema, unit, or result incompatibility."""


def canonical_runtime_enabled() -> bool:
    """Require canonical execution and reject every legacy/fallback selector."""
    runtime = os.getenv("SMART_RICE_ALGORITHM_RUNTIME", "canonical").strip().lower()
    if runtime not in {"", "canonical"}:
        raise CanonicalContractError(
            "legacy algorithm runtime is retired; canonical execution is required"
        )
    return True


def base_url(service: str) -> str:
    key = f"CANONICAL_{service.upper()}_URL"
    return os.getenv(key, DEFAULT_BASE_URLS[service]).strip().rstrip("/")


def _timeout(read_seconds: float = 900.0) -> httpx.Timeout:
    return httpx.Timeout(read_seconds, connect=10.0, write=read_seconds, pool=10.0)


_HTTP_CLIENTS: dict[float, httpx.Client] = {}
_HTTP_CLIENTS_LOCK = threading.Lock()
_IDENTITY_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_IDENTITY_CACHE_LOCK = threading.Lock()


def _http_client(read_seconds: float = 900.0) -> httpx.Client:
    """Return one thread-safe pooled client per timeout profile."""
    key = float(read_seconds)
    with _HTTP_CLIENTS_LOCK:
        existing = _HTTP_CLIENTS.get(key)
        if existing is not None:
            return existing
        created = httpx.Client(
            timeout=_timeout(read_seconds),
            trust_env=False,
            limits=httpx.Limits(max_connections=32, max_keepalive_connections=16, keepalive_expiry=30.0),
        )
        _HTTP_CLIENTS[key] = created
        return created


def _close_http_clients() -> None:
    with _HTTP_CLIENTS_LOCK:
        clients = list(_HTTP_CLIENTS.values())
        _HTTP_CLIENTS.clear()
    for item in clients:
        try:
            item.close()
        except Exception:
            pass


atexit.register(_close_http_clients)


def _request_json(
    method: str, url: str, *, read_seconds: float = 900.0, **kwargs: Any
) -> dict[str, Any]:
    try:
        response = _http_client(read_seconds).request(method, url, **kwargs)
    except httpx.HTTPError as exc:
        raise CanonicalAlgorithmError(
            f"canonical request failed: {type(exc).__name__}",
            category="DEPENDENCY_UNAVAILABLE",
            code="CANONICAL_TRANSPORT_ERROR",
            retryable=True,
        ) from exc
    try:
        payload = response.json()
    except ValueError as exc:
        transient_status = response.status_code in {408, 425, 429} or response.status_code >= 500
        raise CanonicalAlgorithmError(
            f"canonical returned non-JSON response: HTTP {response.status_code}",
            category="DEPENDENCY_UNAVAILABLE" if transient_status else "BAD_RESPONSE",
            code="CANONICAL_NON_JSON_RESPONSE",
            retryable=transient_status,
        ) from exc
    if not isinstance(payload, dict):
        raise CanonicalAlgorithmError("canonical response must be a JSON object")
    if response.status_code >= 400:
        error_envelope = payload.get("error") if payload.get("tool_contract_version") == "1" else None
        error_envelope = error_envelope if isinstance(error_envelope, dict) else {}
        explicit_retryable = error_envelope.get("retryable")
        transient_status = response.status_code in {408, 425, 429} or response.status_code >= 500
        message = error_envelope.get("message") or payload.get("message") or payload.get("msg") or payload.get("detail")
        raise CanonicalAlgorithmError(
            f"canonical HTTP {response.status_code}: {message or 'request failed'}",
            category=str(error_envelope.get("category") or "INTERNAL_ERROR"),
            code=str(error_envelope.get("code") or error_envelope.get("category") or "INTERNAL_ERROR"),
            retryable=bool(explicit_retryable) if explicit_retryable is not None else transient_status,
            retry_after_resource_change=bool(error_envelope.get("retry_after_resource_change")),
        )
    return payload


def _request_bytes(url: str, *, read_seconds: float = 120.0) -> bytes:
    try:
        response = _http_client(read_seconds).get(url)
        response.raise_for_status()
        return response.content
    except httpx.HTTPError as exc:
        raise CanonicalAlgorithmError("canonical artifact download failed") from exc


def canonical_identity(service: str) -> dict[str, Any]:
    canonical_runtime_enabled()
    expected = CANONICAL_CONTRACTS.get(service)
    if expected is None:
        raise CanonicalContractError(f"unsupported canonical service: {service}")
    expected_commit = expected.get("expected_source_commit")
    if not isinstance(expected_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", expected_commit):
        raise CanonicalContractError(f"canonical expected source pin missing for {service}")

    version_payload = _request_json("GET", f"{base_url(service)}/api/version")
    data = _extract_data(version_payload)
    source_repo = str(data.get("source_repo") or "")
    source_commit = str(data.get("source_commit") or "")
    if source_repo.rstrip("/") != CANONICAL_SOURCE_REPO:
        raise CanonicalContractError(f"canonical source repository mismatch for {service}")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", source_commit):
        raise CanonicalContractError(f"canonical build identity missing for {service}")
    if source_commit.lower() != expected_commit:
        raise CanonicalContractError(f"canonical source commit mismatch for {service}")
    if bool(data.get("source_worktree_dirty")):
        raise CanonicalContractError(f"canonical source worktree is dirty for {service}")
    if str(data.get("id") or data.get("algorithm_id") or "") != expected["service_id"]:
        raise CanonicalContractError(f"canonical service identity mismatch for {service}")
    runtime_instance_id = str(data.get("process_id") or "").strip()
    if service == "cultivation" and not runtime_instance_id:
        raise CanonicalContractError("canonical runtime instance identity missing for cultivation")

    health = _extract_data(
        _request_json("GET", f"{base_url(service)}/api/health")
    )
    if health.get("ok") is not True:
        raise CanonicalContractError(f"canonical health contract failed for {service}")

    manifest = _extract_data(
        _request_json("GET", f"{base_url(service)}/api/manifest")
    )
    checks = {
        "id": expected["service_id"],
        "algorithm_key": expected["algorithm_key"],
        "contract_version": expected["contract_version"],
        "manifest_contract_sha256": expected["manifest_fingerprint"],
        "machine_rate_unit": expected["machine_rate_unit"],
    }
    if expected["rate_semantics"] is not None:
        checks["rate_semantics"] = expected["rate_semantics"]
    for field, value in checks.items():
        if manifest.get(field) != value:
            raise CanonicalContractError(
                f"canonical contract mismatch for {service}: {field}"
            )
    resource = manifest.get("resource") if isinstance(manifest.get("resource"), dict) else {}
    governance = manifest.get("scientific_governance")
    if expected["tool_contract_required"]:
        for field, value in {"tool_contract_version": "1", "tool_id": expected["tool_id"]}.items():
            if manifest.get(field) != value:
                raise CanonicalContractError(f"canonical contract mismatch for {service}: {field}")
        if resource.get("resource_class") != expected["resource_class"]:
            raise CanonicalContractError(f"canonical contract mismatch for {service}: resource.resource_class")
        if not isinstance(governance, dict) or not governance.get("implementation_status"):
            raise CanonicalContractError(f"canonical contract mismatch for {service}: scientific_governance")
        execution = manifest.get("execution") if isinstance(manifest.get("execution"), dict) else {}
        routes = execution.get("canonical_routes") if isinstance(execution.get("canonical_routes"), dict) else {}
        cancel_route = routes.get("cancel") or (execution.get("legacy_routes") or {}).get("cancel")
        if execution.get("cancel_supported") is not True or not cancel_route:
            raise CanonicalContractError(f"canonical contract mismatch for {service}: execution.cancel")

    openapi = _request_json("GET", f"{base_url(service)}/openapi.json")
    paths = openapi.get("paths")
    if not isinstance(paths, dict):
        raise CanonicalContractError(f"canonical OpenAPI paths missing for {service}")
    for method, path in expected["endpoints"]:
        operation = paths.get(path)
        if not isinstance(operation, dict) or not isinstance(operation.get(method), dict):
            raise CanonicalContractError(
                f"canonical endpoint contract missing for {service}: {method.upper()} {path}"
            )
    return {
        "service": service,
        "base_url": base_url(service),
        "service_id": expected["service_id"],
        "algorithm_key": expected["algorithm_key"],
        "tool_contract_version": manifest.get("tool_contract_version"),
        "tool_version": manifest.get("tool_version"),
        "capabilities": manifest.get("capabilities") or [],
        "resource": resource,
        "scientific_governance": governance,
        "contract_version": expected["contract_version"],
        "contract_fingerprint": manifest.get("manifest_contract_sha256"),
        "machine_rate_unit": expected["machine_rate_unit"],
        "rate_semantics": expected["rate_semantics"],
        "source_repo": source_repo,
        "source_commit": source_commit,
        "service_version": data.get("version") or data.get("service_version"),
        # Build identity alone cannot detect a same-version process restart.  The
        # cultivation parent ledger persists this instance identity with every
        # accepted child so lost in-process work can be reconciled promptly.
        "runtime_instance_id": runtime_instance_id or None,
        "entrypoint": data.get("entrypoint"),
        "entrypoint_sha256": data.get("entrypoint_sha256"),
    }


def _cached_canonical_identity(service: str) -> dict[str, Any]:
    """Short cache collapses duplicate identity probes inside one bounded batch."""
    ttl_seconds = max(1.0, min(float(os.getenv("CANONICAL_IDENTITY_CACHE_TTL_SECONDS", "15")), 60.0))
    now = time.monotonic()
    with _IDENTITY_CACHE_LOCK:
        cached = _IDENTITY_CACHE.get(service)
        if cached is not None and now - cached[0] < ttl_seconds:
            return dict(cached[1])
        identity = canonical_identity(service)
        _IDENTITY_CACHE[service] = (time.monotonic(), dict(identity))
        return identity


def _remember_canonical_identity(service: str, identity: dict[str, Any]) -> None:
    with _IDENTITY_CACHE_LOCK:
        _IDENTITY_CACHE[service] = (time.monotonic(), dict(identity))


def _extract_data(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data")
    return data if isinstance(data, dict) else payload


def _task_id(payload: dict[str, Any]) -> str:
    data = _extract_data(payload)
    value = data.get("task_id") or payload.get("task_id")
    if not value:
        raise CanonicalAlgorithmError("canonical response did not include task_id")
    return str(value)


def _canonical_status(payload: dict[str, Any]) -> str:
    data = _extract_data(payload)
    value = str(data.get("status") or data.get("normalized_status") or data.get("state") or "").upper()
    return {
        "PENDING": "queued", "QUEUED": "queued", "RUNNING": "running",
        "SUCCESS": "succeeded", "SUCCEEDED": "succeeded", "FINISHED": "succeeded",
        "FAILED": "failed", "ERROR": "failed", "CANCELLED": "cancelled", "CANCELED": "cancelled",
    }.get(value, value.lower())


def cancel_task(service: str, task_id: str) -> dict[str, Any]:
    """Forward Smart Rice cancellation to the canonical V1 cancel endpoint."""
    return _request_json("POST", f"{base_url(service)}/api/tasks/{task_id}/cancel")


def _poll(
    service: str,
    task_id: str,
    callback: ProgressCallback | None,
    *,
    timeout_seconds: float = 900.0,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last_marker: tuple[str, int | None, str] | None = None
    transient_failures = 0
    try:
        transient_retry_limit = int(os.getenv("CANONICAL_POLL_TRANSIENT_RETRY_LIMIT", "30"))
    except ValueError:
        transient_retry_limit = 30
    transient_retry_limit = min(max(transient_retry_limit, 0), 120)
    try:
        transient_backoff = float(os.getenv("CANONICAL_POLL_TRANSIENT_BACKOFF_SECONDS", "1"))
    except ValueError:
        transient_backoff = 1.0
    transient_backoff = min(max(transient_backoff, 0.05), 5.0)
    while time.monotonic() < deadline:
        try:
            payload = _request_json(
                "GET",
                f"{base_url(service)}/api/progress/{task_id}",
                read_seconds=min(30.0, max(1.0, deadline - time.monotonic())),
            )
            transient_failures = 0
        except CanonicalAlgorithmError as exc:
            transient_failures += 1
            if not exc.retryable or transient_failures > transient_retry_limit:
                raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            if callback is not None:
                try:
                    callback(None, "canonical dependency temporarily unavailable; bounded retry", None)
                except Exception:
                    try:
                        cancel_task(service, task_id)
                    except CanonicalAlgorithmError:
                        pass
                    raise
            time.sleep(min(remaining, transient_backoff * min(transient_failures, 5)))
            continue
        data = _extract_data(payload)
        raw_status = _canonical_status(payload)
        pct_raw = data.get("pct", data.get("progress"))
        try:
            pct = int(pct_raw) if pct_raw is not None else None
        except (TypeError, ValueError):
            pct = None
        message = str(data.get("message") or data.get("msg") or "canonical task running")
        marker = (raw_status, pct, message)
        if callback is not None and marker != last_marker:
            try:
                callback(pct, message, None)
            except Exception:
                # The local cooperative token won; stop the real canonical task too.
                try:
                    cancel_task(service, task_id)
                except CanonicalAlgorithmError:
                    pass
                raise
        last_marker = marker
        if raw_status in {"finished", "success", "succeeded", "completed"}:
            result = data.get("domain_result") if data.get("tool_contract_version") == "1" else data.get("result")
            if not isinstance(result, dict):
                raise CanonicalAlgorithmError("canonical task finished without result object")
            if data.get("tool_contract_version") == "1":
                result = {**result, "tool_result_envelope": data}
            return result
        if raw_status == "cancelled":
            raise CanonicalAlgorithmError(
                "canonical task cancelled", category="CANCELLED", code="TASK_CANCELLED", retryable=False
            )
        if raw_status in {"error", "failed", "fail"}:
            raise CanonicalAlgorithmError(
                str(data.get("error") or message or "canonical task failed")
            )
        time.sleep(1.0)
    raise CanonicalAlgorithmError(
        f"canonical {service} task timed out after {int(timeout_seconds)}s"
    )


def _form_value(value: Any) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (list, tuple)):
        return ",".join(str(item) for item in value)
    return str(value)


def _copy_tree_contents(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        destination = target / item.name
        if item.is_dir():
            shutil.copytree(item, destination, dirs_exist_ok=True)
        elif item.is_file():
            shutil.copy2(item, destination)


def _rebase_paths(value: Any, source: Path, target: Path) -> Any:
    if isinstance(value, dict):
        return {key: _rebase_paths(item, source, target) for key, item in value.items()}
    if isinstance(value, list):
        return [_rebase_paths(item, source, target) for item in value]
    if isinstance(value, str):
        try:
            candidate = Path(value)
            if candidate.is_absolute():
                relative = candidate.resolve().relative_to(source.resolve())
                return str((target / relative).resolve())
        except (OSError, ValueError):
            pass
    return value


def _materialize(
    result: dict[str, Any],
    output_root: str,
    *,
    primary_candidates: tuple[str, ...],
    primary_alias: str | None = None,
) -> dict[str, Any]:
    target = Path(output_root).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    source_text = str(result.get("output_dir") or "").strip()
    source = Path(source_text).expanduser().resolve() if source_text else None
    if source is None or not source.is_dir():
        absolute_files: list[Path] = []

        def collect(value: Any) -> None:
            if isinstance(value, dict):
                for item in value.values():
                    collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)
            elif isinstance(value, str):
                try:
                    path = Path(value).expanduser().resolve()
                except OSError:
                    return
                if path.is_file():
                    absolute_files.append(path)

        collect(result)
        if absolute_files:
            source = absolute_files[0].parent
    if source is None or not source.is_dir():
        raise CanonicalAlgorithmError("canonical result output directory is unavailable")

    _copy_tree_contents(source, target)
    materialized = _rebase_paths(dict(result), source, target)
    materialized["output_dir"] = str(target)

    primary: Path | None = None
    for name in primary_candidates:
        candidate = target / name
        if candidate.is_file():
            primary = candidate
            break
    if primary is None:
        # Canonical services expose richer result keys and may version their
        # filenames.  Prefer referenced GeoTIFF outputs before a local scan.
        preferred_keys = {
            "output_file", "fertilizer_f_tif", "prescription_file",
            "fertilizer_tif", "execution_file",
        }

        def referenced_tifs(value: Any, key: str = "") -> list[tuple[int, Path]]:
            found: list[tuple[int, Path]] = []
            if isinstance(value, dict):
                for child_key, item in value.items():
                    found.extend(referenced_tifs(item, str(child_key)))
            elif isinstance(value, list):
                for item in value:
                    found.extend(referenced_tifs(item, key))
            elif isinstance(value, str) and value.lower().endswith((".tif", ".tiff")):
                path = Path(value).expanduser()
                if path.is_file():
                    found.append((0 if key in preferred_keys else 1, path.resolve()))
            return found

        for _, referenced in sorted(referenced_tifs(materialized), key=lambda item: item[0]):
            try:
                referenced.relative_to(target)
            except ValueError:
                continue
            primary = referenced
            break
    if primary is None:
        candidates = sorted(
            (path for path in target.rglob("*") if path.suffix.lower() in {".tif", ".tiff"}),
            key=lambda path: (
                1 if any(token in path.name.lower() for token in ("preview", "level", "index")) else 0,
                path.name.lower(),
            ),
        )
        primary = candidates[0] if candidates else None
    if primary is None:
        raise CanonicalAlgorithmError(
            f"canonical result missing primary artifact: {', '.join(primary_candidates)}"
        )
    if primary_alias:
        alias = target / primary_alias
        if primary.resolve() != alias.resolve():
            shutil.copy2(primary, alias)
        primary = alias
    materialized["fertilizer_f_tif"] = str(primary)
    materialized["output_file"] = str(primary)
    return materialized


def _attach_v1_result_contract(
    result: dict[str, Any],
    *,
    service: str,
    task_id: str | None,
    identity: dict[str, Any],
) -> dict[str, Any]:
    """Normalize V1 or legacy provider output into one internal result/artifact shape."""
    existing = result.get("tool_result_envelope")
    if isinstance(existing, dict) and existing.get("tool_contract_version") == "1":
        envelope = dict(existing)
        artifacts = [
            item for item in (envelope.get("artifacts") or [])
            if isinstance(item, dict) and str(item.get("validity") or "VALID").upper() == "VALID"
        ]
    else:
        # The result later receives this envelope.  Keeping the same mapping
        # here would create ``result -> envelope -> domain_result -> result``
        # and make progress persistence fail only after a canonical run has
        # completed.  A snapshot preserves the provider payload without a
        # cyclic object graph.
        domain_result = dict(result)
        envelope = {
            "tool_contract_version": "1",
            "tool_id": CANONICAL_CONTRACTS[service]["tool_id"],
            "task_id": task_id,
            "status": "SUCCEEDED",
            "summary": {}, "metrics": result.get("statistics") or result.get("stats") or {},
            "warnings": result.get("warnings") if isinstance(result.get("warnings"), list) else [],
            "scientific_context": identity.get("scientific_governance") or {},
            "provenance": {"algorithm_commit": identity.get("source_commit"), "tool_version": identity.get("tool_version")},
            "domain_result": domain_result,
        }
        artifacts = []
    primary = str(result.get("output_file") or result.get("fertilizer_f_tif") or "").strip()
    if primary:
        artifacts = [
            item for item in artifacts
            if not (str(item.get("artifact_type")) == "PRESCRIPTION_GEOTIFF" and str(item.get("role")) == "PRIMARY_RESULT")
        ]
        artifacts.append({
            "artifact_id": f"{service}:{task_id or 'sync'}:primary",
            "artifact_type": "PRESCRIPTION_GEOTIFF",
            "role": "PRIMARY_RESULT",
            "name": Path(primary).name,
            "mime_type": "image/tiff",
            "reference": primary,
            "validity": "VALID",
        })
    envelope["artifacts"] = artifacts
    result["tool_result_envelope"] = envelope
    result["artifacts"] = artifacts
    return result


def primary_prescription_artifact(result: dict[str, Any] | None) -> str | None:
    envelope = (result or {}).get("tool_result_envelope") if isinstance(result, dict) else None
    artifacts = envelope.get("artifacts") if isinstance(envelope, dict) else None
    for item in artifacts or []:
        if not isinstance(item, dict):
            continue
        if (
            str(item.get("artifact_type")) == "PRESCRIPTION_GEOTIFF"
            and str(item.get("role")) == "PRIMARY_RESULT"
            and str(item.get("validity") or "VALID").upper() == "VALID"
        ):
            return str(item.get("reference") or "").strip() or None
    return None


def resolve_primary_prescription_for_publish(
    supplied_path: str | None,
    result: dict[str, Any] | None,
) -> str | None:
    """Use V1 type+role when present; legacy rows retain their historical path fallback."""
    envelope = (result or {}).get("tool_result_envelope") if isinstance(result, dict) else None
    if not isinstance(envelope, dict):
        return str(supplied_path or "").strip() or None
    return primary_prescription_artifact(result)


def run_rgb(
    image_path: str,
    output_root: str,
    params: dict[str, Any],
    callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    identity = canonical_identity("rgb")
    allowed = {
        "fertilizer_type", "nitrogen_percent", "levels", "level_rates",
        "classification_mode", "Ns", "DAT", "global_min", "global_max",
        "generate_level_raster", "skip_classification", "x_mode", "pnc_scale",
        "dose_control_mode", "min_rate_kg_per_mu", "max_rate_kg_per_mu",
    }
    data = {key: _form_value(value) for key, value in params.items() if key in allowed and value is not None}
    with Path(image_path).open("rb") as handle:
        payload = _request_json(
            "POST",
            f"{base_url('rgb')}/api/start-prescription",
            files={"image": (Path(image_path).name, handle, "image/tiff")},
            data=data,
        )
    task_id = _task_id(payload)
    result = _poll("rgb", task_id, callback)
    result = _materialize(
        result,
        output_root,
        primary_candidates=("fertilizer_rgb.tif",),
    )
    result = _attach_v1_result_contract(result, service="rgb", task_id=task_id, identity=identity)
    result["canonical_execution"] = {**identity, "task_id": task_id}
    from service.scientific_validity import annotate_current_result

    annotate_current_result(result, "rgb")
    return result


def run_uav(
    image_path: str,
    output_root: str,
    params: dict[str, Any],
    callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    identity = canonical_identity("uav")
    allowed = {
        "fertilizer_type", "nitrogen_percent", "levels", "classification_mode",
        "Ns", "DAT", "band_order", "generate_level_raster", "skip_classification",
        "dose_control_mode", "min_rate_kg_per_mu", "max_rate_kg_per_mu",
    }
    data = {key: _form_value(value) for key, value in params.items() if key in allowed and value is not None}
    with Path(image_path).open("rb") as handle:
        payload = _request_json(
            "POST",
            f"{base_url('uav')}/api/start-prescription",
            files={"image": (Path(image_path).name, handle, "image/tiff")},
            data=data,
        )
    task_id = _task_id(payload)
    result = _poll("uav", task_id, callback)
    result = _materialize(
        result,
        output_root,
        primary_candidates=("rice_prescription_ms.tif", "fertilizer_rgb.tif"),
        primary_alias="fertilizer_rgb.tif",
    )
    result = _attach_v1_result_contract(result, service="uav", task_id=task_id, identity=identity)
    result["canonical_execution"] = {**identity, "task_id": task_id}
    from service.scientific_validity import annotate_current_result

    annotate_current_result(result, "uav")
    return result


def run_satellite_auto(
    payload: dict[str, Any],
    output_root: str,
    callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    identity = canonical_identity("satellite")
    allowed = {
        "aoi_geojson", "date_start", "date_end", "max_cloud_cover",
        "fertilizer_type", "nitrogen_percent", "Ns", "DAT", "R_product",
        "crop_type", "target_fertilization_date", "max_scene_age_days",
        "qualitative_cloud_threshold", "preferred_scene_id", "push_mode",
        "drone_sn", "region_code", "dose_control_mode", "min_rate_kg_per_mu",
        "max_rate_kg_per_mu",
    }
    body = {key: value for key, value in payload.items() if key in allowed and value is not None}
    if callback:
        callback(8, "canonical Sentinel-2 pipeline started", 0)
    response = _request_json(
        "POST", f"{base_url('satellite')}/api/gen-rx-from-auto", json=body
    )
    result = _materialize_satellite_result(
        _extract_data(response),
        output_root,
    )
    result = _attach_v1_result_contract(result, service="satellite", task_id=None, identity=identity)
    result["canonical_execution"] = identity
    from service.scientific_validity import annotate_current_result

    annotate_current_result(result, "satellite")
    if callback:
        callback(90, "canonical satellite result materialized", 3)
    return result


def _materialize_satellite_result(
    result: dict[str, Any], output_root: str
) -> dict[str, Any]:
    prescription_url = str(
        result.get("prescription_url")
        or result.get("prescription_download_url")
        or ""
    ).strip()
    if prescription_url.startswith("/") and not result.get("output_dir"):
        target = Path(output_root).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        primary = target / "fertilizer_rgb.tif"
        primary.write_bytes(_request_bytes(f"{base_url('satellite')}{prescription_url}"))
        materialized = dict(result)
        materialized.update(
            output_dir=str(target),
            output_file=str(primary),
            fertilizer_f_tif=str(primary),
            prescription_file=str(primary),
        )
        return materialized
    return _materialize(
        result,
        output_root,
        primary_candidates=(
            "fertilizer_rgb.tif", "dummy_fertilizer.tif",
            "rice_prescription_ms.tif", "prescription_rgb.tif", "Prescription.tif",
        ),
        primary_alias="fertilizer_rgb.tif",
    )


def run_satellite_local(
    image_path: str,
    output_root: str,
    params: dict[str, Any],
    callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Delegate a local satellite GeoTIFF to the canonical synchronous API."""
    identity = canonical_identity("satellite")
    allowed = {
        "fertilizer_type", "nitrogen_percent", "DAT", "crop_type",
        "R_product", "Ns", "region_code", "dose_control_mode",
        "min_rate_kg_per_mu", "max_rate_kg_per_mu",
    }
    data = {
        key: _form_value(value)
        for key, value in params.items()
        if key in allowed and value is not None
    }
    if callback:
        callback(22, "Canonical satellite local pipeline started", 2)
    with Path(image_path).open("rb") as handle:
        response = _request_json(
            "POST",
            f"{base_url('satellite')}/api/generate-prescription-local",
            files={"file": (Path(image_path).name, handle, "image/tiff")},
            data=data,
        )
    result = _materialize_satellite_result(_extract_data(response), output_root)
    result = _attach_v1_result_contract(result, service="satellite", task_id=None, identity=identity)
    result["canonical_execution"] = identity
    from service.scientific_validity import annotate_current_result

    annotate_current_result(result, "satellite")
    if callback:
        callback(88, "Canonical satellite local result materialized", 3)
    return result


def cultivation_health() -> dict[str, Any]:
    identity = canonical_identity("cultivation")
    _remember_canonical_identity("cultivation", identity)
    return {"ok": True, "canonical_execution": identity}


def cultivation_submit(payload: dict[str, Any]) -> dict[str, Any]:
    identity = _cached_canonical_identity("cultivation")
    response = _request_json(
        "POST", f"{base_url('cultivation')}/api/full-plan/pdf/save",
        read_seconds=30.0,
        json=payload,
    )
    data = _extract_data(response)
    data["canonical_execution"] = identity
    return data


def cultivation_progress(task_id: str) -> dict[str, Any]:
    response = _request_json(
        "GET", f"{base_url('cultivation')}/api/progress/{task_id}", read_seconds=30.0
    )
    data = _extract_data(response)
    data["canonical_execution"] = _cached_canonical_identity("cultivation")
    return data


def cultivation_download(kind: str, report_id: str) -> bytes:
    if kind not in {"pdf", "json"}:
        raise ValueError("unsupported cultivation artifact kind")
    try:
        response = _http_client(120.0).get(
            f"{base_url('cultivation')}/api/download/{kind}/{report_id}"
        )
        response.raise_for_status()
        return response.content
    except httpx.HTTPError as exc:
        raise CanonicalAlgorithmError(
            f"canonical cultivation {kind} download failed"
        ) from exc
