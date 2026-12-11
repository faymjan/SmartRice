"""UAV 历史任务 / 生命周期 / WMS 扁平门面。"""
from __future__ import annotations

from common.logging_utils import get_logger

logger = get_logger(__name__)

from datetime import datetime
from typing import Any


async def list_runs(
    *,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
    session_id: str | None = None,
    run_type: str | None = None,
    created_time_from: datetime | None = None,
    created_time_to: datetime | None = None,
) -> Any:
    return await list_uav_runs(
        page=page,
        page_size=page_size,
        status=status,
        session_id=session_id,
        run_type=run_type,
        created_time_from=created_time_from,
        created_time_to=created_time_to,
    )


async def get_run_detail(run_id: str) -> dict[str, Any]:
    return await get_uav_run_detail(run_id)


async def delete_run(run_id: str) -> dict[str, Any]:
    from model.vo.uav.runs import parse_run_id

    parse_run_id(run_id)
    return await UavRunLifecycleService().delete_run(run_id)


async def retry_run(run_id: str, retry_deps: dict[str, Any]) -> dict[str, Any]:
    from model.vo.uav.runs import parse_run_id

    parse_run_id(run_id)
    return await UavRunLifecycleService().retry_run(run_id, retry_deps)


async def get_map_service_for_run(run_id: str) -> Any:
    return await UavWmsPublishService().get_map_service_for_run(run_id)


async def republish_run_wms(run_id: str) -> Any:
    from model.vo.uav.runs import parse_run_id

    parse_run_id(run_id)
    return await UavWmsPublishService().republish_run_wms(run_id)


from datetime import datetime
from typing import Any

from dao import uav_analysis_run_dao as run_dao
from dao import uav_map_publish_dao as map_dao
from dao import uav_run_output_dao as output_dao
from config.deps import is_pg_available, open_isolated_session, open_session
from model.vo.uav.runs import (
    ALLOWED_RUN_STATUSES,
    ALLOWED_RUN_TYPES,
    UavRunPageResult,
    parse_run_id,
    row_to_uav_run_detail,
    row_to_uav_run_summary,
)


