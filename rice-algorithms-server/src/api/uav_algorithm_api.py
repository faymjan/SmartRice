"""
UAV 算法 HTTP 路由（APIRouter）。

挂载前缀：本模块 ``APIRouter(prefix="/uav")``（须与 Spring rice-algorithms 派生路径一致）。

结构（接口测试导航）：
- 本文件保留 progress / download-zip（运维/调试）；**真算触发已迁至 Redis 消息化**
- main 显式调用 ``ensure_extended_routes`` → ``api.uav``
- 域实现：``algorithm/uav/``（非独立 uvicorn）
- 探活/版本：根级 ``/system/*``
"""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import FileResponse
from starlette.responses import Response

from common.http_response import HttpResponse
from exception import BusinessException
from service import uav_algorithm_service as uav_svc

MVP_TAG = "MVP核心接口"

router = APIRouter(prefix="/uav", tags=[MVP_TAG])

_extended_attached = False


def ensure_extended_routes(*, include_pages: bool = False) -> None:
    """挂载 multifiles/path/report/pack/runs/extensions（及可选 pages）。须由 main 显式调用。"""
    global _extended_attached
    if _extended_attached:
        return
    from api.uav import attach_uav_extended_routes

    attach_uav_extended_routes(router, include_pages=include_pages)
    _extended_attached = True


def _fail_business(exc: BusinessException) -> dict:
    return HttpResponse.fail(
        code=exc.http_status,
        msg=exc.msg,
        data=exc.to_response_data(),
    )


@router.get(
    "/api/progress/{task_id}",
    summary="查询任务进度与结果",
    description="按 task_id 查询 status/progress/message/stages/result/error。",
)
async def get_progress(task_id: str, include_extensions: int = 0):
    try:
        payload = uav_svc.get_progress(task_id, include_extensions=bool(int(include_extensions or 0)))
        msg = str(payload.get("message") or "success")
        return HttpResponse.success(data=payload, msg=msg)
    except BusinessException as exc:
        return _fail_business(exc)


@router.get(
    "/api/download-zip/{task_basename:path}",
    summary="下载任务 ZIP 结果包",
    description="根据任务目录名下载整次结果 ZIP。对接方请优先使用进度接口 result.download.download_url。",
)
async def download_zip(task_basename: str):
    try:
        zip_path = uav_svc.resolve_download_zip_path(task_basename)
        return FileResponse(path=str(zip_path), filename=zip_path.name)
    except BusinessException as exc:
        return _fail_business(exc)


@router.get("/.well-known/appspecific/com.chrome.devtools.json")
async def chrome_devtools_probe():
    return Response(status_code=204)
