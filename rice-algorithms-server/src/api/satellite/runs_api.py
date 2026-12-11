"""GET /api/runs — 历史分析任务 API（薄层；HttpResponse；只调扁平门面）。"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import Query

from exception.error_code import ErrorCode
from service.satellite_tags import MVP_TAG
from api.satellite._response import fail, fail_business, ok
from service.satellite_runs_service import (
    NotFound,
    ParamInvalid,
    PersistenceUnavailable,
    delete_run,
    get_run_detail,
    get_run_progress,
    list_runs,
)

_logger = logging.getLogger(__name__)


def register_runs_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    """注册 runs 只读/删除路由（无 HTTP retry；重算走 busi Facade）。"""
    deps = deps or {}
    mvp_tag = str(deps.get("mvp_tag") or MVP_TAG)

    @app.get(
        "/api/runs",
        tags=[mvp_tag],
        summary="分页查询历史分析任务",
        description=(
            "以 public.alg_analysis_run 为主表分页查询历史任务。\n\n"
            "支持按 status、session_id、created_time 范围过滤；"
            "runId 在 JSON 中为 string（雪花 ID）。"
        ),
        response_model=None,
    )
    async def api_list_runs(
        page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
        page_size: int = Query(default=20, ge=1, le=100, alias="pageSize", description="每页条数，最大 100"),
        status: str | None = Query(default=None, description="任务状态过滤"),
        session_id: str | None = Query(default=None, alias="sessionId", description="会话 ID 过滤"),
        created_time_from: str | None = Query(
            default=None,
            alias="createdTimeFrom",
            description="创建时间下限（ISO-8601）",
        ),
        created_time_to: str | None = Query(
            default=None,
            alias="createdTimeTo",
            description="创建时间上限（ISO-8601）",
        ),
    ):
        try:
            payload = await list_runs(
                page=page,
                page_size=page_size,
                status=status,
                session_id=session_id,
                created_time_from=created_time_from,
                created_time_to=created_time_to,
            )
        except PersistenceUnavailable:
            return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, "持久化存储未配置或不可用，无法查询历史任务。")
        except ParamInvalid as exc:
            return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
        return ok(payload, msg="历史任务列表获取成功")

    @app.get(
        "/api/runs/{run_id}",
        tags=[mvp_tag],
        summary="查询分析任务详情",
        description=(
            "按 run_id（数字字符串）查询任务详情，返回 JSONB 字段及关联 outputs。\n\n"
            "runId / outputId 在 JSON 中为 string。"
        ),
        response_model=None,
    )
    async def api_get_run_detail(run_id: str):
        try:
            detail = await get_run_detail(run_id)
        except PersistenceUnavailable:
            return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, "持久化存储未配置或不可用，无法查询任务详情。")
        except ParamInvalid as exc:
            return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
        except NotFound:
            return fail(404, ErrorCode.NOT_FOUND.code, "分析任务不存在。")
        return ok(detail, msg="分析任务详情获取成功")

    @app.get(
        "/api/runs/{run_id}/progress",
        tags=[mvp_tag],
        summary="按 runId 查询任务进度",
        description=(
            "通过 alg_analysis_run.progress_external_task_id 代理 progress_manager 状态；"
            "若任务已结束且无外部 task，则根据 DB status 返回终态。"
        ),
        response_model=None,
    )
    async def api_get_run_progress(run_id: str):
        try:
            payload, msg = await get_run_progress(run_id)
        except PersistenceUnavailable:
            return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, "持久化存储未配置或不可用。")
        except ParamInvalid as exc:
            return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
        except NotFound as exc:
            detail = str(exc.args[0]) if exc.args else "分析任务不存在。"
            return fail(404, ErrorCode.NOT_FOUND.code, detail)
        return ok(payload, msg=msg)

    @app.delete(
        "/api/runs/{run_id}",
        tags=[mvp_tag],
        summary="删除分析任务",
        description=(
            "删除历史任务记录，并清理关联磁盘产物与 GeoServer WMS 图层（best-effort）。\n\n"
            "运行中任务不可删除。"
        ),
        response_model=None,
    )
    async def api_delete_run(run_id: str):
        try:
            result = await delete_run(run_id)
        except PersistenceUnavailable:
            return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, "持久化存储未配置或不可用，无法删除任务。")
        except ParamInvalid as exc:
            return fail(400, ErrorCode.PARAM_INVALID.code, exc.message)
        except LookupError:
            return fail(404, ErrorCode.NOT_FOUND.code, "分析任务不存在。")
        except ValueError as exc:
            if str(exc) == "RUNNING":
                return fail(409, ErrorCode.CONFLICT.code, "运行中的任务不可删除，请等待完成或失败后再试。")
            return fail(400, ErrorCode.PARAM_INVALID.code, str(exc))
        except RuntimeError:
            return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, "持久化存储未配置或不可用，无法删除任务。")
        return ok(result, msg="分析任务已删除")
