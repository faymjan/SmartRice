"""UAV 扩展 HTTP 路由（api 层）。

对外入口：``api.uav_algorithm_api`` / ``main.py`` include_router。
本包：扩展路由注册与请求适配；业务在 service / dao。
"""
from __future__ import annotations

from typing import Any

from api.uav.deps import build_uav_route_deps

__all__ = ["attach_uav_extended_routes", "build_uav_route_deps"]


def attach_uav_extended_routes(app: Any, *, include_pages: bool = False, deps: dict[str, Any] | None = None) -> dict[str, Any]:
    """在已有 MVP（uav_algorithm_api）之外挂载扩展能力。

    不含：health/version/start/progress/download-zip（由 uav_algorithm_api 提供）。
    """
    from api.uav.download import register_download_routes
    from api.uav.extensions import register_extension_routes
    from api.uav.pages import register_pages_routes
    from api.uav.prescription import register_prescription_routes
    from api.uav.progress import register_progress_routes
    from api.uav.runs import register_runs_routes

    d = deps or build_uav_route_deps(app=app)
    register_prescription_routes(app, d)
    register_progress_routes(app, d)
    register_download_routes(app, d)
    register_runs_routes(app, d)
    register_extension_routes(app, d)
    if include_pages:
        register_pages_routes(app, d)
    return d
