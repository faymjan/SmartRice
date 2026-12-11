"""System / meta API routes: health, version, manifest, config, progress, report（HttpResponse）。"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, AsyncIterator

from fastapi.responses import StreamingResponse

from model.enums.error_code import ErrorCode
from service.satellite_tags import INTERNAL_TAG, MVP_TAG
from api.satellite._response import fail, ok
from service.satellite_algorithm_service import (
    build_progress_view,
    peek_progress_stat,
)
from service.satellite_report_service import ReportFailed, ReportNotReady, build_task_report


def _default_frontend_raster_parse_max_mb() -> float:
    from utils.raster import frontend_raster_parse_max_mb

    return frontend_raster_parse_max_mb()

ALGO_VERSION_INFO = {
    'id': 'satellite_fertilizer',
    'name': '卫星遥感施肥处方算法',
    'version': '0.1.0',
    'build': '2026-05-24',
    'updated_at': '2026-05-24T00:00:00',
}

ALGO_MANIFEST = {
    'id': 'satellite_fertilizer',
    'name': '卫星遥感施肥处方算法',
    'version': '0.1.0',
    'service_type': 'satellite_fertilizer',
    'capabilities': ['prescription_map', 'thematic_figure', 'async_task', 'stac_auto', 'aoi_preview'],
    'input_mode': 'json',
    'health_path': '/api/health',
    'docs_path': '/docs',
    'start_endpoint': 'POST /api/gen-rx-from-auto',
    'progress_endpoint': 'GET /api/progress/{task_id}',
    'result_endpoints': ['GET /api/report/{task_id}'],
    'download_endpoints': [
        'GET /download/{rel_path}',
        'GET /api/download-pack/{group}/{task_basename}',
    ],
    'output_files': ['prescription_rgb.tif', 'metadata.json', 'result_metadata.json'],
    'safety_notes': [
        '任务账本写入 PostgreSQL（必达）',
        '任务进度存储于 Redis（必达）',
        'STAC 场景自动检索',
    ],
}


async def _sse_event_generator(
    task_id: str,
    *,
    poll_interval_sec: float = 1.0,
) -> AsyncIterator[str]:
    last_pct = -1
    last_msg = ''
    idle_ticks = 0

    while True:
        stat = peek_progress_stat(task_id)
        if not stat:
            err = {'status': 'error', 'error': 'NOT_FOUND', 'message': '任务不存在'}
            yield f'data: {json.dumps(err, ensure_ascii=False)}\n\n'
            break

        payload = build_progress_view(stat, task_id)
        status = str(payload.get('status') or '')
        pct = int(payload.get('pct') or 0)
        msg = str(payload.get('message') or '')

        if pct != last_pct or msg != last_msg:
            yield f'data: {json.dumps(payload, ensure_ascii=False)}\n\n'
            last_pct = pct
            last_msg = msg
            idle_ticks = 0
        else:
            idle_ticks += 1
            if idle_ticks % 15 == 0:
                yield ': heartbeat\n\n'

        if status in {'finished', 'error'}:
            break

        await asyncio.sleep(poll_interval_sec)



def register_system_routes(
    app: Any,
    deps: dict[str, Any],
    *,
    include_meta: bool = True,
    include_config: bool = True,
    include_progress: bool = True,
    include_report: bool = True,
    include_sse: bool = True,
) -> None:
    """注册系统/元数据路由。统一 main 挂载时可关掉 meta/progress，避免与 HttpResponse MVP 面重复。"""
    from config.satellite_config import get_output_base, get_output_url_prefix
    from service.satellite_payload_helpers import make_payload_helpers

    mvp_tag = str(deps.get('mvp_tag') or MVP_TAG)
    internal_tag = str(deps.get('internal_tag') or INTERNAL_TAG)
    # deps 可注入自定义 progress_manager；默认走扁平门面（勿在路由直耦 infra）
    progress_manager = deps.get('progress_manager')
    logger = deps.get('logger')
    output_base_str = str(deps.get('output_base_str') or get_output_base())
    helpers = make_payload_helpers(
        output_base_str=output_base_str,
        output_url_prefix=str(deps.get('output_url_prefix') or get_output_url_prefix()),
        logger=logger or logging.getLogger(__name__),
    )
    output_rel = deps.get('output_rel') or helpers['output_rel']
    download_url = deps.get('download_url') or helpers['download_url']
    resolve_quality_trace_for_report = (
        deps.get('resolve_quality_trace_for_report') or helpers['resolve_quality_trace_for_report']
    )
    validate_report_info = deps.get('validate_report_info') or helpers['validate_report_info']
    frontend_raster_parse_max_mb = deps.get('frontend_raster_parse_max_mb') or _default_frontend_raster_parse_max_mb

    if include_meta:
        @app.get(
            '/api/health',
            tags=[mvp_tag],
            summary='服务健康检查',
            description='用于接入前联调和运行时探活，快速确认服务是否可用。\n\n适用时机：调用核心业务接口前，先检查服务状态；生产监控可周期探活。\n主要入参：无。\n关键返回字段：data.ok（true 表示服务正常）。\n下一步：服务正常后可调用 /api/gen-rx-from-auto 发起自动生成流程。',
        )
        async def api_health():
            from service.satellite_algorithm_service import probe_health_async

            data = await probe_health_async()
            if not data.get('ok'):
                return fail(503, ErrorCode.STORAGE_UNAVAILABLE.code, '存储依赖不可用（PostgreSQL 或 Redis）。')
            return ok(data, msg='服务正常')

        @app.get('/api/version', tags=[mvp_tag], summary='服务版本信息')
        async def api_version_sat():
            return ok(ALGO_VERSION_INFO, msg='ok')

        @app.get('/api/manifest', tags=[mvp_tag], summary='服务能力清单')
        async def api_manifest_sat():
            return ok(ALGO_MANIFEST, msg='ok')

    if include_config:
        @app.get(
            '/api/config',
            tags=[internal_tag],
            summary='获取前端运行配置',
            description='返回前端所需的非敏感运行时配置项。',
        )
        async def get_app_config():
            from config.application_config import get_application_config

            return {
                'amap_enabled': bool((get_application_config().satellite.amap_web_service_key or '').strip()),
                'tencent_enabled': bool(
                    os.getenv('TENCENT_MAP_KEY', '').strip()
                    or os.getenv('TENCENT_MAP_WEB_SERVICE_KEY', '').strip()
                ),
                'frontend_raster_parse_max_mb': frontend_raster_parse_max_mb(),
            }

    if include_progress:
        @app.get(
            '/api/progress/{task_id}',
            tags=[mvp_tag],
            summary='查询任务进度',
            description='查询异步任务的实时状态、阶段进度与日志信息。\n\n适用时机：调用异步任务接口并拿到 task_id 后轮询。\n主要入参：task_id（任务编号）。\n关键返回字段：data.status、data.pct、data.stages、data.result。\n下一步：当 status=finished 后调用 /api/report/{task_id} 获取报告与下载信息。',
        )
        async def api_progress(task_id: str):
            from service.satellite_algorithm_service import get_progress as sat_get_progress
            from exception import BusinessException

            if progress_manager is not None:
                stat = progress_manager.get(task_id)
                if not stat:
                    return fail(404, 'NOT_FOUND', '任务不存在，请确认 task_id')
                payload = build_progress_view(stat, task_id)
                msg = str(payload.get('message') or 'success')
                return ok(payload, msg=msg)
            try:
                payload = sat_get_progress(task_id)
            except BusinessException as exc:
                return fail(exc.http_status, getattr(exc, 'biz_code', None) or 'NOT_FOUND', exc.msg)
            return ok(payload, msg=str(payload.get('message') or 'success'))

    if include_report:
        @app.get(
            '/api/report/{task_id}',
            tags=[mvp_tag],
            summary='获取任务报告',
            description='在任务完成后生成并返回分析报告地址及关键质量追踪信息。\n\n适用时机：/api/progress/{task_id} 返回 finished 后调用。\n主要入参：task_id（任务编号）。\n关键返回字段：data.report_url（报告下载地址）、data.quality_trace（质量追踪摘要）。\n下一步：使用 /download/{rel_path} 下载报告文件，或继续下载处方相关产物。',
        )
        async def api_report(task_id: str):
            from service.satellite_algorithm_service import progress_store

            pm = progress_manager or progress_store()
            try:
                data = build_task_report(
                    task_id,
                    progress_manager=pm,
                    output_base_str=output_base_str,
                    output_rel=output_rel,
                    download_url=download_url,
                    resolve_quality_trace_for_report=resolve_quality_trace_for_report,
                    validate_report_info=validate_report_info,
                )
                return ok(data, msg='报告获取成功')
            except ReportNotReady:
                return fail(404, 'NOT_FOUND', '任务未完成或不存在：请确认 task_id 是否正确，并等待任务完成后再请求报告。')
            except ReportFailed as e:
                return fail(500, 'INTERNAL_ERROR', f'内部错误：{e.message}')

    if include_sse:
        @app.get(
            '/api/progress/{task_id}/stream',
            tags=[mvp_tag],
            summary='SSE 推送任务进度',
            description=(
                '以 Server-Sent Events 推送任务进度；事件体与 GET /api/progress/{task_id} 的 data 同构。\n\n'
                '适用时机：前端 EventSource 订阅；不可用时降级短轮询 progress API。'
            ),
        )
        async def api_progress_stream(task_id: str):
            safe_id = str(task_id or '').strip()
            if not safe_id:
                return fail(400, 'PARAM_INVALID', 'task_id 不能为空')
            if progress_manager is not None:
                stat = progress_manager.get(safe_id)
            else:
                stat = peek_progress_stat(safe_id)
            if not stat:
                return fail(404, 'NOT_FOUND', '任务不存在，请确认 task_id')

            return StreamingResponse(
                _sse_event_generator(safe_id),
                media_type='text/event-stream',
                headers={
                    'Cache-Control': 'no-cache',
                    'Connection': 'keep-alive',
                    'X-Accel-Buffering': 'no',
                },
            )
