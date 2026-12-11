"""Historical run list/detail/lifecycle/map-service routes（只调扁平门面 uav_runs_service）。"""
from __future__ import annotations

from typing import Any, Callable

from fastapi import Query

from api.uav.response import fail, ok
from service import uav_runs_service as runs_svc

_WMS_ERROR_MAP = {
    "PERSISTENCE_UNAVAILABLE": (503, "PERSISTENCE_UNAVAILABLE", "持久化存储未配置或不可用。"),
    "GEOSERVER_DISABLED": (503, "GEOSERVER_DISABLED", "GeoServer 未启用。"),
    "NOT_FOUND": (404, "NOT_FOUND", "分析任务不存在。"),
    "RUN_NOT_SUCCEEDED": (409, "CONFLICT", "任务未成功完成，无法发布 WMS。"),
    "PRIMARY_OUTPUT_MISSING": (404, "NOT_FOUND", "未找到可发布的主处方产物。"),
    "OUTPUT_FILE_MISSING": (404, "NOT_FOUND", "主处方文件路径缺失。"),
    "GEOSERVER_PUBLISH_FAILED": (502, "GEOSERVER_ERROR", "GeoServer 发布失败（请查看服务端日志）。"),
    "PUBLISH_RECORD_MISSING": (500, "INTERNAL_ERROR", "发布记录写入后读取失败。"),
}


