"""卫星历史任务查询编排。"""
from __future__ import annotations

from common.logging_utils import get_logger

logger = get_logger(__name__)

from datetime import datetime
from typing import Any

from model.enums.common import RunStatus
from model.vo.satellite.runs import (
    RunPageResult,
    parse_run_id,
    row_to_run_detail,
    row_to_run_summary,
)
from dao import satellite_analysis_run_dao as run_dao
from dao import satellite_map_publish_dao as map_publish_dao
from dao import satellite_run_output_dao as output_dao
from config.deps import is_pg_available, open_isolated_session, open_session

_VALID_STATUSES = frozenset(m.code for m in RunStatus)


class PersistenceUnavailable(Exception):
    """PostgreSQL 不可用。"""


class ParamInvalid(Exception):
    """入参非法。"""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFound(Exception):
    """资源不存在。"""


def _parse_optional_datetime(value: str | None, *, field_name: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    normalized = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ParamInvalid(f"{field_name} must be ISO-8601 datetime") from exc


def require_pg() -> None:
    if not is_pg_available():
        raise PersistenceUnavailable()


async def list_runs(
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    session_id: str | None = None,
    created_time_from: str | None = None,
    created_time_to: str | None = None,
) -> dict[str, Any]:
    """列表查询。入参经 ``RunsListQuery`` 规范化；对外仍返回兼容 ``RunPageResult``。"""
    from model.dto.runs_page import RunsListQuery

    require_pg()
    dt_from = _parse_optional_datetime(created_time_from, field_name="createdTimeFrom")
    dt_to = _parse_optional_datetime(created_time_to, field_name="createdTimeTo")
    query = RunsListQuery.from_http(
        page=page,
        page_size=page_size,
        status=status,
        session_id=session_id,
        created_time_from=dt_from,
        created_time_to=dt_to,
    )
    status_filter = str(query.status or "").strip().lower() or None
    if status_filter and status_filter not in _VALID_STATUSES:
        raise ParamInvalid(f'status 无效，允许值：{", ".join(sorted(_VALID_STATUSES))}。')

    async with open_session() as session:
        if session is None:
            raise PersistenceUnavailable()
        entities, total = await run_dao.list_runs(
            session,
            page=query.page_no,
            page_size=query.page_size,
            status=status_filter,
            session_id=(query.session_id or "").strip() or None,
            created_time_from=query.created_time_from,
            created_time_to=query.created_time_to,
        )
        rows = [e.to_row_dict() for e in entities]

    items = [row_to_run_summary(row) for row in rows]
    payload = RunPageResult(
        items=items,
        page=query.page_no,
        pageSize=query.page_size,
        total=total,
    )
    return payload.model_dump(by_alias=True, mode="json")


async def get_run_detail(run_id: str) -> dict[str, Any]:
    require_pg()
    try:
        run_id_int = parse_run_id(run_id)
    except ValueError as exc:
        raise ParamInvalid("run_id 必须为十进制数字字符串。") from exc

    async with open_session() as session:
        if session is None:
            raise PersistenceUnavailable()
        entity = await run_dao.get_by_id(session, run_id=run_id_int)
        if entity is None:
            raise NotFound()
        row = entity.to_row_dict()
        outputs = await output_dao.list_by_run_id(session, run_id=run_id_int)
        map_publish = await map_publish_dao.get_published_by_run_id(session, run_id=run_id_int)

    detail = row_to_run_detail(row, outputs=outputs, map_publish=map_publish)
    return detail.model_dump(by_alias=True, mode="json")


async def get_run_progress(run_id: str) -> tuple[dict[str, Any], str]:
    """返回 (payload, msg)。进度存储经门面内部解析，路由勿直耦 infra。"""
    from service.satellite_progress_store import progress_manager
    from service.satellite_algorithm_service import build_progress_payload

    require_pg()
    try:
        run_id_int = parse_run_id(run_id)
    except ValueError as exc:
        raise ParamInvalid("run_id 必须为十进制数字字符串。") from exc

    async with open_session() as session:
        if session is None:
            raise PersistenceUnavailable()
        entity = await run_dao.get_by_id(session, run_id=run_id_int)
        if entity is None:
            raise NotFound()
        row = entity.to_row_dict()

    task_id = str(row.get("progress_external_task_id") or "").strip()
    db_status = str(row.get("status") or "").strip().lower()

    if task_id:
        stat = progress_manager.get(task_id)
        if stat:
            payload = build_progress_payload(stat, task_id)
            payload["runId"] = str(run_id)
            return payload, "任务进度获取成功"

    if db_status == "succeeded":
        result_snapshot = row.get("result_snapshot") if isinstance(row.get("result_snapshot"), dict) else {}
        return (
            {
                "runId": str(run_id),
                "task_id": task_id or None,
                "status": "finished",
                "normalized_status": "finished",
                "pct": 100,
                "progress": 100,
                "message": "任务已完成",
                "msg": "任务已完成",
                "result": result_snapshot,
            },
            "任务已完成",
        )

    if db_status == "failed":
        error_summary = row.get("error_summary") if isinstance(row.get("error_summary"), dict) else {}
        return (
            {
                "runId": str(run_id),
                "task_id": task_id or None,
                "status": "error",
                "normalized_status": "error",
                "pct": 0,
                "message": str(error_summary.get("message") or "任务失败"),
                "error": error_summary,
            },
            "任务失败",
        )

    if db_status == "running":
        return (
            {
                "runId": str(run_id),
                "task_id": task_id or None,
                "status": "running",
                "normalized_status": "running",
                "pct": 0,
                "message": "任务运行中（进度 task 不可用或已过期）",
            },
            "任务运行中",
        )

    raise NotFound("无法解析任务进度状态。")


# ---------------------------------------------------------------------------
# 生命周期 / WMS（路由只依赖本门面，勿直耦 persistence / RunLifecycle / WmsPublish）
# ---------------------------------------------------------------------------


async def delete_run(run_id: str) -> dict[str, Any]:
    require_pg()
    try:
        parse_run_id(run_id)
    except ValueError as exc:
        raise ParamInvalid("run_id 必须为十进制数字字符串。") from exc

    return await RunLifecycleService().delete_run(run_id)



async def list_map_services(*, page: int, page_size: int) -> tuple[list[Any], int]:

    return await WmsPublishService().list_map_services(page=page, page_size=page_size)


async def publish_run_wms(run_id: str) -> Any:
    try:
        parse_run_id(run_id)
    except ValueError as exc:
        raise ParamInvalid("run_id 必须为十进制数字字符串。") from exc

    return await WmsPublishService().publish_run_wms(run_id)


async def republish_run_wms(run_id: str) -> Any:
    try:
        parse_run_id(run_id)
    except ValueError as exc:
        raise ParamInvalid("run_id 必须为十进制数字字符串。") from exc

    return await WmsPublishService().republish_run_wms(run_id)


import logging
import os
from typing import Any

from config.satellite_config import get_output_base, get_tmp_root


def collect_run_file_paths(
    *,
    run_row: dict[str, Any],
    outputs: list[dict[str, Any]],
    output_base: str | None = None,
) -> set[str]:
    """Collect absolute file paths associated with a run."""
    base = os.path.realpath(str(output_base or get_output_base()))
    paths: set[str] = set()

    for out in outputs:
        for key in ('file_path_abs', 'cog_path_abs'):
            text = str(out.get(key) or '').strip()
            if text:
                paths.add(os.path.realpath(text))

    outputs_index = run_row.get('outputs_index')
    if isinstance(outputs_index, list):
        for item in outputs_index:
            if not isinstance(item, dict):
                continue
            rel = str(item.get('path_rel') or '').strip().lstrip('/\\')
            if rel:
                paths.add(os.path.realpath(os.path.join(base, rel.replace('/', os.sep))))

    result_snapshot = run_row.get('result_snapshot')
    if isinstance(result_snapshot, dict):
        for key in ('prescription_file', 'prescription_zip_file'):
            rel = str(result_snapshot.get(key) or '').strip().lstrip('/\\')
            if rel:
                paths.add(os.path.realpath(os.path.join(base, rel.replace('/', os.sep))))

    return {p for p in paths if p and os.path.isfile(p)}


def delete_run_files(
    paths: set[str],
    *,
    output_base: str | None = None,
    tmp_root: str | None = None,
) -> dict[str, Any]:
    """Delete files only under configured output/tmp roots."""
    allowed_roots = [
        os.path.realpath(str(output_base or get_output_base())),
        os.path.realpath(str(tmp_root or get_tmp_root())),
    ]
    deleted: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []

    for path in sorted(paths):
        real_path = os.path.realpath(path)
        if not _is_under_roots(real_path, allowed_roots):
            skipped.append(real_path)
            logger.warning('[RUN_DELETE] skip path outside whitelist: %s', real_path)
            continue
        try:
            os.remove(real_path)
            deleted.append(real_path)
            _try_remove_empty_parent(real_path, allowed_roots)
        except OSError as exc:
            errors.append(f'{real_path}: {exc}')
            logger.warning('[RUN_DELETE] failed to delete file %s: %s', real_path, exc)

    return {'deleted': deleted, 'skipped': skipped, 'errors': errors}


def _is_under_roots(path: str, roots: list[str]) -> bool:
    for root in roots:
        root_norm = os.path.realpath(root)
        if path == root_norm or path.startswith(root_norm + os.sep):
            return True
    return False


def _try_remove_empty_parent(file_path: str, allowed_roots: list[str]) -> None:
    parent = os.path.dirname(file_path)
    for _ in range(3):
        if not parent or not _is_under_roots(parent, allowed_roots):
            return
        try:
            os.rmdir(parent)
        except OSError:
            return
        parent = os.path.dirname(parent)


from typing import Any

from model.geoserver_params import LegendStyleSpec, LegendZone

DEFAULT_LEGEND_CONFIG: dict[str, Any] = {
    'kind': 'dose_threshold',
    'base_product_kg_mu': 15.0,
    'thresholds': {'low_max': 9.5, 'normal_max': 14.5},
    'zones': [
        {'id': 1, 'name': 'low', 'label': '较好区', 'color': '#2ecc71'},
        {'id': 2, 'name': 'normal', 'label': '适中区', 'color': '#f1c40f'},
        {'id': 3, 'name': 'high', 'label': '偏弱区', 'color': '#e74c3c'},
    ],
}


def resolve_legend_config_from_run(run_row: dict[str, Any]) -> dict[str, Any]:
    snapshot = run_row.get('result_snapshot') or {}
    raw = snapshot.get('legend_config')
    if isinstance(raw, dict) and raw:
        return raw
    mode = str(snapshot.get('mode') or 'quantitative').strip().lower()
    fallback = dict(DEFAULT_LEGEND_CONFIG)
    if mode == 'qualitative':
        fallback['kind'] = 'zone_id'
    return fallback


def legend_style_spec_from_satellite_legend(
    legend_config: dict[str, Any],
    *,
    style_name: str,
) -> LegendStyleSpec:
    cfg = legend_config if isinstance(legend_config, dict) else {}
    kind = str(cfg.get('kind') or DEFAULT_LEGEND_CONFIG['kind']).strip().lower()
    thresholds_raw = cfg.get('thresholds') if isinstance(cfg.get('thresholds'), dict) else {}
    zones_raw = cfg.get('zones') if isinstance(cfg.get('zones'), list) else DEFAULT_LEGEND_CONFIG['zones']

    zones: list[LegendZone] = []
    for idx, item in enumerate(zones_raw):
        if not isinstance(item, dict):
            continue
        zones.append(
            LegendZone(
                id=int(item.get('id') or (idx + 1)),
                name=str(item.get('name') or ''),
                label=str(item.get('label') or item.get('name') or f'zone_{idx + 1}'),
                color=str(item.get('color') or '#95a5a6'),
            )
        )
    if not zones:
        zones = [
            LegendZone(id=int(z['id']), name=str(z['name']), label=str(z['label']), color=str(z['color']))
            for z in DEFAULT_LEGEND_CONFIG['zones']
        ]

    thresholds = {
        'low_max': float(thresholds_raw.get('low_max', DEFAULT_LEGEND_CONFIG['thresholds']['low_max'])),
        'normal_max': float(thresholds_raw.get('normal_max', DEFAULT_LEGEND_CONFIG['thresholds']['normal_max'])),
    }
    base = cfg.get('base_product_kg_mu')
    base_product = float(base) if base is not None else float(DEFAULT_LEGEND_CONFIG['base_product_kg_mu'])

    return LegendStyleSpec(
        kind='zone_id' if kind == 'zone_id' else 'dose_threshold',
        style_name=style_name,
        zones=tuple(zones),
        thresholds=thresholds,
        base_product_kg_mu=base_product,
    )


def legend_style_spec_for_run(run_row: dict[str, Any], *, publish_id: str | int) -> LegendStyleSpec:
    legend_config = resolve_legend_config_from_run(run_row)
    return legend_style_spec_from_satellite_legend(
        legend_config,
        style_name=f'rx_style_{publish_id}',
    )


import asyncio
import logging
import os
from collections.abc import AsyncIterator, Callable
from typing import Any

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from dao import satellite_analysis_run_dao as run_dao
from dao import satellite_map_publish_dao as map_publish_dao
from dao import satellite_run_output_dao as output_dao
from client.geoserver_client import GeoServerError
from config.geoserver_config import load_geoserver_config
from model.geoserver_params import WmsPublishRequest
from service.geoserver_publisher_service import GeoserverWmsPublisher, NAME_PREFIX_SATELLITE
from common.snowflake_id import next_snowflake_id
from model.vo.satellite.map import MapServiceItem, row_to_map_service
from model.vo.satellite.runs import parse_run_id

SessionProvider = Callable[[], AsyncIterator[AsyncSession | None]]


def is_auto_publish_wms_enabled() -> bool:
    config = load_geoserver_config()
    return bool(config.enabled and config.auto_publish)


async def auto_publish_run_wms(
    run_id: int | str,
    *,
    session_provider: SessionProvider | None = None,
) -> dict[str, Any] | None:
    """Best-effort WMS publish after analysis success (async, main event loop)."""
    if not is_auto_publish_wms_enabled():
        logger.debug('[WMS] auto publish disabled run_id=%s', run_id)
        return None
    if not is_pg_available():
        logger.warning('[WMS] auto publish skipped: PG unavailable run_id=%s', run_id)
        return None

    provider = session_provider or open_session
    try:
        logger.info('[WMS] auto publish start run_id=%s', run_id)
        service = WmsPublishService(session_provider=provider)
        item = await service.publish_run_wms(str(run_id))
        payload = item.model_dump(by_alias=True, mode='json')
        logger.info(
            '[WMS] auto publish succeeded run_id=%s layer=%s',
            run_id,
            payload.get('layerName') or payload.get('wmsGetmapLayers'),
        )
        return payload
    except ValueError as exc:
        logger.warning('[WMS] auto publish failed run_id=%s: %s', run_id, exc)
        return None
    except Exception as exc:
        logger.exception('[WMS] auto publish error run_id=%s: %s', run_id, exc)
        return None


def auto_publish_run_wms_sync(run_id: int | str) -> dict[str, Any] | None:
    """Best-effort WMS publish from worker threads (fresh PG engine per asyncio.run)."""
    if not is_auto_publish_wms_enabled():
        logger.debug('[WMS] auto publish disabled run_id=%s', run_id)
        return None
    if not is_pg_available():
        logger.warning('[WMS] auto publish skipped: PG unavailable run_id=%s', run_id)
        return None

    try:
        return asyncio.run(auto_publish_run_wms(run_id, session_provider=open_isolated_session))
    except RuntimeError as exc:
        if _is_running_event_loop_error(exc):
            logger.error(
                '[WMS] auto_publish_run_wms_sync refused inside running loop run_id=%s; use await auto_publish_run_wms()',
                run_id,
            )
            return None
        raise


def _is_running_event_loop_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return 'asyncio.run' in msg or 'running event loop' in msg or 'different loop' in msg


def attach_map_service_to_response(response_data: dict[str, Any], map_service: dict[str, Any] | None) -> None:
    if not map_service:
        return
    response_data['map_service'] = map_service
    response_data['mapService'] = map_service
    if map_service.get('wmsUrl'):
        response_data['wmsUrl'] = map_service['wmsUrl']
    if map_service.get('wmsGetmapLayers'):
        response_data['wmsLayer'] = map_service['wmsGetmapLayers']


class WmsPublishService:
    def __init__(self, session_provider: SessionProvider | None = None) -> None:
        self._session_provider = session_provider or open_session
        self._publisher = GeoserverWmsPublisher()

    async def publish_run_wms(self, run_id_text: str) -> MapServiceItem:
        config = load_geoserver_config()
        if not config.enabled:
            raise ValueError('GEOSERVER_DISABLED')
        if not is_pg_available():
            raise ValueError('PERSISTENCE_UNAVAILABLE')

        run_id = parse_run_id(run_id_text)

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')

            entity = await run_dao.get_by_id(session, run_id=run_id)
            if entity is None:
                raise ValueError('NOT_FOUND')
            run_row = entity.to_row_dict()
            if str(run_row.get('status') or '').lower() != 'succeeded':
                raise ValueError('RUN_NOT_SUCCEEDED')

            outputs = await output_dao.list_by_run_id(session, run_id=run_id)
            primary = _pick_primary_output(outputs)
            if primary is None:
                raise ValueError('PRIMARY_OUTPUT_MISSING')

            existing = await map_publish_dao.get_by_run_and_output(
                session,
                run_id=run_id,
                primary_output_id=int(primary['output_id']),
            )
            if existing and existing.get('is_published'):
                return row_to_map_service(existing)

            publish_id = int(existing['publish_id']) if existing else next_snowflake_id()
            primary_output_id = int(primary['output_id'])
            file_path = str(primary.get('file_path_abs') or primary.get('cog_path_abs') or '').strip()
            if not file_path:
                raise ValueError('OUTPUT_FILE_MISSING')
            need_insert = existing is None
            legend = legend_style_spec_for_run(run_row, publish_id=run_id)

        if need_insert:
            async with self._session_provider() as session:
                if session is None:
                    raise ValueError('PERSISTENCE_UNAVAILABLE')
                async with session.begin():
                    await map_publish_dao.insert_pending(
                        session,
                        publish_id=publish_id,
                        run_id=run_id,
                        primary_output_id=primary_output_id,
                    )

        publish_request = WmsPublishRequest(
            publish_id=str(run_id),
            file_path=file_path,
            legend=legend,
            name_prefix=NAME_PREFIX_SATELLITE,
            layer_title=f'Satellite RX rx_{run_id}',
        )
        try:
            publish_result = await run_in_threadpool(
                self._publisher.publish,
                publish_request,
            )
        except GeoServerError as exc:
            await self._mark_failed(publish_id, str(exc), getattr(exc, 'detail', None))
            logger.error('[WMS] geoserver publish failed run_id=%s: %s detail=%s', run_id, exc, exc.detail)
            raise ValueError('GEOSERVER_PUBLISH_FAILED') from exc
        except Exception as exc:
            await self._mark_failed(publish_id, str(exc), None)
            raise

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            async with session.begin():
                await map_publish_dao.mark_succeeded(
                    session,
                    publish_id=publish_id,
                    geoserver=publish_result.geoserver,
                    publish_state=publish_result.publish_state,
                )
            row = await map_publish_dao.get_by_run_and_output(
                session,
                run_id=run_id,
                primary_output_id=primary_output_id,
            )
        if row is None:
            raise ValueError('PUBLISH_RECORD_MISSING')
        return row_to_map_service(row)

    async def republish_run_wms(self, run_id_text: str) -> MapServiceItem:
        """Unpublish GeoServer layer, clear publish records, then publish again."""
        config = load_geoserver_config()
        if not config.enabled:
            raise ValueError('GEOSERVER_DISABLED')
        if not is_pg_available():
            raise ValueError('PERSISTENCE_UNAVAILABLE')

        run_id = parse_run_id(run_id_text)

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            entity = await run_dao.get_by_id(session, run_id=run_id)
            if entity is None:
                raise ValueError('NOT_FOUND')
            run_row = entity.to_row_dict()
            if str(run_row.get('status') or '').lower() != 'succeeded':
                raise ValueError('RUN_NOT_SUCCEEDED')

        logger.info('[WMS] republish start run_id=%s', run_id)
        try:
            await run_in_threadpool(
                self._publisher.unpublish_run,
                run_id,
                name_prefix=NAME_PREFIX_SATELLITE,
            )
        except GeoServerError as exc:
            logger.warning('[WMS] republish unpublish geoserver failed run_id=%s: %s', run_id, exc)

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            async with session.begin():
                deleted = await map_publish_dao.delete_by_run_id(session, run_id=run_id)
            logger.info('[WMS] republish cleared map_publish rows run_id=%s count=%s', run_id, deleted)

        item = await self.publish_run_wms(run_id_text)
        logger.info('[WMS] republish succeeded run_id=%s layer=%s', run_id, item.layer_name)
        return item

    async def _mark_failed(self, publish_id: int, message: str, detail: Any) -> None:
        state = {
            'status': 'failed',
            'last_error': message,
            'rest_trace': [{'detail': str(detail)[:500]}] if detail is not None else [],
        }
        try:
            async with self._session_provider() as session:
                if session is None:
                    return
                async with session.begin():
                    await map_publish_dao.mark_failed(session, publish_id=publish_id, publish_state=state)
        except Exception as exc:
            logger.warning('[WMS] mark_failed failed publish_id=%s: %s', publish_id, exc)

    async def list_map_services(self, *, page: int, page_size: int) -> tuple[list[MapServiceItem], int]:
        if not is_pg_available():
            raise ValueError('PERSISTENCE_UNAVAILABLE')
        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            rows, total = await map_publish_dao.list_published(session, page=page, page_size=page_size)
        return [row_to_map_service(row) for row in rows], total


def _pick_primary_output(outputs: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not outputs:
        return None
    for item in outputs:
        if item.get('is_primary') and str(item.get('storage_role') or '') == 'prescription_map':
            return item
    for item in outputs:
        if str(item.get('storage_role') or '') == 'prescription_map':
            return item
    for item in outputs:
        if item.get('is_primary'):
            return item
    return outputs[0]


import logging
from typing import Any

from fastapi import Request

from client.geoserver_client import GeoServerError
from dao import satellite_analysis_run_dao as run_dao
from dao import satellite_map_publish_dao as map_publish_dao
from dao import satellite_run_output_dao as output_dao
from model.vo.satellite.runs import parse_run_id
from service.geoserver_publisher_service import GeoserverWmsPublisher

_TERMINAL_STATUSES = frozenset({'succeeded', 'failed', 'cancelled'})

class RunLifecycleService:
    def __init__(self, *, publisher: GeoserverWmsPublisher | None = None) -> None:
        self._publisher = publisher or GeoserverWmsPublisher()

    async def delete_run(self, run_id: str) -> dict[str, Any]:
        run_id_int = parse_run_id(run_id)
        async with open_session() as session:
            if session is None:
                raise RuntimeError('PERSISTENCE_UNAVAILABLE')
            entity = await run_dao.get_by_id(session, run_id=run_id_int)
            if entity is None:
                raise LookupError('NOT_FOUND')
            row = entity.to_row_dict()
            status = str(row.get('status') or '').strip().lower()
            if status == 'running':
                raise ValueError('RUNNING')

            outputs = await output_dao.list_by_run_id(session, run_id=run_id_int)
            map_publishes = await map_publish_dao.list_by_run_id(session, run_id=run_id_int)
            file_paths = collect_run_file_paths(run_row=row, outputs=outputs)

        geoserver_result = self._unpublish_geoserver(run_id_int, map_publishes)
        file_cleanup = delete_run_files(file_paths)

        async with open_session() as session:
            if session is None:
                raise RuntimeError('PERSISTENCE_UNAVAILABLE')
            async with session.begin():
                map_deleted = await map_publish_dao.delete_by_run_id(session, run_id=run_id_int)
                deleted = await run_dao.delete_by_id(session, run_id=run_id_int)
            if not deleted:
                raise LookupError('NOT_FOUND')

        return {
            'runId': str(run_id_int),
            'geoserver': geoserver_result,
            'files': file_cleanup,
            'mapPublishRowsDeleted': map_deleted,
        }


    def _unpublish_geoserver(self, run_id: int, map_publishes: list[dict[str, Any]]) -> dict[str, Any]:
        """Best-effort GeoServer cleanup.

        任务成功后会自动 publish（AUTO_PUBLISH_WMS）；删除时按 run_id 移除 store。
        """
        published_count = sum(1 for row in map_publishes if row.get('is_published'))
        try:
            result = self._publisher.unpublish_run(run_id, name_prefix=NAME_PREFIX_SATELLITE)
            result['hadPublishedRecord'] = published_count > 0
            result['mapPublishCount'] = len(map_publishes)
            return result
        except GeoServerError as exc:
            logger.warning('[RUN_DELETE] geoserver unpublish failed run_id=%s: %s', run_id, exc)
            return {
                'run_id': str(run_id),
                'error': str(exc),
                'hadPublishedRecord': published_count > 0,
                'mapPublishCount': len(map_publishes),
            }
