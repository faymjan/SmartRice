"""
RGB 算法 HTTP 路由（APIRouter）。

挂载前缀：``/rgb``。正式对外契约（处方 / Java RGB Impl）::

    GET    /rgb/health
    GET    /rgb/progress/{task_id}
    GET    /rgb/download/{rel_path}
    GET    /rgb/runs/{run_id}/download/zip
    GET    /rgb/download-zip/{task_basename}
    GET    /rgb/runs/{run_id}/map-services
    GET    /rgb/packages/zip
    POST   /rgb/packages/zip/regenerate
    POST   /rgb/extent
    DELETE /rgb/runs/{run_id}

真算仅经 Java busi Facade → Redis commands；不再提供 HTTP analyze 触发。
薄层：校验入参、调 service、统一 HttpResponse；不直接访问 PG/Redis。
"""
from __future__ import annotations

import mimetypes

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from algorithm.rgb_lib.exceptions import AppError
from common.http_response import HttpResponse
from common.http_status_enum import HttpStatusEnum
from exception import BusinessException
from exception.error_code import ErrorCode
from service import rgb_algorithm_service as rgb_svc

MVP_TAG = "MVP核心接口"

router = APIRouter(prefix="/rgb", tags=[MVP_TAG])


def _fail_business(exc: BusinessException) -> dict:
    return HttpResponse.fail(
        code=exc.http_status,
        msg=exc.msg,
        data=exc.to_response_data(),
    )


def _fail_app_error(exc: AppError) -> dict:
    status = int(getattr(exc, "status_code", None) or getattr(exc, "http_status", None) or 400)
    code = getattr(exc, "code", None)
    biz = getattr(code, "code", None) if code is not None else ErrorCode.INTERNAL_ERROR.code
    msg = str(getattr(exc, "message", None) or exc)
    return HttpResponse.fail(
        code=status,
        msg=msg,
        data={"biz_code": str(biz)},
    )


@router.get(
    "/health",
    summary="RGB 模块健康检查",
    description="Java / 网关接入前应先调用；完整路径 GET /rgb/health。依赖 PostgreSQL 账本与进度存储（spring.cache.type）。",
)
def module_health():
    data = rgb_svc.probe_health()
    if not data.get("ok"):
        raise BusinessException.of(
            ErrorCode.STORAGE_UNAVAILABLE,
            "RGB 模块依赖不可用（PostgreSQL 或进度存储未就绪）。",
            http_status=HttpStatusEnum.SERVICE_UNAVAILABLE.code,
            data=data,
        )
    return HttpResponse.success(data=data, msg="服务正常")


async def _progress_impl(task_id: str):
    try:
        payload = rgb_svc.get_progress(task_id)
        msg = str(payload.get("message") or "success")
        return HttpResponse.success(data=payload, msg=msg)
    except BusinessException as exc:
        return _fail_business(exc)
    except AppError as exc:
        return _fail_app_error(exc)


@router.get(
    "/progress/{task_id}",
    summary="查询任务进度与结果",
    description="按 task_id 从进度存储查询 status/progress/message/stages/result/error。",
)
async def get_progress(task_id: str):
    return await _progress_impl(task_id)


@router.get(
    "/api/progress/{task_id}",
    summary="[兼容] 查询任务进度",
    description="已弃用：请改用 GET /rgb/progress/{task_id}。",
    deprecated=True,
)
async def get_progress_legacy(task_id: str):
    return await _progress_impl(task_id)


async def _download_file_impl(rel_path: str):
    try:
        path = rgb_svc.resolve_download_file(rel_path)
        media_type, _ = mimetypes.guess_type(path.name)
        return FileResponse(
            path=str(path),
            filename=path.name,
            media_type=media_type or "application/octet-stream",
        )
    except BusinessException as exc:
        return _fail_business(exc)
    except AppError as exc:
        return _fail_app_error(exc)


@router.get(
    "/download/{rel_path:path}",
    summary="下载 RGB 产出文件",
    description="按 OUTPUT 根目录相对路径下载单文件（防目录穿越）。Java 回退拉 TIF/ZIP/预览时使用。",
)
async def download_file(rel_path: str):
    return await _download_file_impl(rel_path)


async def _download_zip_impl(task_basename: str):
    try:
        zip_path = rgb_svc.resolve_download_zip_path(task_basename)
        return FileResponse(path=str(zip_path), filename=zip_path.name)
    except BusinessException as exc:
        return _fail_business(exc)
    except AppError as exc:
        return _fail_app_error(exc)


async def _download_zip_by_run_impl(run_id: str):
    """按 run_id 打包：目录解析与打包规则全在算法侧。"""
    try:
        zip_path = rgb_svc.resolve_download_zip_by_run_id(run_id)
        return FileResponse(path=str(zip_path), filename=zip_path.name)
    except BusinessException as exc:
        return _fail_business(exc)
    except AppError as exc:
        return _fail_app_error(exc)


@router.get(
    "/runs/{run_id}/download/zip",
    summary="按 run 下载 ZIP 结果包",
    description=(
        "根据 run_id 从账本解析输出目录并打包。"
        "平台侧只需传 runId，无需知道 task_dir / 文件命名规则。"
    ),
)
async def download_zip_by_run(run_id: str):
    return await _download_zip_by_run_impl(run_id)


