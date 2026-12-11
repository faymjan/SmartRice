"""全量拔根：RGB HTTP analyze 触发须不存在（非 410）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_rgb_analyze_routes_removed():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.rgb_algorithm_api import router

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.post("/rgb/analyze").status_code == 404
    assert client.post("/rgb/api/start-prescription").status_code == 404


def test_analyze_symbols_removed():
    import api.rgb_algorithm_api as api

    assert not hasattr(api, "analyze")
    assert not hasattr(api, "start_prescription_legacy")
    assert not hasattr(api, "_analyze_impl")
