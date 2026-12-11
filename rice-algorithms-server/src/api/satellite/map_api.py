"""GeoServer WMS publish and map-services read API（HttpResponse；只调扁平门面）。"""
from __future__ import annotations

from typing import Any

from fastapi import Query

from exception.error_code import ErrorCode
from model.vo.satellite.map import MapServicePageResult
from service.satellite_tags import MVP_TAG
from api.satellite._response import fail, ok
from service.satellite_runs_service import (
    ParamInvalid,
    list_map_services,
    publish_run_wms,
    republish_run_wms,
)

_ERROR_MAP = {
    "PERSISTENCE_UNAVAILABLE": (503, ErrorCode.STORAGE_UNAVAILABLE.code, "持久化存储未配置或不可用。"),
    "GEOSERVER_DISABLED": (503, ErrorCode.STORAGE_UNAVAILABLE.code, "GeoServer 未启用。"),
    "NOT_FOUND": (404, ErrorCode.NOT_FOUND.code, "分析任务不存在。"),
    "RUN_NOT_SUCCEEDED": (409, ErrorCode.CONFLICT.code, "任务未成功完成，无法发布 WMS。"),
    "PRIMARY_OUTPUT_MISSING": (404, ErrorCode.NOT_FOUND.code, "未找到可发布的主处方产物。"),
    "OUTPUT_FILE_MISSING": (404, ErrorCode.NOT_FOUND.code, "主处方文件路径缺失。"),
    "GEOSERVER_PUBLISH_FAILED": (502, ErrorCode.SERVER_ERROR.code, "GeoServer 发布失败（请查看服务端日志 file.geotiff 详情）。"),
    "PUBLISH_RECORD_MISSING": (500, ErrorCode.INTERNAL_ERROR.code, "发布记录写入后读取失败。"),
}


def _fail_from_code(code: str):
    spec = _ERROR_MAP.get(code, (500, ErrorCode.INTERNAL_ERROR.code, code))
    return fail(spec[0], spec[1], spec[2])


def register_map_services_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    deps = deps or {}
    mvp_tag = str(deps.get("mvp_tag") or MVP_TAG)

    @app.get(
        "/api/map-services",
        tags=[mvp_tag],
        summary="查询已发布 WMS 地图服务",
        description="分页查询 public.alg_map_publish 中 is_published=true 的记录。",
    )
    async def api_list_map_services(
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    ):
        try:
            items, total = await list_map_services(page=page, page_size=page_size)
        except ValueError as exc:
            return _fail_from_code(str(exc))
        payload = MapServicePageResult(
            items=items,
            page=page,
            pageSize=page_size,
            total=total,
        )
        return ok(payload.model_dump(by_alias=True, mode="json"), msg="WMS 服务列表获取成功")

    @app.post(
        "/api/runs/{run_id}/publish-wms",
        tags=[mvp_tag],
        summary="将分析任务主处方发布为 GeoServer WMS",
        description=(
            "读取 alg_run_output 主处方 GeoTIFF，通过 GeoServer REST 发布图层，"
            "并写入 public.alg_map_publish。"
        ),
    )
    async def api_publish_run_wms(run_id: str):
        try:
            item = await publish_run_wms(run_id)
        except ParamInvalid as exc:
            return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
        except ValueError as exc:
            return _fail_from_code(str(exc))
        return ok(item.model_dump(by_alias=True, mode="json"), msg="WMS 发布成功")

    @app.post(
        "/api/runs/{run_id}/republish-wms",
        tags=[mvp_tag],
        summary="重新发布分析任务 WMS",
        description=(
            "先取消 GeoServer 上该 run 的 WMS 图层（best-effort），"
            "清除 alg_map_publish 记录后重新 publish。"
        ),
    )
    async def api_republish_run_wms(run_id: str):
        try:
            item = await republish_run_wms(run_id)
        except ParamInvalid as exc:
            return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
        except ValueError as exc:
            return _fail_from_code(str(exc))
        return ok(item.model_dump(by_alias=True, mode="json"), msg="WMS 重新发布成功")
