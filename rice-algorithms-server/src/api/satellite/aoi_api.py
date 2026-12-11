"""AOI 预览与田块提取 API（薄层；HttpResponse）。

业务逻辑见 service.satellite_aoi_service。
"""
from __future__ import annotations

from typing import Any

from fastapi import File, Form, UploadFile
from fastapi.responses import FileResponse, Response

from common.satellite_legacy_response import parse_tagged_error as default_parse_tagged_error
from model.dto.satellite import AoiExtractDTO as AOIExtractReq
from service.satellite_aoi_service import (
    AoiServiceError,
    extract_boundary_sr,
    extract_boundary_sr_aoi,
    get_preview_cog_path,
    get_preview_jpg_path,
    get_preview_tiles_meta,
    render_preview_tile_png,
    upload_preview_sr,
)
from service.satellite_tags import EXT_TAG, INTERNAL_TAG
from config.satellite_config import PrescriptionError
from api.satellite._response import fail, ok
from service.satellite_algorithm_service import (
    create_progress_task,
    fail_progress_task,
)


def _raster_defaults():
    from utils.raster import aoi_stage_dir, cleanup_aoi_stage_dirs, render_cog_tile_png

    return cleanup_aoi_stage_dirs, aoi_stage_dir, render_cog_tile_png


def _register_aoi_preview_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    """Register AOI preview/upload/tile routes."""
    deps = deps or {}
    internal_tag = str(deps.get("internal_tag") or INTERNAL_TAG)
    logger = deps.get("logger")
    progress_manager = deps.get("progress_manager")
    default_cleanup, default_stage, default_render = _raster_defaults()
    cleanup_aoi_stage_dirs = deps.get("cleanup_aoi_stage_dirs") or default_cleanup
    aoi_stage_dir = deps.get("aoi_stage_dir") or default_stage
    parse_tagged_error = deps.get("parse_tagged_error") or default_parse_tagged_error
    render_cog_tile_png = deps.get("render_cog_tile_png") or default_render
    prescription_error_cls = deps.get("prescription_error_cls") or PrescriptionError
    if logger is None:
        import logging

        logger = logging.getLogger(__name__)

    def _new_task() -> str:
        if progress_manager is not None:
            return str(progress_manager.create_task())
        return create_progress_task()

    def _fail_task(task_id: str, message: str) -> None:
        if progress_manager is not None:
            progress_manager.fail(task_id, message)
        else:
            fail_progress_task(task_id, message)

    @app.post(
        '/api/upload-preview-sr',
        tags=[internal_tag],
        summary='上传影像并生成 AOI 预览',
        description='上传原始影像并生成轻量预览数据，供前端进行 AOI 框选。',
    )
    async def api_upload_preview_sr(image: UploadFile = File(...)):
        task_id = _new_task()
        cleanup_aoi_stage_dirs()
        try:
            data = await upload_preview_sr(image=image, task_id=task_id, deps=deps)
            return ok(data, msg='轻量预览上传成功，可开始框选 AOI。')
        except AoiServiceError as e:
            _fail_task(task_id, e.message)
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            _fail_task(task_id, msg)
            return fail(400, code, msg)
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            _fail_task(task_id, msg)
            return fail(400, code, msg)
        except Exception as e:
            logger.exception('AOI 预览上传失败: %s', e)
            _fail_task(task_id, str(e))
            return fail(500, 'INTERNAL_ERROR', f'上传失败: {e}')

    @app.get(
        '/api/aoi-preview/{file_id}',
        tags=[internal_tag],
        summary='获取 AOI 预览图片',
        description='根据 file_id 返回预览 JPEG 图片，用于地图初始展示。',
    )
    async def api_get_aoi_preview(file_id: str):
        try:
            preview_path = get_preview_jpg_path(file_id, aoi_stage_dir)
            return FileResponse(preview_path, media_type='image/jpeg')
        except AoiServiceError as e:
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)

    @app.get(
        '/api/aoi-preview-cog/{file_id}',
        tags=[internal_tag],
        summary='获取 AOI 预览 COG',
        description='返回预览阶段生成的 COG 影像，供前端直渲染模式使用。',
    )
    async def api_get_aoi_preview_cog(file_id: str):
        try:
            cog_path = get_preview_cog_path(file_id, aoi_stage_dir)
            return FileResponse(cog_path, media_type='image/tiff')
        except AoiServiceError as e:
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)

    @app.get(
        '/api/aoi-preview-tiles/{file_id}/meta',
        tags=[internal_tag],
        summary='获取 AOI 预览瓦片元数据',
        description='返回瓦片模板、边界与缩放级别，供前端初始化瓦片图层。',
    )
    async def api_get_aoi_preview_tiles_meta(file_id: str):
        try:
            data = get_preview_tiles_meta(file_id, aoi_stage_dir)
            return ok(data)
        except AoiServiceError as e:
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)

    @app.get(
        '/api/aoi-preview-tiles/{file_id}/{z}/{x}/{y}.png',
        tags=[internal_tag],
        summary='获取 AOI 预览瓦片',
        description='按 z/x/y 返回 AOI 预览 PNG 瓦片。',
    )
    async def api_get_aoi_preview_tile(file_id: str, z: int, x: int, y: int):
        try:
            png_bytes = await render_preview_tile_png(
                file_id,
                z,
                x,
                y,
                aoi_stage_dir=aoi_stage_dir,
                render_cog_tile_png=render_cog_tile_png,
            )
            return Response(content=png_bytes, media_type='image/png')
        except AoiServiceError as e:
            if e.http_status >= 500:
                logger.warning(
                    'AOI tile render failed: file_id=%s z/x/y=%s/%s/%s err=%s',
                    file_id,
                    z,
                    x,
                    y,
                    e.message,
                )
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            return fail(400, code, msg)
        except Exception as e:
            logger.warning('AOI tile render failed: file_id=%s z/x/y=%s/%s/%s err=%s', file_id, z, x, y, e)
            return fail(500, 'INTERNAL_ERROR', f'瓦片渲染失败: {e}')


