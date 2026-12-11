"""任务分析报告编排。"""
from __future__ import annotations

import os
from typing import Any, Callable


class ReportNotReady(Exception):
    """任务未完成或结果缺失。"""


class ReportFailed(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def build_task_report(
    task_id: str,
    *,
    progress_manager: Any,
    output_base_str: str,
    output_rel: Callable[[str], str],
    download_url: Callable[[str], str],
    resolve_quality_trace_for_report: Callable[..., Any],
    validate_report_info: Callable[..., Any],
    generate_analysis_report_from_stats: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    if generate_analysis_report_from_stats is None:
        from algorithm.satellite.prescription import (
            generate_analysis_report_from_stats as _gen,
        )

        generate_analysis_report_from_stats = _gen

    stat = progress_manager.get(task_id)
    if not stat or not stat.get("result"):
        raise ReportNotReady()

    result = stat.get("result") or {}
    stats = result.get("stats") or {}
    out_dir_rel = result.get("output_dir_rel") or result.get("output_dir") or ""
    out_dir_abs = os.path.realpath(os.path.join(output_base_str, out_dir_rel)) if out_dir_rel else ""
    quality_trace = resolve_quality_trace_for_report(result, out_dir_abs)

    try:
        rep_info = generate_analysis_report_from_stats(result=result, stats=stats, output_dir=out_dir_abs)
        rep_info = validate_report_info(rep_info, context=f"task={task_id}")
        if not rep_info:
            raise ValueError("报告生成失败")
        report_abs = rep_info["report_path"]
        report_rel = output_rel(report_abs)
        report_url = download_url(report_rel) if report_rel else ""
        return {
            "report_rel": report_rel,
            "report_url": report_url,
            "report_abs": report_abs,
            "quality_trace": quality_trace,
        }
    except Exception as exc:
        raise ReportFailed(str(exc)) from exc
