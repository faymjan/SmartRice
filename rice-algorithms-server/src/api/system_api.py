"""根级系统路由：liveness、readiness 与可审计源码身份。"""
from __future__ import annotations

import asyncio
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from common.http_response import HttpResponse
from settings import SERVICE_VERSION

router = APIRouter(prefix="/system", tags=["system"])

_ADAPTER_SOURCE_SCOPE = (
    "rice-algorithms-server",
    "SMART_RICE_START_LOCAL_SECURE.ps1",
    "start-adapter.cmd",
    "scripts/local-secret-store.ps1",
    "scripts/source-identity-scope.ps1",
    "scripts/canonical-runtime-pins.ps1",
    "scripts/canonical-local-runtime-contract.psd1",
    "scripts/ensure-adapter-local.ps1",
    "scripts/start-adapter-local-secure.ps1",
    "scripts/adapter-health-probe.ps1",
    "scripts/adapter-local-runtime-contract.psd1",
    "scripts/ensure-adapter-local-venv.ps1",
)


@router.get("/health")
def check_health():
    """向后兼容的轻量 liveness；不得访问任何下游。"""
    return HttpResponse.success(data={"ok": True}, msg="服务已启动")


@router.get("/live")
def check_liveness():
    return HttpResponse.success(
        data={"ok": True, "status": "ALIVE", "service_id": "rice-algorithms-server"},
        msg="服务存活",
    )


