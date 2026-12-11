"""
栽培算法 HTTP 路由（统一 main：include_router）。

挂载前缀：``/cultivation``。正式对外契约（种植方案 / Java）::

    GET  /cultivation/health
    POST /cultivation/analyze
    GET  /cultivation/progress/{task_id}
    GET  /cultivation/download/pdf|{json|summary}/{report_id}
"""
from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import Response

from common.http_response import HttpResponse
from common.logging_utils import get_logger, setup_logging
from service import cultivation_algorithm_service as cult_svc
from service.cultivation_errors import CultivationServiceError

setup_logging()
logger = get_logger(__name__)
_mod_logger = logging.getLogger(__name__)

MVP_TAG = "MVP核心接口"

router = APIRouter(prefix="/cultivation", tags=[MVP_TAG])


@router.get(
    "/health",
    summary="栽培模块健康检查",
    description="Java / 网关接入前应先调用；完整路径 GET /cultivation/health。",
)
def module_health():
    data = cult_svc.probe_health()
    if not data.get("ok"):
        raise CultivationServiceError(
            503,
            "REDIS_UNAVAILABLE",
            "栽培模块依赖不可用（任务进度存储 Redis/内存未就绪）。",
            detail=[data],
        )
    return HttpResponse.success(data=data, msg="服务正常")


@router.post(
    "/analyze",
    summary="提交栽培方案分析任务",
    description="异步启动计算与 PDF/JSON 产物，立即返回 task_id；请轮询 GET /cultivation/progress/{task_id}。",
)
def start_analyze_task(payload: dict):
    data = cult_svc.start_pdf_save_task(payload if isinstance(payload, dict) else {})
    return HttpResponse.success(data=data, msg="任务已提交")


@router.get(
    "/progress/{task_id}",
    summary="查询异步任务进度与结果",
)
def get_progress(task_id: str):
    data = cult_svc.get_progress(task_id)
    return HttpResponse.success(data=data, msg=data.get("message") or "success")


@router.get("/download/pdf/{report_id}", summary="下载 PDF 结果文件")
def download_pdf(report_id: str):
    pdf_path = cult_svc.resolve_download_pdf(report_id)
    download_name = f"prescription_{report_id}.pdf"
    return Response(
        content=pdf_path.read_bytes(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename={download_name}",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/download/json/{report_id}", summary="下载 JSON 结果文件")
def download_json(report_id: str):
    meta_path = cult_svc.resolve_download_json(report_id)
    return Response(
        content=meta_path.read_bytes(),
        media_type="application/json",
        headers={
            "Content-Disposition": f"inline; filename=prescription_{report_id}.json",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/download/summary/{report_id}", summary="下载业务摘要 JSON")
def download_summary(report_id: str):
    summary = cult_svc.load_download_summary(report_id)
    return HttpResponse.success(data=summary, msg="ok")


@router.post("/report/parent/pdf", summary="生成一次处方的一份父级汇总报告")
def parent_report_pdf(payload: dict):
    content = cult_svc.render_parent_report(payload if isinstance(payload, dict) else {})
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename=planting-plan-parent.pdf"},
    )


try:
    cult_svc.ensure_resource_dirs()
except Exception as exc:
    _mod_logger.warning("cultivation ensure_resource_dirs failed: %s", exc)
