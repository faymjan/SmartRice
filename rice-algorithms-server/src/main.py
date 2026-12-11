"""
rice-algorithms-server 唯一启动入口。

统一创建 FastAPI、加载配置、显式注册路由后 ``include_router``。
各业务模块前缀写在对应 APIRouter 内（/rgb /satellite /uav /cultivation）。
lifespan 内同时拉起 Redis commands Stream 消费线程（新栈消息入口）。

启动（仓库根目录）::

    $env:PYTHONPATH = "src"
    uvicorn main:app --host 0.0.0.0 --port 18088
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from bootstrap.gdal_proj_env import ensure_gdal_proj_env

ensure_gdal_proj_env()

# 必须在任何业务模块 import 之前加载 ApplicationConfig。
from bootstrap.application_config import ensure_application_config_loaded

ensure_application_config_loaded()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.cultivation_algorithm_api import router as cultivation_algorithm_router
from api.district_api import router as district_router
from api.rgb_algorithm_api import router as rgb_algorithm_router
from api.rgb_cog_api import router as rgb_cog_router
from api.satellite_algorithm_api import (
    ensure_satellite_routes,
    register_satellite_startup,
    router as satellite_algorithm_router,
)
from api.system_api import router as system_router
from api.uav_algorithm_api import ensure_extended_routes, router as uav_algorithm_router
from common.algorithm_commands_worker import start_commands_worker, stop_commands_worker
from common.logging_utils import setup_logging
from common.http_response import HttpResponse
from middleware import register_exception_handlers
from middleware.access_log import register_access_log_middleware
from middleware.rate_limit import register_rate_limit_middleware
from middleware.upload_limit import register_upload_limit_middleware
from settings import HOST, PORT, SERVICE_VERSION

setup_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """HTTP 服务与 commands Stream 消费同进程启停。"""
    try:
        start_commands_worker()
    except Exception as exc:
        # Redis 暂不可用时不阻断 HTTP；worker 内循环会重试
        from common.logging_utils import get_logger

        get_logger("main").warning("commands worker start failed (will not block HTTP): %s", exc)
    yield
    stop_commands_worker()


app = FastAPI(
    title="rice-algorithms-server",
    version=SERVICE_VERSION,
    description="水稻算法服务统一入口（分层：api → service → algorithm / dao）",
    lifespan=lifespan,
)

register_exception_handlers(app)
register_upload_limit_middleware(app)
# 先于 access_log 注册 → access_log 为外层，限流时可读到 request_id
register_rate_limit_middleware(app)
register_access_log_middleware(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 扩展路由须在 include_router 之前显式注册（include 会拷贝路由表）
ensure_satellite_routes()
ensure_extended_routes(include_pages=False)
register_satellite_startup(app)

app.include_router(system_router)
app.include_router(district_router)
app.include_router(rgb_algorithm_router)
app.include_router(rgb_cog_router)
app.include_router(satellite_algorithm_router)
app.include_router(uav_algorithm_router)
app.include_router(cultivation_algorithm_router)


@app.get("/")
def read_root():
    return HttpResponse.success(
        data={
            "service": "rice-algorithms-server",
            "version": SERVICE_VERSION,
            "routes": {
                "rgb": "/rgb",
                "satellite": "/satellite",
                "uav": "/uav",
                "cultivation": "/cultivation",
                "system": "/system",
                "district": "/api/district",
            },
            "messaging": {
                "commandsStream": "smart-rice:algorithm:commands",
                "commandsWorker": "embedded",
            },
        }
    )


def create_app() -> FastAPI:
    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=HOST, port=PORT, reload=False)
