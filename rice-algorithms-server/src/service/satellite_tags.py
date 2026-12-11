"""卫星域 OpenAPI 路由分组标签（algorithm 层常量；service 门面再导出给 api）。"""
from __future__ import annotations

MVP_TAG = "MVP核心接口"
INTERNAL_TAG = "内部接口"
EXT_TAG = "扩展接口"

OPENAPI_TAGS = [
    {"name": MVP_TAG, "description": "第三方首批接入核心链路：健康检查、主任务、进度/结果与核心产物下载。"},
    {"name": INTERNAL_TAG, "description": "内部支撑接口：页面、预览、辅助下载与运维能力。"},
    {"name": EXT_TAG, "description": "扩展能力接口：可选业务能力，不属于首批 MVP 对接范围。"},
]
