"""行政区划查询 API（独立根级接口；代理地图厂商，避免前端暴露密钥）。"""
from __future__ import annotations

from fastapi import APIRouter, Query

from service.satellite_district_service import query_district

router = APIRouter(tags=["district"])


@router.get(
    "/api/district",
    summary="查询行政区划",
    description="服务端代理高德行政区划查询，避免前端暴露密钥。",
)
async def api_get_district(
    keywords: str = Query("中国", description="查询的行政区划名称"),
    subdistrict: int = Query(1, ge=0, le=3, description="向下返回的级数，1表示只返回下一级"),
):
    return await query_district(keywords, int(subdistrict))
