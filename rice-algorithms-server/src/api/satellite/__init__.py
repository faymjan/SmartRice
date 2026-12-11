"""卫星扩展 HTTP 路由（api 层）。

对外入口：``api.satellite_algorithm_api`` / ``main.py`` include_router。
本包仅提供路由注册；业务编排在 service，域实现在 algorithm。
"""
from __future__ import annotations

from typing import Any


def _runtime_slice(d: Any) -> dict[str, Any]:
    """路由共用的最小运行时切片。"""
    return {
        "mvp_tag": d.tags["mvp"],
        "internal_tag": d.tags["internal"],
        "ext_tag": d.tags["ext"],
        "logger": d.logger,
        "progress_manager": d.progress_manager,
        "input_base_str": d.input_base_str,
        "output_base_str": d.output_base_str,
        "output_url_prefix": d.output_url_prefix,
        "tmp_root_str": d.tmp_root_str,
        "base_dir": d.base_dir,
    }


def _rx_deps(d: Any) -> dict[str, Any]:
    return {
        **_runtime_slice(d),
        "dual_channel_engine": d.dual_channel_engine,
        "gen_rx_auto_req_model": d.gen_rx_auto_req_model,
    }


def _runs_deps(d: Any) -> dict[str, Any]:
    return {
        "mvp_tag": d.tags["mvp"],
    }


def attach_satellite_core_routes(app: Any, deps: Any) -> None:
    """统一 main 核心业务（不含 pages；不含 health/version/progress MVP）。"""
    from api.satellite.aoi_api import register_aoi_routes
    from api.satellite.busi_cleanup_api import register_busi_cleanup_routes
    from api.satellite.download_api import register_download_routes
    from api.satellite.map_api import register_map_services_routes
    from api.satellite.runs_api import register_runs_routes
    from api.satellite.rx_api import register_rx_routes
    from api.satellite.system_api import register_system_routes

    slice_ = _runtime_slice(deps)
    register_system_routes(
        app,
        slice_,
        include_meta=False,
        include_config=True,
        include_progress=False,
        include_report=True,
        include_sse=True,
    )
    register_aoi_routes(app, slice_)
    register_download_routes(app, slice_)
    register_rx_routes(app, _rx_deps(deps))
    register_runs_routes(app, _runs_deps(deps))
    register_busi_cleanup_routes(app, {"mvp_tag": deps.tags["mvp"]})
    register_map_services_routes(app, {"mvp_tag": deps.tags["mvp"]})