def _source_identity() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[3]
    configured_commit = os.getenv("SMART_RICE_SOURCE_COMMIT", "").strip().lower()
    configured_dirty = os.getenv("SMART_RICE_SOURCE_DIRTY", "").strip().lower()
    configured_global_dirty = os.getenv("SMART_RICE_SOURCE_GLOBAL_DIRTY", "").strip().lower()
    configured_scope = os.getenv("SMART_RICE_SOURCE_SCOPE", "").strip()
    commit = configured_commit if re.fullmatch(r"[0-9a-f]{40}", configured_commit) else ""
    dirty: bool | None = None
    if configured_dirty in {"true", "false"}:
        dirty = configured_dirty == "true"
    global_dirty: bool | None = None
    if configured_global_dirty in {"true", "false"}:
        global_dirty = configured_global_dirty == "true"
    if not commit:
        try:
            commit = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
                timeout=2,
            ).stdout.strip().lower()
            if not re.fullmatch(r"[0-9a-f]{40}", commit):
                commit = ""
        except Exception:
            commit = ""
    if dirty is None:
        try:
            dirty = bool(
                subprocess.run(
                    [
                        "git", "-C", str(root), "status", "--porcelain=v1",
                        "--untracked-files=all", "--", *_ADAPTER_SOURCE_SCOPE,
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=2,
                ).stdout.strip()
            )
        except Exception:
            dirty = None
    if global_dirty is None:
        try:
            global_dirty = bool(
                subprocess.run(
                    ["git", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=all"],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=2,
                ).stdout.strip()
            )
        except Exception:
            global_dirty = None
    return {
        "service_id": "rice-algorithms-server",
        "source_commit": commit or None,
        "source_worktree_dirty": dirty,
        "source_global_worktree_dirty": global_dirty,
        "source_identity_scope": configured_scope or ",".join(_ADAPTER_SOURCE_SCOPE),
        "entrypoint": "rice-algorithms-server/src/main.py",
        "version": SERVICE_VERSION,
    }


@router.get("/identity")
def check_identity():
    identity = _source_identity()
    ok = bool(identity["source_commit"]) and identity["source_worktree_dirty"] is False
    return JSONResponse(
        status_code=200 if ok else 503,
        content=HttpResponse.success(
            data={"ok": ok, **identity},
            code=200 if ok else 503,
            msg="源码身份已验证" if ok else "源码身份不可验证",
        ),
    )


def _probe_local_dependencies() -> dict[str, dict[str, Any]]:
    from config.deps import get_pg_db_config, get_redis_db_config

    checks: dict[str, dict[str, Any]] = {}
    try:
        checks["postgres"] = {
            "ok": bool(get_pg_db_config().ping(recreate_on_failure=True)),
            "error_class": None,
        }
    except Exception:
        checks["postgres"] = {"ok": False, "error_class": "DEPENDENCY_UNAVAILABLE"}
    try:
        checks["redis"] = {
            "ok": bool(get_redis_db_config().ping()),
            "error_class": None,
        }
    except Exception:
        checks["redis"] = {"ok": False, "error_class": "DEPENDENCY_UNAVAILABLE"}
    return checks


def _enabled(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _probe_required_task_queues() -> dict[str, dict[str, Any]]:
    """Fail readiness when production requires Redis but a long-task queue has no worker."""
    if not _enabled(os.getenv("REQUIRE_REDIS_QUEUE")):
        return {}
    queue_modes = {
        "uav_queue": ("USE_UAV_RQ", "uav_rx"),
        "satellite_queue": ("USE_SATELLITE_RQ", "smart_crop"),
        "rgb_zip_queue": ("USE_RGB_ZIP_RQ", "rgb_zip"),
    }
    checks: dict[str, dict[str, Any]] = {}
    disabled = [name for name, (flag, _) in queue_modes.items() if not _enabled(os.getenv(flag))]
    for name in disabled:
        checks[name] = {"ok": False, "error_class": "QUEUE_MODE_MISCONFIGURED", "workers": 0}
    try:
        from redis import Redis
        from rq import Worker
        from config.application_config import get_application_config

        url = get_application_config().redis_url()
        if not url:
            raise RuntimeError("Redis URL missing")
        conn = Redis.from_url(url, socket_connect_timeout=3, socket_timeout=5, decode_responses=False)
        conn.ping()
        workers = Worker.all(connection=conn)
        for name, (flag, queue_name) in queue_modes.items():
            if name in checks:
                continue
            count = 0
            for worker in workers:
                names: list[str] = []
                if hasattr(worker, "queue_names"):
                    try:
                        names = list(worker.queue_names() or [])
                    except Exception:
                        names = []
                if not names and getattr(worker, "queues", None):
                    names = [queue.name for queue in worker.queues]
                if queue_name in names:
                    count += 1
            checks[name] = {
                "ok": count > 0,
                "error_class": None if count > 0 else "QUEUE_WORKER_UNAVAILABLE",
                "workers": count,
                "queue": queue_name,
            }
    except Exception:
        for name in queue_modes:
            checks.setdefault(name, {"ok": False, "error_class": "QUEUE_DEPENDENCY_UNAVAILABLE", "workers": 0})
    return checks


def _probe_canonical(service: str) -> tuple[str, dict[str, Any]]:
    from service.canonical_algorithm_client import _cached_canonical_identity

    try:
        identity = _cached_canonical_identity(service)
        return service, {
            "ok": True,
            "source_commit": identity.get("source_commit"),
            "contract_fingerprint": identity.get("contract_fingerprint"),
            "error_class": None,
        }
    except Exception as exc:
        name = type(exc).__name__
        error_class = "IDENTITY_MISMATCH" if "Contract" in name else "DEPENDENCY_UNAVAILABLE"
        return service, {"ok": False, "error_class": error_class}


@router.get("/ready")
async def check_readiness():
    """有界并发验证持久化依赖及全部已启用 Canonical 身份。"""
    local_task = asyncio.to_thread(_probe_local_dependencies)
    canonical_tasks = [
        asyncio.to_thread(_probe_canonical, service)
        for service in ("cultivation", "rgb", "uav", "satellite")
    ]
    local, *canonical = await asyncio.gather(local_task, *canonical_tasks)
    checks = dict(local)
    checks.update(await asyncio.to_thread(_probe_required_task_queues))
    checks.update(dict(canonical))
    ok = all(bool(item.get("ok")) for item in checks.values())
    return JSONResponse(
        status_code=200 if ok else 503,
        content=HttpResponse.success(
            data={"ok": ok, "status": "READY" if ok else "NOT_READY", "checks": checks},
            code=200 if ok else 503,
            msg="服务就绪" if ok else "服务尚未就绪",
        ),
    )


@router.get("/version")
def check_version():
    return HttpResponse.success(
        data={"service": "rice-algorithms-server", "version": SERVICE_VERSION},
        msg="ok",
    )
