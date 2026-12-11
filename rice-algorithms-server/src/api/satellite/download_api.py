"""卫星任务打包 / 产物下载 API（薄层；HttpResponse）。"""
from __future__ import annotations

import os
from typing import Any

from fastapi import HTTPException
from fastapi.responses import FileResponse

from common.path_guard import ensure_task_output_dir
from service.satellite_download_service import (
    PackNotFound,
    PackParamInvalid,
    build_group_pack_zip,
    build_overlay_pack_zip,
    build_pack_info,
    ensure_project_all_zip,
    ensure_rasters_all_zip,
    lookup_task_download_path,
    resolve_group_pack_rels,
    resolve_manifest_rel_from_metadata,
    resolve_output_file,
    resolve_overlay_pack_rels_from_metadata,
    resolve_task_download_zip,
)
from service.satellite_tags import INTERNAL_TAG, MVP_TAG
from config.satellite_config import get_output_base, get_output_url_prefix
from api.satellite._response import fail, ok
from service.satellite_payload_helpers import make_payload_helpers


def register_download_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    deps = deps or {}
    logger = deps.get("logger")
    if logger is None:
        import logging

        logger = logging.getLogger(__name__)

    output_base_str = str(deps.get("output_base_str") or get_output_base())
    download_url = deps.get("download_url")
    if download_url is None:
        helpers = make_payload_helpers(
            output_base_str=output_base_str,
            output_url_prefix=get_output_url_prefix(),
            logger=logger,
        )
        download_url = helpers["download_url"]

    ensure_dir = deps.get("ensure_task_output_dir") or ensure_task_output_dir
    resolve_overlay = deps.get("resolve_overlay_pack_rels_from_metadata") or resolve_overlay_pack_rels_from_metadata
    resolve_manifest = deps.get("resolve_manifest_rel_from_metadata") or resolve_manifest_rel_from_metadata
    resolve_group = deps.get("resolve_group_pack_rels") or resolve_group_pack_rels
    get_dl_path = deps.get("get_task_download_path") or lookup_task_download_path
    internal_tag = str(deps.get("internal_tag") or INTERNAL_TAG)
    mvp_tag = str(deps.get("mvp_tag") or MVP_TAG)

    @app.get(
        "/download/{rel_path:path}",
        tags=[mvp_tag],
        summary="下载结果文件",
        description=(
            "按相对路径下载已生成的产物文件（如处方图、报告、压缩包）。\n\n"
            "适用时机：在结果接口返回下载路径后获取实际文件。\n"
            "主要入参：rel_path（输出目录下的相对路径，必须在系统输出目录内）。\n"
            "关键返回字段：直接返回文件流（FileResponse）。\n"
            "下一步：若任务尚未完成，请先调用 /api/progress/{task_id} 或 /api/report/{task_id} 获取可下载文件路径。"
        ),
    )
    async def download(rel_path: str):
        try:
            target = resolve_output_file(rel_path, output_base_str=output_base_str)
        except PackParamInvalid as exc:
            raise HTTPException(status_code=403, detail=exc.message) from exc
        except PackNotFound as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        return FileResponse(target)

    @app.get("/download_task/{task_id}", tags=[internal_tag], summary="扫码下载农机ZIP")
    async def download_task(task_id: str):
        if get_dl_path is None:
            return fail(503, "DOWNLOAD_UNAVAILABLE", "扫码下载服务未配置")
        try:
            zip_abs = resolve_task_download_zip(task_id, get_task_download_path=get_dl_path)
        except PackParamInvalid as exc:
            return fail(400, "PARAM_INVALID", exc.message)
        except PackNotFound as exc:
            return fail(404, "NOT_FOUND", exc.message)
        filename = os.path.basename(zip_abs)
        return FileResponse(path=zip_abs, filename=filename, media_type="application/zip")

    @app.get(
        "/api/pack-info/{task_basename}",
        tags=[internal_tag],
        summary="查询任务打包下载信息",
        description="返回任务各类 ZIP 产物的可用下载链接。",
    )
    async def api_pack_info(task_basename: str):
        try:
            data = build_pack_info(
                task_basename,
                output_base_str=output_base_str,
                ensure_task_output_dir=ensure_dir,
                download_url=download_url,
            )
        except PackParamInvalid as exc:
            return fail(400, "PARAM_INVALID", exc.message)
        return ok(data, msg="打包信息获取成功")

    @app.get(
        "/api/download-pack/prescription_with_overlay/{task_basename}",
        tags=[internal_tag],
        summary="下载处方与叠加图打包文件",
        description="下载包含处方 GeoTIFF 与叠加 PNG 的 ZIP 包。",
    )
    async def api_download_pack_prescription_with_overlay(task_basename: str):
        try:
            zip_abs, zip_name = build_overlay_pack_zip(
                task_basename,
                ensure_task_output_dir=ensure_dir,
                resolve_overlay_pack_rels_from_metadata=resolve_overlay,
                logger=logger,
            )
        except PackNotFound as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        return FileResponse(zip_abs, filename=zip_name)

    @app.get(
        "/api/download-pack/{group}/{task_basename}",
        tags=[internal_tag],
        summary="按分组下载任务打包文件",
        description="按 group 下载处方组、元数据组或农机专用组 ZIP。",
    )
    async def api_download_pack(group: str, task_basename: str):
        try:
            zip_abs, zip_name = build_group_pack_zip(
                group,
                task_basename,
                ensure_task_output_dir=ensure_dir,
                resolve_manifest_rel_from_metadata=resolve_manifest,
                resolve_group_pack_rels=resolve_group,
                logger=logger,
            )
        except PackParamInvalid as exc:
            raise HTTPException(status_code=400, detail=exc.message) from exc
        except PackNotFound as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        return FileResponse(zip_abs, filename=zip_name)

    @app.get(
        "/api/download-zip/{task_basename}",
        tags=[internal_tag],
        summary="下载任务完整打包",
        description="下载任务输出目录下的完整产物 ZIP。",
    )
    async def api_download_all_zip(task_basename: str):
        try:
            zip_abs, zip_name = ensure_project_all_zip(
                task_basename,
                ensure_task_output_dir=ensure_dir,
            )
        except PackNotFound as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        return FileResponse(zip_abs, filename=zip_name)

    @app.get(
        "/api/download-hd-zip/{task_basename}",
        tags=[internal_tag],
        summary="下载任务高清栅格打包",
        description="下载任务中的高清栅格与相关配套文件 ZIP。",
    )
    async def api_download_hd_zip(task_basename: str):
        try:
            zip_abs, zip_name = ensure_rasters_all_zip(
                task_basename,
                ensure_task_output_dir=ensure_dir,
            )
        except PackNotFound as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        return FileResponse(zip_abs, filename=zip_name)