def parse_optional_datetime(value: str | None, *, field_name: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    normalized = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be ISO-8601 datetime") from exc


async def list_uav_runs(
    *,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
    session_id: str | None = None,
    run_type: str | None = None,
    created_time_from: datetime | None = None,
    created_time_to: datetime | None = None,
) -> UavRunPageResult:
    """列表查询。入参经 ``RunsListQuery`` 规范化；对外仍返回兼容 ``UavRunPageResult``。"""
    from model.dto.runs_page import RunsListQuery

    query = RunsListQuery.from_http(
        page=page,
        page_size=page_size,
        status=status,
        session_id=session_id,
        run_type=run_type,
        created_time_from=created_time_from,
        created_time_to=created_time_to,
    )
    status_filter = str(query.status or "").strip().lower() or None
    if status_filter and status_filter not in ALLOWED_RUN_STATUSES:
        raise ValueError(f'status 无效，允许值：{", ".join(sorted(ALLOWED_RUN_STATUSES))}。')

    run_type_filter = str(query.run_type or "").strip() or None
    if run_type_filter and run_type_filter not in ALLOWED_RUN_TYPES:
        raise ValueError(f'runType 无效，允许值：{", ".join(sorted(ALLOWED_RUN_TYPES))}。')

    if not is_pg_available():
        raise RuntimeError("PERSISTENCE_UNAVAILABLE")

    async with open_session() as session:
        if session is None:
            raise RuntimeError("PERSISTENCE_UNAVAILABLE")
        entities, total = await run_dao.list_runs(
            session,
            page=query.page_no,
            page_size=query.page_size,
            status=status_filter,
            session_id=(query.session_id or "").strip() or None,
            run_type=run_type_filter,
            created_time_from=query.created_time_from,
            created_time_to=query.created_time_to,
        )
        rows = [e.to_row_dict() for e in entities]

    items = [row_to_uav_run_summary(row) for row in rows]
    return UavRunPageResult(
        items=items,
        page=query.page_no,
        pageSize=query.page_size,
        total=total,
    )


async def get_uav_run_detail(run_id_text: str) -> dict[str, Any]:
    if not is_pg_available():
        raise RuntimeError("PERSISTENCE_UNAVAILABLE")

    run_id = parse_run_id(run_id_text)

    async with open_session() as session:
        if session is None:
            raise RuntimeError("PERSISTENCE_UNAVAILABLE")
        entity = await run_dao.get_by_id_async(session, run_id=run_id)
        if entity is None:
            raise LookupError("NOT_FOUND")
        row = entity.to_row_dict()
        outputs = await output_dao.list_by_run_id(session, run_id=run_id)
        map_publish = await map_dao.get_published_by_run_id(
            session,
            run_id=run_id,
            layer_kind="prescription_map",
        )

    detail = row_to_uav_run_detail(row, outputs=outputs, map_publish=map_publish)
    return detail.model_dump(by_alias=True, mode="json")


async def lookup_run_id_by_task_id(task_id: str) -> str | None:
    if not is_pg_available():
        return None
    async with open_session() as session:
        if session is None:
            return None
        entity = await run_dao.get_by_progress_external_task_id(session, task_id=str(task_id))
        if entity is None:
            return None
        return str(entity.run_id)


import logging
import os
from pathlib import Path
from typing import Any

from config.uav_config import get_input_base, get_output_base, get_tmp_root

def load_metadata_json(out_dir: str) -> dict[str, Any]:
    import json

    meta_path = os.path.join(out_dir, "metadata.json")
    if not os.path.isfile(meta_path):
        return {}
    try:
        with open(meta_path, "r", encoding="utf-8") as handle:
            data = json.load(handle) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


_RETRYABLE_RUN_TYPES = frozenset({'uav_async_upload', 'uav_multifile', 'uav_path'})
_RETRY_INPUT_CANDIDATE_NAMES = (
    'merged_input.tif',
    'merged_rgb.tif',
    'multi_band_image.tif',
    'rice_prescription_ms.tif',
)


def supports_uav_retry(run_type: str | None) -> bool:
    return str(run_type or '').strip().lower() in _RETRYABLE_RUN_TYPES


def collect_run_file_paths(
    *,
    run_row: dict[str, Any],
    outputs: list[dict[str, Any]],
    output_base: str | None = None,
) -> set[str]:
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
            rel = str(item.get('path') or item.get('path_rel') or '').strip().lstrip('/\\')
            if rel and not rel.startswith('api/'):
                paths.add(os.path.realpath(os.path.join(base, rel.replace('/', os.sep))))

    task_dir = str(run_row.get('task_dir') or '').strip()
    if task_dir:
        task_abs = os.path.realpath(os.path.join(base, task_dir))
        if os.path.isdir(task_abs):
            for root, _dirs, files in os.walk(task_abs):
                for name in files:
                    paths.add(os.path.realpath(os.path.join(root, name)))

    return {p for p in paths if p and os.path.isfile(p)}


def delete_run_files(
    paths: set[str],
    *,
    output_base: str | None = None,
    tmp_root: str | None = None,
    input_base: str | None = None,
) -> dict[str, Any]:
    allowed_roots = [
        os.path.realpath(str(output_base or get_output_base())),
        os.path.realpath(str(tmp_root or get_tmp_root())),
        os.path.realpath(str(input_base or get_input_base())),
    ]
    deleted: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []

    for path in sorted(paths):
        real_path = os.path.realpath(path)
        if not _is_under_roots(real_path, allowed_roots):
            skipped.append(real_path)
            logger.warning('[UAV_RUN_DELETE] skip path outside whitelist: %s', real_path)
            continue
        try:
            os.remove(real_path)
            deleted.append(real_path)
            _try_remove_empty_parent(real_path, allowed_roots)
        except OSError as exc:
            errors.append(f'{real_path}: {exc}')
            logger.warning('[UAV_RUN_DELETE] failed to delete file %s: %s', real_path, exc)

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


def resolve_retry_input_tif(
    *,
    run_row: dict[str, Any],
    input_snapshot: dict[str, Any],
    output_base: str | None = None,
    input_base: str | None = None,
) -> str:
    """Locate the original multispectral TIF for retry from snapshot + task_dir."""
    out_root = Path(str(output_base or get_output_base())).resolve()
    in_root = Path(str(input_base or get_input_base())).resolve()
    task_dir = str(run_row.get('task_dir') or '').strip()
    image_name = str(input_snapshot.get('input_image_path') or '').strip()
    progress_task_id = str(run_row.get('progress_external_task_id') or input_snapshot.get('task_id') or '').strip()

    candidates: list[Path] = []
    if task_dir and image_name:
        candidates.append(out_root / task_dir / image_name)

    if task_dir:
        meta = load_metadata_json(str(out_root / task_dir))
        multi_band = str(meta.get('multi_band_path') or '').strip()
        if not multi_band and isinstance(meta.get('inputs'), dict):
            multi_band = str(meta['inputs'].get('multi_band') or '').strip()
        if multi_band:
            mb_path = Path(multi_band)
            if mb_path.is_file():
                candidates.append(mb_path.resolve())
            else:
                candidates.append((out_root / task_dir / os.path.basename(multi_band)).resolve())
        for name in _RETRY_INPUT_CANDIDATE_NAMES:
            candidates.append((out_root / task_dir / name).resolve())

    if progress_task_id:
        input_task_dir = in_root / f'task_{progress_task_id}'
        if image_name:
            candidates.append((input_task_dir / image_name).resolve())
        if input_task_dir.is_dir():
            for name in _RETRY_INPUT_CANDIDATE_NAMES:
                candidates.append((input_task_dir / name).resolve())
            for tif in sorted(input_task_dir.glob('*.tif')):
                candidates.append(tif.resolve())

    if image_name:
        candidates.append((in_root / image_name).resolve())

    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        if candidate.is_file():
            return str(candidate)

    raise ValueError('INPUT_FILE_MISSING')


def resolve_retry_boundary_path(
    *,
    run_row: dict[str, Any],
    input_snapshot: dict[str, Any],
    output_base: str | None = None,
) -> str | None:
    raw = str(input_snapshot.get('field_boundary_path') or '').strip()
    if not raw:
        return None
    if os.path.isabs(raw) and os.path.isfile(raw):
        return raw

    out_root = Path(str(output_base or get_output_base())).resolve()
    task_dir = str(run_row.get('task_dir') or '').strip()
    if task_dir:
        candidate = out_root / task_dir / os.path.basename(raw)
        if candidate.is_file():
            return str(candidate.resolve())
    return None


def input_snapshot_to_prescription_params(snapshot: dict[str, Any], *, output_root: str | None = None) -> dict[str, Any]:
    """Rebuild prescription worker params from stored input_snapshot."""
    fert = snapshot.get('fertilizer') if isinstance(snapshot.get('fertilizer'), dict) else {}
    params: dict[str, Any] = {
        'output_root': str(output_root or get_output_base()),
        'fertilizer_type': fert.get('type') or 'urea',
        'nitrogen_percent': fert.get('nitrogen_percent'),
        'Ns': fert.get('Ns') if fert.get('Ns') is not None else snapshot.get('Ns', 100),
        'DAT': fert.get('DAT') if fert.get('DAT') is not None else snapshot.get('DAT', 30),
        'levels': snapshot.get('levels', 3),
        'level_rates': snapshot.get('level_rates'),
        'level_ranges': snapshot.get('level_ranges'),
        'classification_mode': snapshot.get('classification_mode') or 'kmeans',
        'band_order': snapshot.get('band_order') or 'AUTO',
        'skip_classification': snapshot.get('skip_classification'),
        'generate_level_raster': snapshot.get('generate_level_raster'),
        'boundary_mode': snapshot.get('boundary_mode'),
        'field_boundary_path': snapshot.get('field_boundary_path'),
        'global_min': snapshot.get('global_min'),
        'global_max': snapshot.get('global_max'),
        'x_mode': snapshot.get('x_mode'),
        'pnc_scale': snapshot.get('pnc_scale'),
    }
    return {k: v for k, v in params.items() if v is not None and v != ''}


import asyncio
import logging
import os
from collections.abc import AsyncIterator
from typing import Any, Callable

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from client.geoserver_client import GeoServerError
from config.geoserver_config import load_geoserver_config
from model.geoserver_params import WmsPublishRequest
from service.geoserver_publisher_service import GeoserverWmsPublisher, NAME_PREFIX_UAV
from common.snowflake_id import next_snowflake_id
from dao import uav_analysis_run_dao as run_dao
from dao import uav_map_publish_dao as map_dao
from dao import uav_run_output_dao as output_dao
from model.vo.uav.map import UavMapServiceItem, row_to_uav_map_service
from model.vo.uav.runs import parse_run_id
from common.uav_legend import legend_style_spec_for_prescription_map

SessionProvider = Callable[[], AsyncIterator[AsyncSession | None]]


def is_auto_publish_wms_enabled() -> bool:
    config = load_geoserver_config()
    return bool(config.enabled and config.auto_publish)


async def auto_publish_run_wms(
    run_id: int | str,
    *,
    session_provider: SessionProvider | None = None,
) -> dict[str, Any] | None:
    if not is_auto_publish_wms_enabled():
        logger.debug('[UAV WMS] auto publish disabled run_id=%s', run_id)
        return None
    if not is_pg_available():
        logger.warning('[UAV WMS] auto publish skipped: PG unavailable run_id=%s', run_id)
        return None

    provider = session_provider or open_session
    try:
        logger.info('[UAV WMS] auto publish start run_id=%s', run_id)
        service = UavWmsPublishService(session_provider=provider)
        item = await service.publish_run_wms(str(run_id))
        payload = item.model_dump(by_alias=True, mode='json')
        logger.info(
            '[UAV WMS] auto publish succeeded run_id=%s layer=%s',
            run_id,
            payload.get('layerName') or payload.get('wmsGetmapLayers'),
        )
        return payload
    except ValueError as exc:
        logger.warning('[UAV WMS] auto publish failed run_id=%s: %s', run_id, exc)
        return None
    except Exception as exc:
        logger.exception('[UAV WMS] auto publish error run_id=%s: %s', run_id, exc)
        return None


def auto_publish_run_wms_sync(run_id: int | str) -> dict[str, Any] | None:
    if not is_auto_publish_wms_enabled():
        return None
    if not is_pg_available():
        return None

    try:
        return asyncio.run(auto_publish_run_wms(run_id, session_provider=open_isolated_session))
    except RuntimeError as exc:
        if _is_running_event_loop_error(exc):
            logger.error(
                '[UAV WMS] auto_publish_run_wms_sync refused inside running loop run_id=%s',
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


class UavWmsPublishService:
    def __init__(self, session_provider: SessionProvider | None = None) -> None:
        self._session_provider = session_provider or open_session
        self._publisher = GeoserverWmsPublisher()

    async def publish_run_wms(self, run_id_text: str) -> UavMapServiceItem:
        config = load_geoserver_config()
        if not config.enabled:
            raise ValueError('GEOSERVER_DISABLED')
        if not is_pg_available():
            raise ValueError('PERSISTENCE_UNAVAILABLE')

        run_id = parse_run_id(run_id_text)

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')

            entity = await run_dao.get_by_id_async(session, run_id=run_id)
            run_row = entity.to_row_dict() if entity else None
            if run_row is None:
                raise ValueError('NOT_FOUND')
            if str(run_row.get('status') or '').lower() != 'succeeded':
                raise ValueError('RUN_NOT_SUCCEEDED')

            outputs = await output_dao.list_by_run_id(session, run_id=run_id)
            primary = _pick_primary_output(outputs)
            if primary is None:
                raise ValueError('PRIMARY_OUTPUT_MISSING')

            primary_output_id = int(primary['output_id'])
            existing = await map_dao.get_by_run_and_output(
                session,
                run_id=run_id,
                primary_output_id=primary_output_id,
            )
            if existing and existing.get('is_published'):
                return row_to_uav_map_service(existing)

            publish_id = int(existing['publish_id']) if existing else next_snowflake_id()
            file_path = str(primary.get('file_path_abs') or primary.get('cog_path_abs') or '').strip()
            if not file_path:
                raise ValueError('OUTPUT_FILE_MISSING')
            need_insert = existing is None
            legend = legend_style_spec_for_prescription_map(run_row, publish_id=run_id)
            legend_snapshot = legend.legend_snapshot()

        if need_insert:
            async with self._session_provider() as session:
                if session is None:
                    raise ValueError('PERSISTENCE_UNAVAILABLE')
                async with session.begin():
                    await map_dao.insert_pending(
                        session,
                        publish_id=publish_id,
                        run_id=run_id,
                        primary_output_id=primary_output_id,
                        layer_kind='prescription_map',
                        legend_snapshot=legend_snapshot,
                    )

        publish_request = WmsPublishRequest(
            publish_id=str(run_id),
            file_path=file_path,
            legend=legend,
            name_prefix=NAME_PREFIX_UAV,
            layer_title=f'UAV RX uav_{run_id}',
        )
        try:
            publish_result = await run_in_threadpool(
                self._publisher.publish,
                publish_request,
            )
        except GeoServerError as exc:
            await self._mark_failed(publish_id, str(exc), getattr(exc, 'detail', None))
            logger.error('[UAV WMS] geoserver publish failed run_id=%s: %s', run_id, exc)
            raise ValueError('GEOSERVER_PUBLISH_FAILED') from exc
        except Exception as exc:
            await self._mark_failed(publish_id, str(exc), None)
            raise

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            async with session.begin():
                await map_dao.mark_succeeded(
                    session,
                    publish_id=publish_id,
                    geoserver=publish_result.geoserver,
                    publish_state=publish_result.publish_state,
                    legend_snapshot=legend_snapshot,
                )
            row = await map_dao.get_by_run_and_output(
                session,
                run_id=run_id,
                primary_output_id=primary_output_id,
            )
        if row is None:
            raise ValueError('PUBLISH_RECORD_MISSING')
        return row_to_uav_map_service(row)

    async def get_map_service_for_run(self, run_id_text: str) -> UavMapServiceItem | None:
        if not is_pg_available():
            raise ValueError('PERSISTENCE_UNAVAILABLE')
        run_id = parse_run_id(run_id_text)
        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            row = await map_dao.get_published_by_run_id(
                session,
                run_id=run_id,
                layer_kind='prescription_map',
            )
        if row is None:
            return None
        return row_to_uav_map_service(row)

    async def republish_run_wms(self, run_id_text: str) -> UavMapServiceItem:
        config = load_geoserver_config()
        if not config.enabled:
            raise ValueError('GEOSERVER_DISABLED')
        if not is_pg_available():
            raise ValueError('PERSISTENCE_UNAVAILABLE')

        run_id = parse_run_id(run_id_text)

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            entity = await run_dao.get_by_id_async(session, run_id=run_id)
            run_row = entity.to_row_dict() if entity else None
            if run_row is None:
                raise ValueError('NOT_FOUND')
            if str(run_row.get('status') or '').lower() != 'succeeded':
                raise ValueError('RUN_NOT_SUCCEEDED')

        logger.info('[UAV WMS] republish start run_id=%s', run_id)
        await self.unpublish_run_wms(run_id_text)

        async with self._session_provider() as session:
            if session is None:
                raise ValueError('PERSISTENCE_UNAVAILABLE')
            async with session.begin():
                deleted = await map_dao.delete_by_run_id(session, run_id=run_id)
            logger.info('[UAV WMS] republish cleared map_publish rows run_id=%s count=%s', run_id, deleted)

        item = await self.publish_run_wms(run_id_text)
        logger.info('[UAV WMS] republish succeeded run_id=%s layer=%s', run_id, item.layer_name)
        return item

    async def unpublish_run_wms(self, run_id_text: str) -> dict[str, Any]:
        run_id = parse_run_id(run_id_text)
        try:
            result = await run_in_threadpool(
                self._publisher.unpublish_run,
                run_id,
                name_prefix=NAME_PREFIX_UAV,
            )
            return dict(result) if isinstance(result, dict) else {'run_id': str(run_id)}
        except GeoServerError as exc:
            logger.warning('[UAV WMS] unpublish geoserver failed run_id=%s: %s', run_id, exc)
            return {'run_id': str(run_id), 'error': str(exc)}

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
                    await map_dao.mark_failed(session, publish_id=publish_id, publish_state=state)
        except Exception as exc:
            logger.warning('[UAV WMS] mark_failed failed publish_id=%s: %s', publish_id, exc)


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
        if item.get('wms_eligible'):
            return item
    for item in outputs:
        if item.get('is_primary'):
            return item
    return outputs[0]


import logging
import os
import shutil
from typing import Any, Awaitable, Callable

from dao import uav_analysis_run_dao as run_dao
from dao import uav_map_publish_dao as map_dao
from dao import uav_run_output_dao as output_dao
from model.vo.uav.runs import parse_run_id
_RETRYABLE_STATUSES = frozenset({"succeeded", "failed", "cancelled"})


class UavRunLifecycleService:
    async def delete_run(self, run_id: str) -> dict[str, Any]:
        run_id_int = parse_run_id(run_id)
        async with open_session() as session:
            if session is None:
                raise RuntimeError("PERSISTENCE_UNAVAILABLE")
            entity = await run_dao.get_by_id_async(session, run_id=run_id_int)
            if entity is None:
                raise LookupError("NOT_FOUND")
            row = entity.to_row_dict()
            status = str(row.get("status") or "").strip().lower()
            if status == "running":
                raise ValueError("RUNNING")

            outputs = await output_dao.list_by_run_id(session, run_id=run_id_int)
            map_publishes = await map_dao.list_by_run_id(session, run_id=run_id_int)
            file_paths = collect_run_file_paths(run_row=row, outputs=outputs)

        geoserver_result = await self._unpublish_geoserver(run_id_int, map_publishes)
        file_cleanup = delete_run_files(file_paths)

        async with open_session() as session:
            if session is None:
                raise RuntimeError("PERSISTENCE_UNAVAILABLE")
            async with session.begin():
                await output_dao.delete_by_run_id(session, run_id=run_id_int)
                map_deleted = await map_dao.delete_by_run_id(session, run_id=run_id_int)
                deleted = await run_dao.delete_by_id(session, run_id=run_id_int)
            if not deleted:
                raise LookupError("NOT_FOUND")

        return {
            "runId": str(run_id_int),
            "geoserver": geoserver_result,
            "files": file_cleanup,
            "mapPublishRowsDeleted": map_deleted,
        }

    async def retry_run(self, run_id: str, deps: dict[str, Any]) -> dict[str, Any]:
        run_id_int = parse_run_id(run_id)
        async with open_session() as session:
            if session is None:
                raise RuntimeError("PERSISTENCE_UNAVAILABLE")
            entity = await run_dao.get_by_id_async(session, run_id=run_id_int)
            if entity is None:
                raise LookupError("NOT_FOUND")
            row = entity.to_row_dict()

        status = str(row.get("status") or "").strip().lower()
        if status == "running":
            raise ValueError("RUNNING")
        if status not in _RETRYABLE_STATUSES:
            raise ValueError("STATUS_NOT_RETRYABLE")

        run_type = str(row.get("run_type") or "").strip().lower()
        if not supports_uav_retry(run_type):
            raise ValueError("RUN_TYPE_UNSUPPORTED")

        input_snapshot = row.get("input_snapshot")
        if not isinstance(input_snapshot, dict):
            raise ValueError("INPUT_SNAPSHOT_MISSING")
        if not input_snapshot.get("input_image_path"):
            raise ValueError("INPUT_SNAPSHOT_INVALID")

        pm_getter = deps.get("pm_getter")
        input_base_getter = deps.get("input_base_getter")
        output_base_getter = deps.get("output_base_getter")
        begin_persist_run: Callable[..., Awaitable[None]] | None = deps.get("begin_persist_run")
        enqueue_prescription = deps.get("enqueue_prescription")
        if any(
            fn is None
            for fn in (pm_getter, input_base_getter, output_base_getter, begin_persist_run, enqueue_prescription)
        ):
            raise RuntimeError("RETRY_UNAVAILABLE")

        tif_path = resolve_retry_input_tif(run_row=row, input_snapshot=input_snapshot)
        output_root = str(output_base_getter())
        params = input_snapshot_to_prescription_params(input_snapshot, output_root=output_root)
        boundary_path = resolve_retry_boundary_path(run_row=row, input_snapshot=input_snapshot)
        if boundary_path:
            params["field_boundary_path"] = boundary_path
            params["boundary_mode"] = params.get("boundary_mode") or "shp"

        pm = pm_getter()
        task_id = pm.create_task()
        input_dir = os.path.join(str(input_base_getter()), f"task_{task_id}")
        os.makedirs(input_dir, exist_ok=True)
        retry_tif = os.path.join(input_dir, os.path.basename(tif_path))
        shutil.copy2(tif_path, retry_tif)

        pm.update(task_id, progress=1, message="重试任务：准备启动")

        await begin_persist_run(
            run_type=run_type,
            task_id=task_id,
            params=params,
            tif_path=retry_tif,
        )
        enqueue_prescription(task_id=task_id, img_path=retry_tif, params=params)

        return {
            "task_id": task_id,
            "sourceRunId": str(run_id_int),
        }

    async def _unpublish_geoserver(self, run_id: int, map_publishes: list[dict[str, Any]]) -> dict[str, Any]:
        published_count = sum(1 for row in map_publishes if row.get("is_published"))
        if published_count == 0:
            return {
                "run_id": str(run_id),
                "skipped": True,
                "reason": "NO_PUBLISHED_RECORD",
                "mapPublishCount": len(map_publishes),
            }
        try:

            result = await UavWmsPublishService().unpublish_run_wms(str(run_id))
            result["hadPublishedRecord"] = published_count > 0
            result["mapPublishCount"] = len(map_publishes)
            return result
        except Exception as exc:
            logger.warning("[UAV_RUN_DELETE] geoserver unpublish failed run_id=%s: %s", run_id, exc)
            return {
                "run_id": str(run_id),
                "error": str(exc),
                "hadPublishedRecord": published_count > 0,
                "mapPublishCount": len(map_publishes),
            }