def _register_aoi_extract_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    """Register AOI extraction routes."""
    deps = deps or {}
    internal_tag = str(deps.get("internal_tag") or INTERNAL_TAG)
    ext_tag = str(deps.get("ext_tag") or EXT_TAG)
    logger = deps.get("logger")
    progress_manager = deps.get("progress_manager")
    default_cleanup, _, _ = _raster_defaults()
    cleanup_aoi_stage_dirs = deps.get("cleanup_aoi_stage_dirs") or default_cleanup
    parse_tagged_error = deps.get("parse_tagged_error") or default_parse_tagged_error
    prescription_error_cls = deps.get("prescription_error_cls") or PrescriptionError
    if logger is None:
        import logging

        logger = logging.getLogger(__name__)

    def _new_task() -> str:
        if progress_manager is not None:
            return str(progress_manager.create_task())
        return create_progress_task()

    def _fail_task(task_id: str, message: str) -> None:
        if progress_manager is not None:
            progress_manager.fail(task_id, message)
        else:
            fail_progress_task(task_id, message)

    @app.post(
        '/api/extract-boundary-sr-aoi',
        tags=[internal_tag],
        summary='按 AOI 提取田块边界',
        description='基于已上传影像和 AOI，执行局部超分与边界提取，返回矢量下载信息。',
    )
    async def api_extract_boundary_sr_aoi(req: AOIExtractReq):
        task_id = _new_task()
        cleanup_aoi_stage_dirs()
        try:
            data = await extract_boundary_sr_aoi(req, task_id=task_id, deps=deps)
            fmt = str(data.get('export_format') or 'geojson').upper()
            return ok(data, msg=f'AOI 局部提取成功，已生成 {fmt} 下载链接。')
        except AoiServiceError as e:
            _fail_task(task_id, e.message)
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            logger.warning('AOI 提取参数/数据错误: %s', msg)
            _fail_task(task_id, f'处理失败: {msg}')
            return fail(400, code, f'处理失败: {msg}')
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            logger.warning('AOI 提取参数/数据错误: %s', msg)
            _fail_task(task_id, f'处理失败: {msg}')
            return fail(400, code, f'处理失败: {msg}')
        except Exception as e:
            logger.exception('AOI 提取任务失败: %s', e)
            _fail_task(task_id, f'处理失败: {e}')
            return fail(500, 'INTERNAL_ERROR', f'处理失败: {e}')

    @app.post(
        '/api/extract-boundary-sr',
        tags=[ext_tag],
        summary='超分增强并提取田块边界',
        description='上传影像后执行超分增强与边界提取，输出栅格与矢量下载地址。\n\n适用时机：需要田块矢量边界或超分中间结果时调用。\n主要入参：image、scale_factor、export_format、regularization_preset 及一组几何过滤参数。\n关键返回字段：sr_tif_url、boundary_download_url、preview_geojson_url。\n下一步：通过 /download/{rel_path} 下载结果，或结合 /api/pack-info/{task_basename} 获取打包信息。',
    )
    async def api_extract_boundary_sr(
        image: UploadFile = File(...),
        scale_factor: int = Form(4, description='超分放大的倍数'),
        export_format: str = Form('shp', description="导出格式：'shp' 或 'geojson'"),
        regularization_preset: str = Form('standard', description='规则化强度预设：conservative/standard/aggressive'),
        opening_iterations: int = Form(3, description='形态学开运算迭代次数，越大越容易切断细连接'),
        min_area_ratio: float = Form(0.01, description='按最大田块面积过滤碎斑的比例阈值'),
        max_area_ratio: float = Form(0.10, description='SAM 实例面积上限（占图像比例）'),
        compactness_min: float = Form(0.16, description='紧凑度下限，过滤细长地物'),
        elongation_max: float = Form(8.0, description='长宽比上限，过滤运河/道路类长条'),
        rectangularity_min: float = Form(0.40, description='矩形度下限，过滤碎裂不规则物体'),
        edge_texture_factor: float = Form(0.58, description='纹理边缘过滤强度系数，越小越严格'),
        veg_mask_percentile: float | None = Form(None, description='植被先验分位阈值，建议 50~70'),
        sam_veg_keep_ratio: float | None = Form(None, description='SAM与植被先验交集最小保留率，建议 0.4~0.7'),
    ):
        task_id = _new_task()
        try:
            data = await extract_boundary_sr(
                image=image,
                task_id=task_id,
                scale_factor=scale_factor,
                export_format=export_format,
                regularization_preset=regularization_preset,
                opening_iterations=opening_iterations,
                min_area_ratio=min_area_ratio,
                max_area_ratio=max_area_ratio,
                compactness_min=compactness_min,
                elongation_max=elongation_max,
                rectangularity_min=rectangularity_min,
                edge_texture_factor=edge_texture_factor,
                veg_mask_percentile=veg_mask_percentile,
                sam_veg_keep_ratio=sam_veg_keep_ratio,
                deps=deps,
            )
            fmt = str(data.get('export_format') or 'shp').upper()
            return ok(data, msg=f'超分增强与田块矢量提取成功，已生成 {fmt} 下载链接！')
        except AoiServiceError as e:
            _fail_task(task_id, e.message)
            return fail(e.http_status, e.code, e.message)
        except prescription_error_cls as e:
            code, msg = parse_tagged_error(e)
            logger.warning('提取边界超分任务参数/数据错误: %s', msg)
            _fail_task(task_id, f'处理失败: {msg}')
            return fail(400, code, f'处理失败: {msg}')
        except ValueError as e:
            code, msg = parse_tagged_error(e)
            logger.warning('提取边界超分任务参数/数据错误: %s', msg)
            _fail_task(task_id, f'处理失败: {msg}')
            return fail(400, code, f'处理失败: {msg}')
        except Exception as e:
            logger.exception('提取边界超分任务失败: %s', e)
            _fail_task(task_id, f'处理失败: {e}')
            return fail(500, 'INTERNAL_ERROR', f'处理失败: {e}')


def register_aoi_routes(app, deps):
    """Register AOI preview + extract routes."""
    _register_aoi_preview_routes(app, deps)
    _register_aoi_extract_routes(app, deps)


# 兼容旧名
register_aoi_preview_routes = _register_aoi_preview_routes
register_aoi_extract_routes = _register_aoi_extract_routes
