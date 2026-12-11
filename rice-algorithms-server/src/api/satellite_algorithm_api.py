"""
卫星算法 HTTP 路由（统一 main：include_router）。

挂载前缀：本模块 ``APIRouter(prefix="/satellite")``。

注意：核心路由须在 ``include_router`` 前注册完毕（本模块导入时完成）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI

from common.http_response import HttpResponse
from exception import BusinessException
from service import satellite_algorithm_service as sat_svc

MVP_TAG = "MVP核心接口"

router = APIRouter(prefix="/satellite", tags=[MVP_TAG])

_satellite_deps: Any = None
_core_attached = False
_module_ready = False


def _fail_business(exc: BusinessException) -> dict:
    return HttpResponse.fail(
        code=exc.http_status,
        msg=exc.msg,
        data=exc.to_response_data(),
    )


@router.get(
    "/api/progress/{task_id}",
    summary="查询任务进度",
    description="从 Redis 读取任务进度（键 satellite:progress:{task_id}）。",
)
async def get_progress(task_id: str):
    try:
        payload = sat_svc.get_progress(task_id)
        return HttpResponse.success(data=payload, msg=str(payload.get("message") or "success"))
    except BusinessException as exc:
        return _fail_business(exc)


def get_satellite_deps() -> Any:
    return _satellite_deps


def ensure_core_routes(*, deps: Any | None = None) -> Any:
    """将 rx/download/runs/map/aoi/report 挂到本 router（幂等）。"""
    global _core_attached, _satellite_deps
    if _core_attached:
        return _satellite_deps

    from api.satellite import attach_satellite_core_routes
    from service.satellite_algorithm_service import build_deps

    d = deps or build_deps(satellite_app_file=str(Path(__file__).resolve()))
    _satellite_deps = d
    attach_satellite_core_routes(router, d)
    _core_attached = True
    return d


def ensure_satellite_routes() -> APIRouter:
    """导入期/挂载前：bootstrap + 核心路由 + 任务队列（幂等）。"""
    global _module_ready
    if _module_ready:
        return router

    from bootstrap.satellite_runtime import bootstrap_satellite_runtime, setup_task_queue

    bootstrap_satellite_runtime()
    ensure_core_routes()
    setup_task_queue()
    _module_ready = True
    return router


def register_satellite_startup(app: FastAPI) -> None:
    """注册 GeoServer workspace 等 startup 钩子（非路由挂载）。"""

    @app.on_event("startup")
    async def _satellite_startup() -> None:
        deps = _satellite_deps
        if deps is None:
            return
        try:
            from client.geoserver_client import ensure_geoserver_workspace_on_startup

            await ensure_geoserver_workspace_on_startup(deps.logger)
        except Exception as exc:
            deps.logger.warning("GeoServer startup bootstrap skipped: %s", exc)
