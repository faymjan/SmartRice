"""Progress report route（轮询 progress 已在 uav_algorithm_api）。"""
from __future__ import annotations

from api.uav.response import fail, ok

import os
from typing import Any, Callable


def register_progress_routes(app: Any, deps: dict[str, Any]) -> None:
    pm_getter: Callable[[], Any] = deps.get("pm_getter", lambda: deps["progress_manager"])
    validate_report_info = deps["validate_report_info_getter"]
    output_rel = deps["output_rel_getter"]
    download_url = deps["download_url_getter"]
    output_base_getter: Callable[[], str] = deps["output_base_getter"]

    @app.get("/api/report/{task_id}")
    async def api_report(task_id: str):
        from service import uav_algorithm_service as uav_svc

        stat = pm_getter().get(task_id)
        if not stat or not stat.get("result"):
            return fail(
                404,
                "NOT_FOUND",
                "任务未完成或不存在：请确认 task_id 是否正确，并等待任务完成后再请求报告。",
            )

        result = stat.get("result") or {}
        stats = result.get("stats") or {}
        out_dir_rel = result.get("output_dir_rel") or result.get("output_dir") or ""
        out_dir_abs = os.path.realpath(os.path.join(output_base_getter(), out_dir_rel)) if out_dir_rel else ""

        try:
            rep_info = uav_svc.generate_analysis_report_from_stats(
                result=result, stats=stats, output_dir=out_dir_abs
            )
            rep_info = validate_report_info()(rep_info, context=f"task={task_id}")
            if not rep_info:
                raise ValueError("报告生成失败")
            report_abs = rep_info["report_path"]
            report_rel = output_rel()(report_abs)
            return ok(
                {
                    "report_rel": report_rel,
                    "report_url": download_url()(report_rel) if report_rel else "",
                },
                msg="报告获取成功",
            )
        except Exception as exc:
            return fail(500, "INTERNAL_ERROR", f"内部错误：{str(exc)}")
