"""main 路由挂载冒烟（不依赖 rasterio / 重 GIS 依赖）。"""
from __future__ import annotations

from typing import Any, Iterable


def _iter_route_paths(routes: Iterable[Any], *, prefix: str = "") -> Iterable[str]:
    """兼容 FastAPI 懒展开的 _IncludedRouter 与普通 APIRoute/Mount。"""
    for route in routes:
        path = getattr(route, "path", None) or ""
        full = f"{prefix.rstrip('/')}/{path.lstrip('/')}" if path else prefix
        full = full.replace("//", "/") or "/"
        if path or prefix:
            yield full

        # FastAPI 新版 include_router 包装
        if type(route).__name__ == "_IncludedRouter":
            ctx = getattr(route, "include_context", None)
            nested_prefix = (getattr(ctx, "prefix", None) or "") if ctx is not None else ""
            combined = f"{prefix.rstrip('/')}/{nested_prefix.lstrip('/')}" if nested_prefix else prefix
            combined = combined.replace("//", "/") if combined else ""
            orig = getattr(route, "original_router", None)
            nested_routes = getattr(orig, "routes", None) if orig is not None else None
            if nested_routes:
                yield from _iter_route_paths(nested_routes, prefix=combined or "")
            continue

        nested = getattr(route, "routes", None)
        if nested:
            yield from _iter_route_paths(nested, prefix=full if path else prefix)


def test_main_import_and_mount_prefixes():
    import main

    paths = set(_iter_route_paths(main.app.routes))
    joined = " | ".join(sorted(paths))

    assert "/system/health" in paths, joined
    assert any(p == "/rgb" or p.startswith("/rgb/") for p in paths), joined
    assert any(p == "/satellite" or p.startswith("/satellite/") for p in paths), joined
    assert any(p == "/uav" or p.startswith("/uav/") for p in paths), joined
    assert any(p == "/cultivation" or p.startswith("/cultivation/") for p in paths), joined

    # 根路由应始终存在
    assert any(getattr(r, "path", None) == "/" for r in main.app.routes)

def test_http_response_and_snowflake_contract():
    from common.http_response import HttpResponse, PageInfo
    from common.snowflake_id import next_snowflake_id, next_snowflake_id_str

    ok = HttpResponse.success(data={"x": 1})
    assert ok["code"] == 200 and ok["data"]["x"] == 1
    page = HttpResponse.page_success(data=PageInfo(total=1, data=[], page_no=1, page_size=10))
    assert page["data"].total == 1

    sid = next_snowflake_id()
    assert isinstance(sid, int) and sid > 0
    assert next_snowflake_id_str().isdigit()


def test_uav_vo_parse_run_id():
    from model.vo.uav.runs import parse_run_id
    from model.vo.satellite.runs import parse_run_id as parse_sat

    assert parse_run_id("123") == 123
    assert parse_sat("456") == 456


def test_geoserver_wms_and_config_deps_import():
    from client.geoserver_client import GeoServerClient, build_raster_sld
    from config.deps import PgDBConfig, RedisDBConfig, get_pg_db, get_redis_db
    from config.geoserver_config import load_geoserver_config
    from model.geoserver_params import LegendStyleSpec, WmsPublishRequest
    from service.geoserver_publisher_service import GeoserverWmsPublisher

    assert callable(get_pg_db) and callable(get_redis_db)
    assert PgDBConfig is not None and RedisDBConfig is not None
    cfg = load_geoserver_config()
    assert cfg.workspace
    assert GeoServerClient is not None
    assert GeoserverWmsPublisher is not None
    assert LegendStyleSpec is not None
    assert WmsPublishRequest is not None
    assert callable(build_raster_sld)
