"""栽培域契约冒烟：健康检查 + 正式链路形状（不跑完整 PDF 计算）。"""
from __future__ import annotations

import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("ALLOW_LOCAL_TASK_STORE", "1")
    try:
        from api.cultivation_algorithm_api import router as cultivation_router
        from middleware import register_access_log_middleware, register_exception_handlers

        app = FastAPI()
        register_access_log_middleware(app)
        register_exception_handlers(app)
        app.include_router(cultivation_router)
        with TestClient(app) as c:
            yield c
    except Exception as exc:
        pytest.skip(f"cultivation app unavailable: {exc}")


def test_cultivation_health_contract(client):
    resp = client.get("/cultivation/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("code") == 200
    assert isinstance(body.get("data"), dict)
    assert body["data"].get("ok") is True
    assert body["data"].get("module") == "cultivation"


def test_cultivation_progress_missing_task_shape(client):
    resp = client.get("/cultivation/progress/__smoke_missing_task__")
    assert resp.status_code in (400, 404, 422, 503)
    body = resp.json()
    assert "code" in body and "msg" in body and "data" in body
    assert isinstance(body["code"], int)
    assert isinstance(body.get("data"), dict)
    assert "biz_code" in body["data"]


def test_cultivation_analyze_accept_shape(client):
    resp = client.post("/cultivation/analyze", json={})
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("code") == 200
    data = body["data"]
    assert isinstance(data, dict)
    task_id = data.get("task_id") or data.get("taskId")
    assert isinstance(task_id, str)