@router.get(
    "/download-zip/{task_basename}",
    summary="下载任务 ZIP 结果包",
    description="根据任务目录名打包下载（兼容旧路径）。推荐改用 GET /rgb/runs/{run_id}/download/zip。",
)
async def download_zip(task_basename: str):
    return await _download_zip_impl(task_basename)


@router.get(
    "/api/download-zip/{task_basename}",
    summary="[兼容] 下载任务 ZIP",
    description="已弃用：请改用 GET /rgb/download-zip/{task_basename}。",
    deprecated=True,
)
async def download_zip_legacy(task_basename: str):
    return await _download_zip_impl(task_basename)


async def _map_services_by_run_impl(run_id: str):
    try:
        data = rgb_svc.get_map_services_by_run(run_id)
        return HttpResponse.success(data=data, msg="success")
    except BusinessException as exc:
        return _fail_business(exc)
    except AppError as exc:
        return _fail_app_error(exc)


@router.get(
    "/runs/{run_id}/map-services",
    summary="按 run 查询已发布 WMS 图层列表",
    description=(
        "从 PostgreSQL 账本读取该 run 的全部已发布 mapServices（含处方/专题层）。"
        "不依赖进度缓存；Java 在进度过期后补齐多层 artifactManifest 时使用。"
    ),
)
async def get_map_services_by_run(run_id: str):
    return await _map_services_by_run_impl(run_id)


@router.get(
    "/packages/zip",
    summary="查询 ZIP 产物包状态",
    description="按 prescription_task_id 查询异步 ZIP 打包/上传状态（供联调与 Java 对照）。",
)
async def get_zip_package_status(prescription_task_id: str):
    try:
        from service.rgb_zip_package_service import get_zip_package_status as _get

        data = _get(prescription_task_id=prescription_task_id)
        return HttpResponse.success(data=data, msg="success")
    except ValueError as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.BAD_REQUEST.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.PARAM_INVALID.code},
        )
    except BusinessException as exc:
        return _fail_business(exc)
    except Exception as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.INTERNAL_ERROR.code},
        )


@router.post(
    "/extent",
    summary="探测 GeoTIFF 空间范围",
    description=(
        "按 object_key（MinIO）或 local_path 读取 GeoTIFF 元数据，返回 WGS84 "
        "latLonBbox=[west,south,east,north]。供 Java 上传完成 / 详情补齐调用。"
    ),
)
async def probe_geotiff_extent(request: Request):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        from service.rgb_extent_service import probe_geotiff_extent as _probe

        data = _probe(
            object_key=body.get("object_key") or body.get("objectKey"),
            bucket=body.get("bucket") or body.get("image_bucket") or body.get("imageBucket"),
            local_path=body.get("local_path") or body.get("localPath"),
        )
        return HttpResponse.success(data=data, msg="success")
    except (ValueError, FileNotFoundError, LookupError) as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.BAD_REQUEST.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.PARAM_INVALID.code},
        )
    except BusinessException as exc:
        return _fail_business(exc)
    except Exception as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.INTERNAL_ERROR.code},
        )


@router.post(
    "/packages/zip/regenerate",
    summary="重建 ZIP 产物包",
    description="运维手动触发：重新打包并上传 MinIO（覆盖同 object_key）。",
)
async def regenerate_zip_package(request: Request):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        from service.rgb_zip_package_service import regenerate_zip_package as _regen

        data = _regen(
            prescription_task_id=body.get("prescription_task_id") or body.get("prescriptionTaskId"),
            run_id=body.get("run_id") or body.get("runId"),
        )
        return HttpResponse.success(data=data, msg="ZIP 重建任务已入队")
    except (ValueError, LookupError) as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.BAD_REQUEST.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.PARAM_INVALID.code},
        )
    except BusinessException as exc:
        return _fail_business(exc)
    except Exception as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.INTERNAL_ERROR.code},
        )


async def _delete_run_impl(run_id: str):
    try:
        data = rgb_svc.delete_run(run_id)
        return HttpResponse.success(data=data, msg="分析任务已删除")
    except BusinessException as exc:
        return _fail_business(exc)
    except AppError as exc:
        return _fail_app_error(exc)
    except Exception as exc:
        return HttpResponse.fail(
            code=HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
            msg=str(exc),
            data={"biz_code": ErrorCode.INTERNAL_ERROR.code},
        )


@router.delete(
    "/runs/{run_id}",
    summary="删除分析任务",
    description=(
        "删除 RGB 历史任务账本，并清理关联磁盘产物、进度缓存与 GeoServer WMS（best-effort）。"
        "运行中任务不可删除。"
    ),
)
async def delete_run(run_id: str):
    return await _delete_run_impl(run_id)


@router.delete(
    "/api/runs/{run_id}",
    summary="[兼容] 删除分析任务",
    description="已弃用：请改用 DELETE /rgb/runs/{run_id}。",
    deprecated=True,
)
async def delete_run_legacy(run_id: str):
    return await _delete_run_impl(run_id)
