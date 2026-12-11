"""全量拔根：UAV HTTP start-prescription 触发须不存在（非 410）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_uav_start_prescription_route_removed():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.uav_algorithm_api import router

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.post("/uav/api/start-prescription").status_code == 404


def test_uav_start_prescription_symbol_removed():
    import api.uav_algorithm_api as api

    assert not hasattr(api, "start_prescription")
