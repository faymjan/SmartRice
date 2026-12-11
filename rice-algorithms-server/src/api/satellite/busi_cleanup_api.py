"""DELETE /api/busi/platform-tasks/{platform_task_id} — busi 账本 + 卫星 WMS 清理。"""
from __future__ import annotations

from typing import Any

from fastapi import Query

from exception.error_code import ErrorCode
from service.busi_platform_task_cleanup_service import (
    BusiPlatformTaskCleanupError,
    delete_platform_task,
)
from service.satellite_tags import MVP_TAG
from api.satellite._response import fail, ok


def register_busi_cleanup_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    deps = deps or {}
    mvp_tag = str(deps.get("mvp_tag") or MVP_TAG)

    @app.delete(
        "/api/busi/platform-tasks/{platform_task_id}",
        tags=[mvp_tag],
        summary="按平台任务清理 busi 运行账本与 WMS",
        description=(
            "按 platform_task_id 删除 busi_analysis_run / busi_map_publish，"
            "并 best-effort 取消发布 GeoServer（卫星 rx_ 前缀）。\n\n"
            "不删除 Java 侧共享盘 taskHome / MinIO（由 Spring 删除编排负责）。\n"
            "默认：存在 running 账本时返回 409；"
            "force=true 时强制回收（平台删除编排使用，用于脏 running 行）。"
        ),
        response_model=None,
    )
    async def api_delete_busi_platform_task(
        platform_task_id: str,
        force: bool = Query(default=False, description="强制清理脏 running 账本"),
    ):
        try:
            result = delete_platform_task(platform_task_id, force=force)
        except BusiPlatformTaskCleanupError as exc:
            if exc.code == "PARAM_INVALID":
                return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
            if exc.code == "CONFLICT":
                return fail(409, ErrorCode.CONFLICT.code, exc.message)
            if exc.code == "STORAGE_UNAVAILABLE":
                return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, exc.message)
            return fail(500, ErrorCode.INTERNAL_ERROR.code, exc.message)
        return ok(result, msg="busi 平台任务算法资源已清理")