def register_runs_routes(app: Any, deps: dict[str, Any]) -> None:
    mvp_tag = deps["mvp_tag"]
    pm_getter: Callable[[], Any] = deps.get("pm_getter", lambda: deps["progress_manager"])
    input_base_getter: Callable[[], str] = deps["input_base_getter"]
    output_base_getter: Callable[[], str] = deps["output_base_getter"]
    begin_uav_persist_run = deps["begin_uav_persist_run"]
    enqueue_generate_prescription = deps["enqueue_generate_prescription"]
    run_task_generate_prescription_getter = deps["run_task_generate_prescription_getter"]
    run_task_generate_prescription_inline_getter = deps["run_task_generate_prescription_inline_getter"]

    @app.get(
        "/api/runs",
        tags=[mvp_tag],
        summary="分页查询 UAV 历史分析任务",
        description=(
            "以 public.alg_uav_analysis_run 为主表分页查询；runId 在 JSON 中为 string（雪花 ID）。"
            "支持 status、sessionId、runType、createdTime 范围过滤。"
        ),
    )
    async def api_list_uav_runs(
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
        status: str | None = Query(default=None),
        session_id: str | None = Query(default=None, alias="sessionId"),
        run_type: str | None = Query(default=None, alias="runType"),
        created_time_from: str | None = Query(default=None, alias="createdTimeFrom"),
        created_time_to: str | None = Query(default=None, alias="createdTimeTo"),
    ):
        try:
            dt_from = runs_svc.parse_optional_datetime(created_time_from, field_name="createdTimeFrom")
            dt_to = runs_svc.parse_optional_datetime(created_time_to, field_name="createdTimeTo")
            result = await runs_svc.list_runs(
                page=page,
                page_size=page_size,
                status=status,
                session_id=session_id,
                run_type=run_type,
                created_time_from=dt_from,
                created_time_to=dt_to,
            )
            return ok(result.model_dump(by_alias=True, mode="json"), msg="历史任务列表获取成功")
        except RuntimeError as exc:
            if str(exc) == "PERSISTENCE_UNAVAILABLE":
                return fail(503, "PERSISTENCE_UNAVAILABLE", "持久化存储未配置或不可用，无法查询历史任务。")
            return fail(500, "INTERNAL_ERROR", str(exc))
        except ValueError as exc:
            return fail(400, "PARAM_INVALID", str(exc))

    @app.get(
        "/api/runs/{run_id}",
        tags=[mvp_tag],
        summary="查询 UAV 分析任务详情",
        description="按 runId 查询 JSONB 字段、outputs 与 mapService（若已发布 WMS）。",
    )
    async def api_get_uav_run_detail(run_id: str):
        try:
            detail = await runs_svc.get_run_detail(run_id)
            return ok(detail, msg="分析任务详情获取成功")
        except LookupError:
            return fail(404, "NOT_FOUND", "分析任务不存在。")
        except ValueError as exc:
            return fail(400, "PARAM_INVALID", str(exc))
        except RuntimeError as exc:
            if str(exc) == "PERSISTENCE_UNAVAILABLE":
                return fail(503, "PERSISTENCE_UNAVAILABLE", "持久化存储未配置或不可用，无法查询任务详情。")
            return fail(500, "INTERNAL_ERROR", str(exc))

    @app.delete(
        "/api/runs/{run_id}",
        tags=[mvp_tag],
        summary="删除 UAV 分析任务",
        description="删除历史任务记录，并清理关联磁盘产物（best-effort）。运行中任务不可删除。",
    )
    async def api_delete_uav_run(run_id: str):
        try:
            result = await runs_svc.delete_run(run_id)
        except ValueError as exc:
            if str(exc) == "RUNNING":
                return fail(409, "RUN_IN_PROGRESS", "运行中的任务不可删除，请等待完成或失败后再试。")
            return fail(400, "PARAM_INVALID", str(exc))
        except LookupError:
            return fail(404, "NOT_FOUND", "分析任务不存在。")
        except RuntimeError as exc:
            if str(exc) == "PERSISTENCE_UNAVAILABLE":
                return fail(503, "PERSISTENCE_UNAVAILABLE", "持久化存储未配置或不可用，无法删除任务。")
            return fail(500, "INTERNAL_ERROR", str(exc))

        return ok(result, msg="分析任务已删除")

    @app.post(
        "/api/runs/{run_id}/retry",
        tags=[mvp_tag],
        summary="重试 UAV 分析任务",
        description=(
            "基于 input_snapshot 重新提交 UAV 处方任务，返回 task_id 供进度轮询。"
            "支持 succeeded / failed / cancelled 状态；运行中不可重试。"
        ),
    )
    async def api_retry_uav_run(run_id: str):
        retry_deps = {
            "pm_getter": pm_getter,
            "input_base_getter": input_base_getter,
            "output_base_getter": output_base_getter,
            "begin_persist_run": begin_uav_persist_run,
            "enqueue_prescription": lambda *, task_id, img_path, params: enqueue_generate_prescription(
                task_id=task_id,
                params=params,
                img_path=img_path,
                keep_input_file=False,
                runner=run_task_generate_prescription_getter(),
                runner_inline=run_task_generate_prescription_inline_getter(),
            ),
        }

        try:
            result = await runs_svc.retry_run(run_id, retry_deps)
        except LookupError:
            return fail(404, "NOT_FOUND", "分析任务不存在。")
        except ValueError as exc:
            code = str(exc)
            messages = {
                "RUNNING": (409, "RUN_IN_PROGRESS", "运行中的任务不可重试。"),
                "STATUS_NOT_RETRYABLE": (409, "STATUS_NOT_RETRYABLE", "当前任务状态不支持重试。"),
                "RUN_TYPE_UNSUPPORTED": (409, "RUN_TYPE_UNSUPPORTED", "该任务类型暂不支持重试。"),
                "INPUT_SNAPSHOT_MISSING": (409, "INPUT_SNAPSHOT_MISSING", "任务缺少 input_snapshot，无法重试。"),
                "INPUT_SNAPSHOT_INVALID": (409, "INPUT_SNAPSHOT_INVALID", "任务 input_snapshot 不完整，无法重试。"),
                "INPUT_FILE_MISSING": (409, "INPUT_FILE_MISSING", "原始影像文件不存在，无法重试。"),
            }
            if code in messages:
                http_status, err_code, msg = messages[code]
                return fail(http_status, err_code, msg)
            return fail(400, "PARAM_INVALID", code)
        except RuntimeError as exc:
            if str(exc) == "PERSISTENCE_UNAVAILABLE":
                return fail(503, "PERSISTENCE_UNAVAILABLE", "持久化存储未配置或不可用，无法重试任务。")
            if str(exc) == "RETRY_UNAVAILABLE":
                return fail(503, "RETRY_UNAVAILABLE", "重试服务未配置。")
            return fail(500, "INTERNAL_ERROR", str(exc))

        return ok(result, msg="重试任务已创建，正在后台分析影像...")

    @app.get(
        "/api/runs/{run_id}/map-service",
        tags=[mvp_tag],
        summary="查询 UAV 分析 WMS 地图服务",
        description="返回已发布的 GeoServer WMS 图层信息（P0：prescription_map）。run_id 为雪花 ID 字符串。",
    )
    async def api_uav_run_map_service(run_id: str):
        try:
            item = await runs_svc.get_map_service_for_run(run_id)
            if item is None:
                return fail(404, "NOT_FOUND", "地图服务未发布或不存在。")
            return ok(item.model_dump(by_alias=True, mode="json"), msg="ok")
        except ValueError as exc:
            code = str(exc)
            if code == "PERSISTENCE_UNAVAILABLE":
                return fail(503, "PERSISTENCE_UNAVAILABLE", "持久化存储未配置或不可用。")
            return fail(400, "PARAM_INVALID", str(exc))

    @app.post(
        "/api/runs/{run_id}/republish-wms",
        tags=[mvp_tag],
        summary="重新发布 UAV 分析 WMS",
        description="先取消 GeoServer 图层，清除 alg_uav_map_publish 记录后重新 publish。",
    )
    async def api_republish_uav_run_wms(run_id: str):
        try:
            item = await runs_svc.republish_run_wms(run_id)
            return ok(item.model_dump(by_alias=True, mode="json"), msg="WMS 重新发布成功")
        except ValueError as exc:
            # 兼容旧 fail(spec[1], spec[2], spec[0]) 的错序：统一为 (http, code, msg)
            spec = _WMS_ERROR_MAP.get(str(exc), (500, "INTERNAL_ERROR", str(exc)))
            return fail(spec[0], spec[1], spec[2])
