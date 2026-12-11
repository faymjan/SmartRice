"""UAV 扩展路由依赖装配。

对外入口仅 ``main`` → ``api.uav_algorithm_api``；本模块委托扁平门面
``uav_algorithm_service.build_route_deps``，禁止直耦 ``algorithm.uav.*``（须经扁平门面）。
"""
from __future__ import annotations

from typing import Any


def build_uav_route_deps(*, app: Any = None) -> dict[str, Any]:
    from service.uav_algorithm_service import build_route_deps

    return build_route_deps(app=app)
