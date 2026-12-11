"""全量拔根：旧 HTTP 触发路由须不存在（非 410 空壳）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_gen_rx_routes_not_registered():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.satellite.rx_api import register_rx_routes

    app = FastAPI()
    register_rx_routes(app)
    client = TestClient(app)
    assert client.post("/api/gen-rx-from-auto", json={}).status_code == 404
    assert client.post("/api/gen-rx-from-upload", data={}).status_code == 404


def test_satellite_runs_retry_route_not_registered():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.satellite.runs_api import register_runs_routes

    app = FastAPI()
    register_runs_routes(app)
    client = TestClient(app)
    assert client.post("/api/runs/1/retry").status_code == 404


def test_http_only_submit_symbols_removed():
    """不 import satellite_rx_service（会拉 geopandas）；源码级断言已删除。"""
    src = (SRC / "service" / "satellite_rx_service.py").read_text(encoding="utf-8")
    assert "async def submit_gen_rx_from_auto_async" not in src
    assert "async def run_gen_rx_from_auto" not in src
    assert "async def gen_rx_from_upload" not in src
    assert "async def _begin_auto_run_ledger" not in src
    assert "def should_write_legacy_alg_ledger" not in (
        (SRC / "service" / "satellite_busi_finalize.py").read_text(encoding="utf-8")
    )


def test_should_write_legacy_helper_removed():
    import service.satellite_busi_finalize as fin

    assert not hasattr(fin, "should_write_legacy_alg_ledger")


def test_resolve_wms_requires_platform_task_id():
    from service.satellite_busi_finalize import resolve_auto_rx_wms_publisher

    kind, fn = resolve_auto_rx_wms_publisher("2090")
    assert kind == "busi"
    assert fn == "publish_busi_satellite_wms"
    try:
        resolve_auto_rx_wms_publisher(None)
        assert False, "expected ValueError"
    except ValueError:
        pass
