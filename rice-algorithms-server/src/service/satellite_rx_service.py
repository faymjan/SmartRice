"""卫星处方（RX）业务编排。

同步/异步自动处方、本地上传处方。本模块只返回 data 或抛 RxServiceError；
HTTP 包装（HttpResponse / 202 accept）由路由层完成。
"""
from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.concurrency import run_in_threadpool

from common.logging_utils import get_logger
from common.satellite_legacy_response import parse_tagged_error
from config.satellite_config import (
    PrescriptionError,
    TASK_LOGGER_NAMESPACE,
    get_output_base,
    get_output_url_prefix,
    get_tmp_root,
    load_satellite_runtime_settings,
)
from config.agronomy_config import normalize_crop_type
from service.satellite_progress_store import progress_manager
from service.satellite_download_service import (
    generate_qr_base64,
    register_task_download,
)
from service.satellite_payload_helpers import make_payload_helpers
from service.satellite_upload_service import (
    parse_band_mapping_json,
    resolve_red_re_nir_mapping,
    save_upload_file_async,
)

_module_logger = get_logger(__name__)
_task_logger = get_logger(TASK_LOGGER_NAMESPACE)
logger = _module_logger


def _satellite_source_provenance(result: dict[str, Any]) -> dict[str, Any]:
    """Preserve canonical STAC identity/radiometry evidence when exposed."""
    scene = result.get("scene_metadata") if isinstance(result.get("scene_metadata"), dict) else {}
    execution = result.get("canonical_execution") if isinstance(result.get("canonical_execution"), dict) else {}
    radiometry = scene.get("radiometry") or result.get("band_radiometry") or {}
    assets = scene.get("assets") or result.get("source_assets") or {}
    return {
        "stac_item_id": scene.get("id") or result.get("selected_scene_id"),
        "collection": scene.get("collection") or scene.get("collection_id"),
        "stac_url": scene.get("stac_url"),
        "assets": assets if isinstance(assets, dict) else {},
        "radiometry": radiometry if isinstance(radiometry, dict) else {},
        "algorithm_source_commit": execution.get("source_commit"),
    }


def _satellite_result_provenance_gap(result: dict[str, Any]) -> dict[str, Any]:
    provenance = _satellite_source_provenance(result)
    missing = [
        key
        for key in ("stac_item_id", "collection", "stac_url", "assets", "radiometry")
        if not provenance.get(key)
    ]
    return {
        "status": "PRESENT" if missing else "NONE",
        "missing_fields": missing,
        "review_required": bool(missing),
        "reason": "CANONICAL_RESPONSE_DID_NOT_EXPOSE_COMPLETE_STAC_ASSET_RADIOMETRY" if missing else None,
    }

class RxServiceError(Exception):
    """处方业务失败，由 API 层映射为 HttpResponse.fail。"""

    def __init__(self, http_status: int, code: str, message: str):
        self.http_status = int(http_status)
        self.code = str(code)
        self.message = str(message)
        super().__init__(self.message)


# 兼容旧名
RxUploadError = RxServiceError


async def _run_threadpool_with_timeout(timeout_sec: int, fn, *args, **kwargs):
    safe_timeout = max(5, int(timeout_sec or 0))
    return await asyncio.wait_for(run_in_threadpool(fn, *args, **kwargs), timeout=safe_timeout)


def _helpers(logger: logging.Logger, deps: dict[str, Any] | None = None) -> dict[str, Any]:
    deps = deps or {}
    built = make_payload_helpers(
        output_base_str=str(get_output_base()),
        output_url_prefix=get_output_url_prefix(),
        logger=logger,
    )
    for key in (
        "output_rel",
        "download_url",
        "external_base_url",
        "normalize_push_mode",
        "normalize_execution_layer_payload",
        "build_download_assets",
        "build_quality_trace_payload",
        "build_actionable_explain",
        "choose_rx_mode_from_scene",
        "merge_mode_decisions",
        "format_candidate_scenes_for_ui",
        "rx_download_url_from_path",
    ):
        if deps.get(key) is not None:
            built[key] = deps[key]
    return built


def _max_concurrent() -> int:
    raw = str(os.environ.get('AUTO_RX_MAX_CONCURRENT', '1')).strip()
    try:
        value = int(raw)
    except ValueError:
        value = 1
    return max(1, value)


_lock = threading.Lock()
_active_task_ids: set[str] = set()


def _is_task_running(task_id: str) -> bool:
    task = progress_manager.get(task_id)
    if not task:
        return False
    return str(task.get('status') or '').strip().lower() in {
        'running',
        'created',
    }


def _cleanup_stale_slots() -> None:
    for tid in list(_active_task_ids):
        if not _is_task_running(tid):
            _active_task_ids.discard(tid)


def try_acquire_auto_rx_slot(task_id: str) -> tuple[bool, Optional[str]]:
    """Return (acquired, conflicting_task_id)."""
    tid = str(task_id or '').strip()
    if not tid:
        return False, None
    with _lock:
        _cleanup_stale_slots()
        if tid in _active_task_ids:
            return True, None
        if len(_active_task_ids) >= _max_concurrent():
            conflict = next(iter(_active_task_ids))
            return False, conflict
        _active_task_ids.add(tid)
        return True, None


def release_auto_rx_slot(task_id: str) -> None:
    tid = str(task_id or '').strip()
    if not tid:
        return
    with _lock:
        _active_task_ids.discard(tid)


import logging
import os
import json
import time
import threading
from typing import Any

from config.satellite_config import TASK_LOGGER_NAMESPACE, TASK_QUEUE_NAME, BASE_DIR, load_satellite_runtime_settings
from algorithm.satellite.domain.rx_request_normalizer import normalize_unified_rx_params as _normalize_unified_rx_params_shared

try:
    import sys as _sys
    _sys.path.insert(0, os.fspath(BASE_DIR))
    from algorithm_runtime.alg_bypass import (
        bypass_create_job, bypass_start_job, bypass_progress,
        bypass_complete_job, bypass_fail_job, make_summary_json,
    )
except Exception:
    def bypass_create_job(**_): return None  # type: ignore
    def bypass_start_job(*_, **__): pass  # type: ignore
    def bypass_progress(*_, **__): pass  # type: ignore
    def bypass_complete_job(*_, **__): pass  # type: ignore
    def bypass_fail_job(*_, **__): pass  # type: ignore
    def make_summary_json(**_): return {}  # type: ignore


def _normalize_unified_rx_params(params: dict[str, Any]) -> dict[str, Any]:
    return _normalize_unified_rx_params_shared(params, default_output_root='resources/outputs')


def _get_redis_url() -> str | None:
    from config.application_config import get_application_config

    url = (get_application_config().redis_url() or "").strip()
    return url or None


def _use_satellite_rq() -> bool:
    """Opt-in：走 Redis RQ（需另启 satellite RQ worker）。默认关闭 —— 对齐 RGB zip。"""
    return str(os.environ.get('USE_SATELLITE_RQ', '0')).strip().lower() in {
        '1',
        'true',
        'yes',
        'on',
    }


def _use_inprocess_task_queue() -> bool:
    """默认同进程线程；仅 USE_SATELLITE_RQ=1 时为 False。

    兼容旧开关：USE_INPROCESS_TASK_QUEUE=1 仍强制同进程。
    """
    if str(os.environ.get('USE_INPROCESS_TASK_QUEUE', '')).strip().lower() in {
        '1',
        'true',
        'yes',
        'on',
    }:
        return True
    return not _use_satellite_rq()


def _use_rq() -> bool:
    return _use_satellite_rq() and _get_redis_url() is not None


def _require_redis_queue() -> bool:
    """When enabled, forbid in-process fallback for heavy RX jobs."""
    return load_satellite_runtime_settings().require_redis_queue


def _start_inprocess_thread(
    *,
    task_id: str,
    runner,
    args: tuple,
    runner_kwargs: dict | None = None,
) -> None:
    from service.satellite_algorithm_service import (
        register_inprocess_task,
        unregister_inprocess_task,
    )

    def _run() -> None:
        register_inprocess_task(task_id)
        try:
            runner(*args, **(runner_kwargs or {}))
        finally:
            unregister_inprocess_task(task_id)

    threading.Thread(target=_run, daemon=True).start()


def _dispatch_background_job(
    *,
    task_id: str,
    runner,
    args: tuple,
    runner_kwargs: dict | None = None,
    queue_label: str = 'task',
) -> str:
    """默认同进程线程；仅当 USE_SATELLITE_RQ=1 时走独立 RQ（对齐 RGB zip）。"""
    runner_kwargs = runner_kwargs or {}

    if not _use_satellite_rq():
        logger.info('%s %s dispatch=inprocess (default)', queue_label, task_id)
        _start_inprocess_thread(
            task_id=task_id,
            runner=runner,
            args=args,
            runner_kwargs=runner_kwargs,
        )
        return task_id

    url = _get_redis_url()
    if url:
        try:
            from redis import Redis  # type: ignore
            from rq import Queue  # type: ignore

            conn = Redis.from_url(url, socket_connect_timeout=3, socket_timeout=5, decode_responses=False)
            conn.ping()
            q = Queue(name=TASK_QUEUE_NAME, connection=conn)
            job_timeout = min(
                max(int(load_satellite_runtime_settings().rq_default_timeout), 60),
                24 * 60 * 60,
            )
            q.enqueue(
                runner,
                *args,
                job_id=task_id,
                job_timeout=job_timeout,
                result_ttl=86400,
                failure_ttl=86400,
                **runner_kwargs,
            )
            logger.info('%s %s enqueued via RQ queue=%s', queue_label, task_id, TASK_QUEUE_NAME)
            return task_id
        except Exception as exc:
            if _require_redis_queue():
                raise RuntimeError(f'[REDIS_REQUIRED] {queue_label} {task_id} RQ enqueue failed: {exc}') from exc
            logger.warning(
                '%s %s RQ enqueue failed (%s); fallback to in-process thread',
                queue_label,
                task_id,
                exc,
            )

    if _require_redis_queue():
        raise RuntimeError('[REDIS_REQUIRED] 未配置 spring.data.redis，且 REQUIRE_REDIS_QUEUE=1，已拒绝进程内回退执行。')

    if not url:
        logger.warning('Redis 未配置，%s %s 使用进程内线程回退执行。', queue_label, task_id)
    else:
        logger.warning('Redis 不可用，%s %s 使用进程内线程回退执行。', queue_label, task_id)
    _start_inprocess_thread(
        task_id=task_id,
        runner=runner,
        args=args,
        runner_kwargs=runner_kwargs,
    )
    return task_id


def enqueue_generate_prescription(
    *,
    task_id: str,
    params: dict[str, Any],
    img_path: str,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, Any] | None = None,
    runner,
) -> str:
    """默认同进程；USE_SATELLITE_RQ=1 时走 RQ。"""
    return _dispatch_background_job(
        task_id=task_id,
        runner=runner,
        args=(task_id, params, img_path),
        runner_kwargs={'keep_input_file': keep_input_file, 'path_mode_meta': path_mode_meta},
        queue_label='prescription',
    )


def enqueue_auto_rx(
    *,
    task_id: str,
    payload: dict[str, Any],
    run_id: int | None = None,
    runner=None,
) -> str:
    """异步 auto STAC+RX：默认同进程线程（对齐 RGB）；opt-in RQ。"""

    worker = runner or run_task_auto_rx
    return _dispatch_background_job(
        task_id=task_id,
        runner=worker,
        args=(task_id, payload, run_id),
        queue_label='auto_rx',
    )


def _output_abs(path: str | None) -> str:
    if not path:
        return ''
    return os.path.realpath(os.path.abspath(path))


def _write_unified_metadata(out_dir: str, image_path: str, cfg: dict[str, Any], rx_res: dict[str, Any], result_payload: dict[str, Any]) -> None:
    os.makedirs(out_dir, exist_ok=True)
    mode_decision = dict(result_payload.get('mode_decision') or {})
    quality_metrics = dict(mode_decision.get('quality_metrics') or {}) if isinstance(mode_decision.get('quality_metrics'), dict) else {}
    meta = {
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()),
        'pipeline': 'unified_prescription_kernel',
        'inputs': {
            'image_path': _output_abs(image_path),
            'fertilizer_type': cfg.get('fertilizer_type'),
            'DAT': cfg.get('DAT'),
            'crop_type': cfg.get('crop_type', 'rice'),
            'region_code': cfg.get('region_code'),
            'Ns': cfg.get('Ns'),
        },
        'result': {
            'mode': result_payload.get('mode'),
            'allow_quant': result_payload.get('allow_quant'),
            'index_type': result_payload.get('index_type'),
            'crop_strategy': result_payload.get('crop_strategy') or '',
            'primary_index_policy': result_payload.get('primary_index_policy') or {},
            'statistics': result_payload.get('statistics') or {},
            'prescription_file': result_payload.get('prescription_file'),
            'prescription_zip_file': result_payload.get('prescription_zip_file'),
            'cloud_outputs': result_payload.get('cloud_outputs') or {},
        },
        'quality_trace': {
            'execution_state': mode_decision.get('execution_state'),
            'confidence': mode_decision.get('confidence'),
            'quantitative_score': mode_decision.get('quantitative_score'),
            'quantitative_score_adjusted': mode_decision.get('quantitative_score_adjusted'),
            'degrade_to_qualitative': bool(mode_decision.get('degrade_to_qualitative', False)),
            'degrade_trigger': mode_decision.get('degrade_trigger'),
            'reasons': mode_decision.get('reasons') or [],
            'cloud_ratio': quality_metrics.get('cloud_ratio'),
            'shadow_ratio': quality_metrics.get('shadow_ratio'),
            'cirrus_ratio': quality_metrics.get('cirrus_ratio'),
            'snow_ratio': quality_metrics.get('snow_ratio'),
            'masked_ratio': quality_metrics.get('masked_ratio'),
            'quality_valid_ratio': quality_metrics.get('quality_valid_ratio'),
            'scene_cloud_cover': quality_metrics.get('scene_cloud_cover'),
        },
        'agronomy_config_version': rx_res.get('agronomy_config_version'),
        'crop_calibration': rx_res.get('crop_calibration') or {},
        'agronomy_threshold_snapshot': rx_res.get('agronomy_threshold_snapshot') or {},
    }
    with open(os.path.join(out_dir, 'metadata.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def run_task_generate_prescription(
    task_id: str,
    params: dict[str, Any],
    image_path: str,
    keep_input_file: bool = False,
    path_mode_meta: dict[str, str] | None = None,
):
    """RQ worker entrypoint: run unified prescription kernel only."""

    def cb(pct: int | None, msg: str, stage_idx: int | None = None):
        progress_manager.update(task_id, progress=pct, message=msg, stage_idx=stage_idx)

    alg_job_id = bypass_create_job(
        algorithm_key="satellite_fertilizer_prescription",
        caller_task_id=task_id,
        input_summary={"image_path": os.path.basename(image_path or '')},
    )
    bypass_start_job(alg_job_id, external_task_id=task_id)

    try:
        cfg = _normalize_unified_rx_params(params)
        cb(8, '统一处方内核初始化...', 1)

        output_root = _output_abs(str(cfg['output_root']))
        if path_mode_meta:
            out_dir = os.path.join(output_root, 'input', f'task_{task_id}')
        else:
            out_dir = os.path.join(output_root, f'task_{task_id}')
        os.makedirs(out_dir, exist_ok=True)
        output_tif = os.path.join(out_dir, f'RX_{task_id}.tif')

        cb(22, '统一内核进行 RE/NIR 波段识别与处方计算...', 2)
        from service.canonical_algorithm_client import (
            run_satellite_local as run_canonical_satellite_local,
        )

        rx_res = run_canonical_satellite_local(image_path, out_dir, cfg, cb)

        output_file = _output_abs(str(rx_res.get('output_file') or output_tif))
        zip_file = _output_abs(str(rx_res.get('prescription_zip_path') or ''))
        result_payload: dict[str, Any] = {
            'message': '统一处方内核处理完成',
            'statistics': rx_res.get('statistics') or {},
            'index_type': rx_res.get('index_type', 'NDRE'),
            'crop_strategy': rx_res.get('crop_strategy') or '',
            'primary_index_policy': rx_res.get('primary_index_policy') or {},
            'mode': rx_res.get('mode', cfg.get('output_mode', 'quantitative')),
            'allow_quant': bool(rx_res.get('allow_quant', True)),
            'mode_decision': rx_res.get('mode_decision') or {},
            'crop_type': rx_res.get('crop_type', cfg.get('crop_type', 'rice')),
            'agronomy_config_version': rx_res.get('agronomy_config_version'),
            'agronomy_threshold_snapshot': rx_res.get('agronomy_threshold_snapshot') or {},
            'diagnosis_layer': rx_res.get('diagnosis_layer') or {},
            'execution_layer': rx_res.get('execution_layer') or {},
            'prescription_semantics': rx_res.get('prescription_semantics') or {},
            'output_dir': out_dir,
            'output_dir_abs': _output_abs(out_dir),
            'prescription_file': output_file,
            'prescription_zip_file': zip_file,
            'cloud_outputs': rx_res.get('cloud_outputs') or {},
            'outputs': [x for x in [output_file, zip_file] if x],
            'region_code': cfg.get('region_code'),
            'crop_calibration': rx_res.get('crop_calibration') or {},
            'scene_metadata': rx_res.get('scene_metadata') or {},
            'canonical_execution': rx_res.get('canonical_execution') or {},
            'scientific_validity': rx_res.get('scientific_validity') or {},
            'satellite_source_provenance': _satellite_source_provenance(rx_res),
            'satellite_result_provenance_gap': _satellite_result_provenance_gap(rx_res),
            'stats': {
                'output_dir': out_dir,
                'statistics': rx_res.get('statistics') or {},
                'index_type': rx_res.get('index_type', 'NDRE'),
                'crop_strategy': rx_res.get('crop_strategy') or '',
                'primary_index_policy': rx_res.get('primary_index_policy') or {},
                'mode': rx_res.get('mode', cfg.get('output_mode', 'quantitative')),
                'allow_quant': bool(rx_res.get('allow_quant', True)),
                'mode_decision': rx_res.get('mode_decision') or {},
                'agronomy_config_version': rx_res.get('agronomy_config_version'),
                'agronomy_threshold_snapshot': rx_res.get('agronomy_threshold_snapshot') or {},
                'diagnosis_layer': rx_res.get('diagnosis_layer') or {},
                'execution_layer': rx_res.get('execution_layer') or {},
                'prescription_semantics': rx_res.get('prescription_semantics') or {},
            },
        }

        if path_mode_meta:
            output_subdir = os.path.relpath(out_dir, output_root).replace('\\', '/')
            result_payload.update({
                'input_file_path_abs': _output_abs(path_mode_meta.get('input_file_path_abs')),
                'requested_output_folder_abs': _output_abs(path_mode_meta.get('requested_output_folder_abs')),
                'output_folder_abs': _output_abs(out_dir),
                'output_subdir': output_subdir,
            })

        try:
            _write_unified_metadata(out_dir, image_path, cfg, rx_res, result_payload)
        except Exception as meta_err:
            logger.warning('write unified metadata failed for task %s: %s', task_id, meta_err)

        cb(100, '统一处方内核完成', 6)
        progress_manager.finish(task_id, result_payload)
        try:
            _sync_complete_async_task_ledger(task_id, result_payload)
        except Exception as persist_err:
            logger.warning('Task %s persist success hook failed: %s', task_id, persist_err)
            progress_manager.fail(task_id, '结果持久化失败，任务未完成。')
            raise
        # 写 result_metadata.json（统一接入协议）
        try:
            if out_dir and os.path.isdir(out_dir):
                meta = {
                    "algorithm_id": "satellite_fertilizer",
                    "algorithm_version": "0.1.0",
                    "task_id": task_id,
                    "status": "success",
                    "created_at": None,
                    "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "input_summary": {"image_path": os.path.basename(image_path or '')},
                    "result_summary": {k: v for k, v in result_payload.items() if not k.endswith('_abs') and k not in ('stats',)},
                    "metrics": result_payload.get('stats') or {},
                    "quality": {},
                    "files": {},
                    "warnings": [],
                }
                with open(os.path.join(out_dir, "result_metadata.json"), "w", encoding="utf-8") as _f:
                    json.dump(meta, _f, ensure_ascii=False)
                # Bypass write: alg schema
                _tif = result_payload.get('prescription_file') or ''
                _zip = result_payload.get('prescription_zip_file') or ''
                _artifacts = []
                if _tif and os.path.isfile(_tif):
                    _artifacts.append({
                        "type": "prescription_tif",
                        "file_name": os.path.basename(_tif),
                        "storage_uri": _tif,
                        "mime_type": "image/tiff",
                        "is_primary": True,
                    })
                if _zip and os.path.isfile(_zip):
                    _artifacts.append({
                        "type": "prescription_zip",
                        "file_name": os.path.basename(_zip),
                        "storage_uri": _zip,
                        "mime_type": "application/zip",
                    })
                bypass_complete_job(
                    alg_job_id,
                    algorithm_key="satellite_fertilizer_prescription",
                    task_id=task_id,
                    artifacts=_artifacts,
                    result_summary={
                        "output_dir": out_dir,
                        "index_type": result_payload.get("index_type"),
                        "mode": result_payload.get("mode"),
                    },
                    output_mode=result_payload.get("mode"),
                )
                try:
                    _summary = make_summary_json(
                        algorithm_key="satellite_fertilizer_prescription",
                        alg_job_id=alg_job_id,
                        external_task_id=task_id,
                        result_type="satellite_prescription",
                        output_mode=result_payload.get("mode"),
                        artifacts=_artifacts,
                    )
                    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as _sf:
                        json.dump(_summary, _sf, ensure_ascii=False)
                except Exception:
                    pass
        except Exception:
            pass

    except Exception as e:
        logger.exception('Task %s crashed', task_id)
        progress_manager.fail(task_id, str(e))
        try:
            _sync_fail_async_task_ledger(task_id, str(e))
        except Exception as persist_err:
            logger.warning('Task %s persist failure hook failed: %s', task_id, persist_err)
        bypass_fail_job(alg_job_id, error_message=str(e), error_code="TASK_CRASHED")
    finally:
        if not keep_input_file:
            try:
                if image_path and os.path.isfile(image_path):
                    os.remove(image_path)
            except Exception as cleanup_err:
                logger.warning('Task %s cleanup failed for %s: %s', task_id, image_path, cleanup_err)
        parent_dir = os.path.dirname(image_path or '')
        if parent_dir:
            base_name = os.path.basename(parent_dir)
            if base_name.startswith(('path_merge_', 'pending_')):
                try:
                    os.rmdir(parent_dir)
                except OSError:
                    pass


import logging
import os
import time
import uuid
from typing import Any, Callable
from urllib.parse import quote

from config.satellite_config import (
    get_output_base,
    get_output_url_prefix,
    get_tmp_root,
    load_satellite_runtime_settings,
)
from service.satellite_payload_helpers import download_url, output_rel
from algorithm.satellite.scene_mode import (
    build_actionable_explain,
    format_candidate_scenes_for_ui,
    merge_mode_decisions,
)


def _auto_stac_timeout_sec() -> int | None:
    val = load_satellite_runtime_settings().auto_stac_timeout_sec
    return val if val > 0 else None


def _auto_rx_timeout_sec() -> int | None:
    val = load_satellite_runtime_settings().auto_rx_timeout_sec
    return val if val > 0 else None


def _normalize_crop_type(crop_type: str) -> str:
    key = str(crop_type or 'rice').strip().lower()
    return key if key in {'rice', 'wheat'} else 'rice'


def _normalize_push_mode(mode: str) -> str:
    key = str(mode or 'local_qr').strip().lower()
    return key if key in {'local_qr', 'dji_cloud'} else 'local_qr'


def _external_base_url(payload: dict[str, Any]) -> str:
    base = str(payload.get('external_base_url') or os.environ.get('PUBLIC_BASE_URL') or '').strip().rstrip('/')
    return base or 'http://127.0.0.1:18088'


def _build_download_assets(
    *,
    execution_url: str,
    preview_url: str,
    render_url: str,
    package_url: str,
    mode: str,
) -> dict[str, Any]:
    mode_norm = str(mode or 'quantitative').strip().lower() or 'quantitative'
    return {
        'execution': {'url': execution_url or '', 'role': 'machine_execution'},
        'preview': {'url': preview_url or '', 'role': 'visual_preview'},
        'render': {'url': render_url or '', 'role': 'map_render'},
        'package': {'url': package_url or '', 'role': 'delivery_bundle'},
        'mode': mode_norm,
    }


def _build_quality_trace_payload(mode_decision: dict | None) -> dict:
    md = dict(mode_decision or {})
    return {
        'execution_state': md.get('execution_state'),
        'confidence': md.get('confidence'),
        'quantitative_score': md.get('quantitative_score'),
        'quantitative_score_adjusted': md.get('quantitative_score_adjusted'),
        'degrade_trigger': md.get('degrade_trigger'),
        'reasons': list(md.get('reasons') or []),
    }


def _normalize_execution_layer_payload(execution_layer: dict | None, crop_type: str) -> dict[str, Any]:
    layer = dict(execution_layer or {})
    layer.setdefault('crop_type', _normalize_crop_type(crop_type))
    return layer


def _run_with_timeout(timeout_sec: int | None, fn: Callable, *args, **kwargs):
    if timeout_sec and int(timeout_sec) > 0:
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(fn, *args, **kwargs)
            try:
                return fut.result(timeout=int(timeout_sec))
            except concurrent.futures.TimeoutError as exc:
                raise TimeoutError(
                    f'STAC_TIMEOUT|影像检索超时（超过 {int(timeout_sec)} 秒）。'
                    '请检查本机能否访问 STAC（默认 earth-search.aws.element84.com），'
                    '或调大 satellite.auto-stac-timeout-sec。'
                ) from exc
    return fn(*args, **kwargs)


def _qr_helpers():
    from service.satellite_download_service import (
        generate_qr_base64,
        register_task_download,
    )

    return generate_qr_base64, register_task_download


def run_task_auto_rx(task_id: str, payload: dict[str, Any], run_id: int | None = None) -> None:
    """RQ / in-process worker entrypoint for async auto RX（仅消息化 busi）。"""

    platform_task_id = str(payload.get("prescription_task_id") or "").strip() or None
    if not platform_task_id:
        raise ValueError("消息化卫星任务缺少 prescription_task_id")

    def cb(pct: int | None, msg: str, stage_idx: int | None = None) -> None:
        from common.algorithm_cancel_registry import raise_if_cancelled

        raise_if_cancelled(platform_task_id)
        progress_manager.update(task_id, progress=pct, message=msg, stage_idx=stage_idx)
        if platform_task_id:
            from common.algorithm_progress_bus import (
                TYPE_SATELLITE_PRESCRIPTION,
                publish_algorithm_event,
            )

            publish_algorithm_event(
                type=TYPE_SATELLITE_PRESCRIPTION,
                event="progress",
                platform_task_id=platform_task_id,
                algorithm_task_id=task_id,
                progress=pct,
                message=msg,
                stage=stage_idx,
                payload={"runId": str(run_id)} if run_id is not None else None,
            )

    uid = uuid.uuid4().hex
    tmp_root = os.fspath(get_tmp_root())
    os.makedirs(tmp_root, exist_ok=True)
    output_base = os.fspath(get_output_base())
    url_prefix = get_output_url_prefix()
    raw_tif_path = os.path.join(tmp_root, f'auto_stac_raw_{uid}.tif')
    rx_output_dir = os.path.join(output_base, 'auto_rx')
    os.makedirs(rx_output_dir, exist_ok=True)
    rx_tif_path = os.path.join(rx_output_dir, f'auto_RX_{uid}.tif')
    busi_task_dir: str | None = None

    # 消息化：产物落到 Java 下发的绝对 outputDir
    busi_output_dir = str(payload.get("output_dir") or "").strip()
    if platform_task_id:
        from service.satellite_busi_paths import (
            BUSI_OUTPUT_TIF,
            ensure_absolute_output_dir,
            task_home_from_output_dir,
        )

        if not busi_output_dir:
            raise ValueError("消息化卫星任务缺少 output_dir（须由 Java Facade 下发绝对 outputDir）")
        busi_out = ensure_absolute_output_dir(busi_output_dir)
        busi_home = task_home_from_output_dir(busi_out)
        rx_output_dir = os.fspath(busi_out)
        rx_tif_path = os.path.join(rx_output_dir, BUSI_OUTPUT_TIF)
        output_base = os.fspath(busi_home)
        busi_task_dir = os.fspath(busi_home)
        logger.info(
            '[AUTO_RX_ASYNC] busi output dir=%s tif=%s',
            rx_output_dir,
            rx_tif_path,
        )

    cb(3, '任务已受理，准备 Sentinel-2 检索...', 0)

    try:
        from service.canonical_algorithm_client import (
            run_satellite_auto as run_canonical_satellite_auto,
        )

        from service.farm_scope_postprocess import canonical_params
        rx_result = run_canonical_satellite_auto(canonical_params(payload), rx_output_dir, cb)
        stac_result = {
            'scene_info': rx_result.get('scene_metadata') or {},
            'candidate_scenes': rx_result.get('candidate_scenes') or [],
            'stac_perf': rx_result.get('stac_perf') or {},
        }
        requested_mode = str(rx_result.get('mode') or 'quantitative')
        scene_mode_decision = rx_result.get('mode_decision') or rx_result.get('decision') or {}
        logger.info(
            '[AUTO_RX_ASYNC] canonical execution complete task_id=%s source_commit=%s',
            task_id,
            (rx_result.get('canonical_execution') or {}).get('source_commit'),
        )
        cb(88, 'Canonical satellite result ready for Smart Rice business finalization...', 3)

        rel = output_rel(rx_result.get('output_file'), output_base)
        preview_rel = output_rel(rx_result.get('preview_file'), output_base)
        zip_rel = output_rel(rx_result.get('prescription_zip_path'), output_base)
        resolved_crop_type = rx_result.get('crop_type', _normalize_crop_type(str(payload.get('crop_type', 'rice'))))
        mode_decision = merge_mode_decisions(scene_mode_decision, rx_result.get('mode_decision') or {})
        selected_scene_id = str((stac_result.get('scene_info') or {}).get('id') or '')
        candidate_scenes_ui = format_candidate_scenes_for_ui(
            stac_result.get('candidate_scenes') or [],
            selected_scene_id=selected_scene_id,
        )
        actionable_explain = build_actionable_explain(mode_decision, candidate_scenes_ui)
        push_mode_resolved = _normalize_push_mode(str(payload.get('push_mode', 'local_qr')))
        drone_sn_val = str(payload.get('drone_sn') or '').strip()
        qr_code_base64 = ''
        download_task_url = ''
        push_message = ''
        base_url = _external_base_url(payload)

        if push_mode_resolved == 'dji_cloud':
            if not drone_sn_val:
                raise ValueError('PARAM_INVALID|云端推送必须填写无人机编号 drone_sn。')
            push_message = f'处方图已生成，云端推送任务已受理（飞机编号: {drone_sn_val}）。'
        else:
            zip_abs = str(rx_result.get('prescription_zip_path') or '').strip()
            if zip_abs and os.path.isfile(zip_abs):
                generate_qr_base64, register_task_download = _qr_helpers()
                qr_task_id = register_task_download(zip_abs)
                download_task_url = f'{base_url}/download_task/{qr_task_id}'
            elif rel:
                download_task_url = f'{base_url}{download_url(rel, url_prefix)}'
            if download_task_url:
                generate_qr_base64, _ = _qr_helpers()
                qr_code_base64 = f'data:image/png;base64,{generate_qr_base64(download_task_url)}'
                push_message = '处方图已生成！请使用带屏遥控器扫码下载。'

        final_mode = str(mode_decision.get('final_mode', rx_result.get('mode', requested_mode))).strip().lower()
        exec_url = download_url(rel, url_prefix)
        preview_url = download_url(preview_rel, url_prefix) if preview_rel else exec_url
        render_url = exec_url if final_mode == 'qualitative' else preview_url
        download_assets = _build_download_assets(
            execution_url=exec_url,
            preview_url=preview_url,
            render_url=render_url,
            package_url=download_url(zip_rel, url_prefix),
            mode=final_mode,
        )

        response_data: dict[str, Any] = {
            'message': '智能检索与处方生成成功',
            'scene_metadata': stac_result.get('scene_info') or {},
            'candidate_scenes': candidate_scenes_ui,
            'stac_perf': stac_result.get('stac_perf') or {},
            'mode_decision': mode_decision,
            'decision': mode_decision,
            'quality_trace': _build_quality_trace_payload(mode_decision),
            'actionable_explain': actionable_explain,
            'mode': final_mode,
            'allow_quant': bool(rx_result.get('allow_quant', True)),
            'crop_type': resolved_crop_type,
            'statistics': rx_result.get('statistics') or {},
            'nitrogen_statistics': rx_result.get('nitrogen_statistics') or {},
            'recommendation_summary': rx_result.get('recommendation_summary') or {},
            'recommendation_units': rx_result.get('recommendation_units') or {},
            'crop_strategy': rx_result.get('crop_strategy') or '',
            'primary_index_policy': rx_result.get('primary_index_policy') or {},
            'agronomy_config_version': rx_result.get('agronomy_config_version'),
            'agronomy_threshold_snapshot': rx_result.get('agronomy_threshold_snapshot') or {},
            'crop_calibration': rx_result.get('crop_calibration') or {},
            'region_code': rx_result.get('region_code') or (rx_result.get('agronomy_threshold_snapshot') or {}).get('region_code'),
            'prescription_semantics': rx_result.get('prescription_semantics') or {},
            'diagnosis_layer': rx_result.get('diagnosis_layer') or {},
            'execution_layer': _normalize_execution_layer_payload(rx_result.get('execution_layer') or {}, resolved_crop_type),
            'prescription_file': rel,
            'prescription_url': exec_url,
            'prescription_download_url': exec_url,
            'prescription_zip_file': zip_rel,
            'prescription_zip_url': download_url(zip_rel, url_prefix),
            'preview_download_url': preview_url,
            'render_download_url': render_url,
            'download_assets': download_assets,
            'index_type': rx_result.get('index_type', 'NDRE'),
            'push_mode': push_mode_resolved,
            'drone_sn': drone_sn_val,
            'push_message': push_message,
            'download_task_url': download_task_url,
            'qr_code_base64': qr_code_base64,
            'legend_config': rx_result.get('legend_config') or {},
            'canonical_execution': rx_result.get('canonical_execution') or {},
            'scientific_validity': rx_result.get('scientific_validity') or {},
            'tool_result_envelope': rx_result.get('tool_result_envelope') or {},
            'artifacts': rx_result.get('artifacts') or [],
            'satellite_source_provenance': _satellite_source_provenance(rx_result),
            'satellite_result_provenance_gap': _satellite_result_provenance_gap(rx_result),
        }
        if run_id is not None:
            response_data['runId'] = str(run_id)

        if run_id is not None:
            from service.satellite_runs_service import (
                attach_map_service_to_response,
            )

            if not platform_task_id:
                raise ValueError("消息化卫星任务缺少 prescription_task_id，拒绝无平台任务的 WMS/账本路径")
            cb(96, '正在发布 WMS 地图服务...', 3)
            resolve_auto_rx_wms_publisher(platform_task_id)  # 校验须有 ptid
            from service.satellite_busi_wms_service import publish_busi_satellite_wms

            tif_abs = str(rx_result.get('output_file') or rx_tif_path or '').strip()
            from service.farm_scope_postprocess import mask_prescription_raster
            response_data['serviceAreaValidation'] = mask_prescription_raster(tif_abs, payload)
            map_service = publish_busi_satellite_wms(
                run_id=int(run_id),
                tif_abs=tif_abs,
                response_data=response_data,
            )
            attach_map_service_to_response(response_data, map_service)

        # 专题图 + PDF（失败不阻断）；文件名对齐 busi 白名单
        try:
            from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
            from service.satellite_busi_legend import build_satellite_dose_legend_config

            art_dir = str(rx_output_dir or "").strip() or (
                str(Path(busi_task_dir) / "output") if busi_task_dir else ""
            )
            if art_dir:
                art_payload = dict(response_data)
                if platform_task_id:
                    art_payload["platform_task_id"] = str(platform_task_id)
                art = ensure_satellite_display_artifacts(
                    output_dir=art_dir,
                    response_data=art_payload,
                    fertilizer_abs=str(rx_result.get("output_file") or rx_tif_path or "").strip() or None,
                )
                thematic = art.get("thematic_files") or []
                if thematic:
                    response_data["thematic_files"] = thematic
                if art.get("pdf_file"):
                    response_data["pdf_file"] = art["pdf_file"]
                if art.get("display_artifacts"):
                    response_data["display_artifacts"] = art["display_artifacts"]
            # 成功响应带回带量 legend，供 Java summary / FE 兜底
            response_data["legend_config"] = build_satellite_dose_legend_config(response_data)
        except Exception as art_exc:
            logger.exception(
                "[AUTO_RX_ASYNC] display artifacts failed (non-blocking) task_id=%s: %s",
                task_id,
                art_exc,
            )

        cb(100, '处方生成已完成', 3)
        from common.algorithm_cancel_registry import raise_if_cancelled

        raise_if_cancelled(platform_task_id)
        if busi_task_dir and str(rx_output_dir or "").strip():
            response_data["output_dir"] = str(rx_output_dir)
        progress_manager.finish(task_id, response_data)
        if platform_task_id:
            finalize_busi_auto_rx_success(
                platform_task_id=platform_task_id,
                algorithm_task_id=task_id,
                run_id=run_id,
                response_data=response_data,
                output_dir=str(rx_output_dir or "").strip() or None,
                busi_task_dir=busi_task_dir,
            )

    except Exception as exc:
        from common.algorithm_cancel_registry import AlgorithmCancelled, finish_cancelled

        if isinstance(exc, AlgorithmCancelled) and platform_task_id:
            logger.info('[AUTO_RX_ASYNC] cancelled task_id=%s platformTaskId=%s', task_id, platform_task_id)
            try:
                progress_manager.fail(task_id, 'cancelled')
            except Exception:
                pass
            finish_cancelled(
                platform_task_id=platform_task_id,
                algorithm_type="satellite_prescription",
                algorithm_task_id=task_id,
                run_id=run_id,
            )
            return

        logger.exception('[AUTO_RX_ASYNC] task failed task_id=%s: %s', task_id, exc)
        msg = str(exc)
        if '|' in msg and msg.split('|', 1)[0].isupper():
            msg = msg.split('|', 1)[1]
        progress_manager.fail(task_id, msg)
        if run_id is not None:
            code = 'INTERNAL_ERROR'
            if isinstance(exc, ValueError) and '|' in str(exc):
                code = str(exc).split('|', 1)[0]
            if platform_task_id:
                from service.satellite_busi_message_service import _persist_busi_finish

                _persist_busi_finish(
                    run_id=run_id,
                    status="failed",
                    error_summary={"message": msg, "stage": "pipeline", "code": code},
                )
        if platform_task_id:
            from common.algorithm_progress_bus import (
                TYPE_SATELLITE_PRESCRIPTION,
                publish_algorithm_event,
            )

            publish_algorithm_event(
                type=TYPE_SATELLITE_PRESCRIPTION,
                event="failed",
                platform_task_id=platform_task_id,
                algorithm_task_id=task_id,
                message=msg,
                payload={"runId": str(run_id) if run_id is not None else None},
            )
    finally:
        from common.algorithm_cancel_registry import clear as clear_cancel

        if platform_task_id:
            clear_cancel(platform_task_id)

        release_auto_rx_slot(task_id)
        try:
            if os.path.exists(raw_tif_path):
                os.remove(raw_tif_path)
        except Exception:
            pass

# --- snapshot helpers ---
import os
from typing import Any, Callable


def build_input_snapshot(req: Any, *, normalize_crop_type: Callable[[str], str]) -> dict[str, Any]:
    crop_type = normalize_crop_type(getattr(req, 'crop_type', 'rice'))
    return {
        'aoi_geojson': getattr(req, 'aoi_geojson', None),
        'date_start': getattr(req, 'date_start', None),
        'date_end': getattr(req, 'date_end', None),
        'max_cloud_cover': getattr(req, 'max_cloud_cover', None),
        'target_fertilization_date': getattr(req, 'target_fertilization_date', None),
        'max_scene_age_days': getattr(req, 'max_scene_age_days', None),
        'qualitative_cloud_threshold': getattr(req, 'qualitative_cloud_threshold', None),
        'preferred_scene_id': getattr(req, 'preferred_scene_id', None),
        'fertilizer': {
            'type': getattr(req, 'fertilizer_type', None),
            'nitrogen_percent': getattr(req, 'nitrogen_percent', None),
            'Ns': getattr(req, 'Ns', None),
            'R_product': getattr(req, 'R_product', None),
            'DAT': getattr(req, 'DAT', None),
        },
        'crop_type': crop_type,
        'region_code': getattr(req, 'region_code', None),
        'push_mode': getattr(req, 'push_mode', None),
        'drone_sn': getattr(req, 'drone_sn', None),
        'data_source': 'auto',
    }


# 轻量收尾 / 快照：见 satellite_busi_finalize（单测勿直接 import 本模块以免拉起 geopandas）
from service.satellite_busi_finalize import (  # noqa: E402
    build_outputs_index,
    build_result_snapshot,
    finalize_busi_auto_rx_success,
    resolve_auto_rx_wms_publisher,
)

def _ledger_safe_size(path: str | None) -> int | None:
    if not path or not os.path.isfile(path):
        return None
    try:
        return os.path.getsize(path)
    except OSError:
        return None


def build_run_output_rows(
    *,
    run_id: int,
    next_output_id: Callable[[], int],
    response_data: dict[str, Any],
    rx_result: dict[str, Any],
    output_base: str,
    output_rel_fn: Callable[[str | None], str],
    selected_scene_id: str,
    final_mode: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def _append_row(
        *,
        storage_role: str,
        abs_path: str | None,
        is_primary: bool = False,
        cog_path_abs: str | None = None,
        extra_meta: dict[str, Any] | None = None,
    ) -> None:
        if not abs_path or not os.path.isfile(abs_path):
            return
        rel_path = output_rel_fn(abs_path)
        meta = {
            'source_scene_id': selected_scene_id,
            'rx_mode': final_mode,
        }
        if extra_meta:
            meta.update(extra_meta)
        rows.append(
            {
                'output_id': next_output_id(),
                'run_id': run_id,
                'storage_role': storage_role,
                'file_path_abs': abs_path,
                'file_path_rel': rel_path or None,
                'cog_path_abs': cog_path_abs,
                'mime_type': 'image/tiff' if storage_role != 'zip_bundle' else 'application/zip',
                'size_bytes': _ledger_safe_size(abs_path),
                'is_primary': is_primary,
                'georeference': {},
                'file_meta': meta,
            }
        )

    prescription_abs = str(rx_result.get('output_file') or '').strip() or None
    preview_abs = str(rx_result.get('preview_file') or '').strip() or None
    zip_abs = str(rx_result.get('prescription_zip_path') or '').strip() or None

    _append_row(
        storage_role='prescription_map',
        abs_path=prescription_abs,
        is_primary=True,
        cog_path_abs=prescription_abs,
    )
    _append_row(
        storage_role='prescription_preview',
        abs_path=preview_abs,
        cog_path_abs=preview_abs,
    )
    _append_row(
        storage_role='zip_bundle',
        abs_path=zip_abs,
        extra_meta={'path_rel': response_data.get('prescription_zip_file')},
    )

    render_rel = response_data.get('prescription_file')
    if final_mode != 'qualitative' and response_data.get('preview_download_url'):
        render_rel = None
    if render_rel and prescription_abs and preview_abs and render_rel != output_rel_fn(prescription_abs):
        render_abs = os.path.join(output_base, str(render_rel).lstrip('/\\')) if render_rel else None
        if render_abs and os.path.isfile(render_abs) and render_abs not in {prescription_abs, preview_abs}:
            _append_row(storage_role='cog_render', abs_path=render_abs, cog_path_abs=render_abs)

    return rows


def build_ui_hint(response_data: dict[str, Any], *, selected_scene_id: str) -> dict[str, Any]:
    return {
        'selected_scene_id': selected_scene_id or str((response_data.get('scene_metadata') or {}).get('id') or ''),
    }


def build_upload_input_snapshot(
    *,
    params: dict[str, Any],
    task_id: str,
    upload_mode: str,
    image_path: str | None = None,
    path_mode_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        'data_source': 'upload',
        'upload_mode': upload_mode,
        'task_id': task_id,
        'image_path': image_path,
        'path_mode': path_mode_meta or {},
        'fertilizer': {
            'type': params.get('fertilizer_type'),
            'nitrogen_percent': params.get('nitrogen_percent'),
            'Ns': params.get('Ns'),
            'R_product': params.get('R_product'),
            'DAT': params.get('DAT'),
        },
        'crop_type': params.get('crop_type'),
        'region_code': params.get('region_code'),
        'output_root': params.get('output_root'),
        'output_mode': params.get('output_mode'),
        'band_mapping': params.get('band_mapping'),
        'crop_geojson': params.get('crop_geojson'),
    }


def build_task_response_data(
    result_payload: dict[str, Any],
    *,
    output_base: str,
    output_url_prefix: str,
) -> dict[str, Any]:
    from common.output_paths import download_url, output_rel

    rel = output_rel(result_payload.get('prescription_file'), output_base)
    zip_rel = output_rel(result_payload.get('prescription_zip_file'), output_base)
    exec_url = download_url(rel, output_url_prefix)
    zip_url = download_url(zip_rel, output_url_prefix)
    final_mode = str(result_payload.get('mode') or 'quantitative').strip().lower()

    return {
        'message': result_payload.get('message'),
        'mode': final_mode,
        'mode_decision': result_payload.get('mode_decision') or {},
        'decision': result_payload.get('mode_decision') or {},
        'statistics': result_payload.get('statistics') or {},
        'allow_quant': bool(result_payload.get('allow_quant', True)),
        'crop_type': result_payload.get('crop_type'),
        'index_type': result_payload.get('index_type', 'NDRE'),
        'crop_strategy': result_payload.get('crop_strategy') or '',
        'primary_index_policy': result_payload.get('primary_index_policy') or {},
        'agronomy_config_version': result_payload.get('agronomy_config_version'),
        'agronomy_threshold_snapshot': result_payload.get('agronomy_threshold_snapshot') or {},
        'crop_calibration': result_payload.get('crop_calibration') or {},
        'region_code': result_payload.get('region_code'),
        'diagnosis_layer': result_payload.get('diagnosis_layer') or {},
        'execution_layer': result_payload.get('execution_layer') or {},
        'prescription_semantics': result_payload.get('prescription_semantics') or {},
        'prescription_file': rel,
        'prescription_url': exec_url,
        'prescription_download_url': exec_url,
        'prescription_zip_file': zip_rel,
        'prescription_zip_url': zip_url,
        'task_id': result_payload.get('task_id'),
        'output_dir': result_payload.get('output_subdir') or result_payload.get('output_dir'),
        'scene_metadata': result_payload.get('scene_metadata') or {},
        'canonical_execution': result_payload.get('canonical_execution') or {},
        'scientific_validity': result_payload.get('scientific_validity') or {},
        'satellite_source_provenance': result_payload.get('satellite_source_provenance') or {},
        'satellite_result_provenance_gap': result_payload.get('satellite_result_provenance_gap') or {},
    }


# --- ledger: service 直调 dao（无 Persistence 门面）---
from typing import Callable

from exception import BusinessException
from model.enums.error_code import ErrorCode
from dao import satellite_analysis_run_dao as _sat_run_dao
from dao import satellite_run_output_dao as _sat_output_dao
from common.snowflake_id import next_snowflake_id
from config.deps import is_pg_available, open_isolated_session, open_session
from common.output_paths import output_rel as _ledger_output_rel


def _sat_persist_required() -> bool:
    return load_satellite_runtime_settings().persist_required


def _sat_require_pg() -> None:
    if not is_pg_available():
        raise BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, "PostgreSQL 不可用，无法写入任务账本。")


async def _complete_async_task_ledger(
    *,
    task_id: str,
    result_payload: dict[str, Any],
    isolated_pg: bool = False,
) -> None:
    _sat_require_pg()
    base = str(get_output_base())
    prefix = str(get_output_url_prefix())
    response_data = build_task_response_data(result_payload, output_base=base, output_url_prefix=prefix)
    rel_fn = lambda path: _ledger_output_rel(path, base)
    rx_result = {
        "output_file": result_payload.get("prescription_file"),
        "preview_file": result_payload.get("preview_file"),
        "prescription_zip_path": result_payload.get("prescription_zip_file"),
    }
    final_mode = str(response_data.get("mode") or "quantitative").strip().lower()
    session_factory = open_isolated_session if isolated_pg else open_session
    try:
        async with session_factory() as session:
            if session is None:
                raise BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, "PostgreSQL session 不可用。")
            async with session.begin():
                entity = await _sat_run_dao.get_by_progress_external_task_id(session, task_id=task_id)
                if entity is None:
                    return
                row = entity.to_row_dict()
                if str(row.get("status") or "").lower() == "succeeded":
                    return
                run_id = int(entity.run_id)
                result_snapshot = build_result_snapshot(response_data)
                outputs_index = build_outputs_index(response_data)
                ui_hint = build_ui_hint(response_data, selected_scene_id="")
                output_rows = build_run_output_rows(
                    run_id=run_id,
                    next_output_id=next_snowflake_id,
                    response_data=response_data,
                    rx_result=rx_result,
                    output_base=base,
                    output_rel_fn=rel_fn,
                    selected_scene_id="",
                    final_mode=final_mode,
                )
                await _sat_run_dao.mark_succeeded(
                    session,
                    run_id=run_id,
                    result_snapshot=result_snapshot,
                    candidates=[],
                    outputs_index=outputs_index,
                    ui_hint=ui_hint,
                )
                await _sat_output_dao.insert_outputs(session, run_id=run_id, outputs=output_rows)
    except BusinessException:
        raise
    except Exception as exc:
        _module_logger.error("[ASYNC_RX] persist success failed task_id=%s: %s", task_id, exc)
        if _sat_persist_required():
            raise BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, "任务账本更新失败。") from exc


async def _fail_async_task_ledger(
    *,
    task_id: str,
    message: str,
    code: str = "TASK_FAILED",
    stage: str = "task",
    isolated_pg: bool = False,
) -> None:
    _sat_require_pg()
    error_summary = {"code": str(code).upper(), "message": message, "stage": stage}
    session_factory = open_isolated_session if isolated_pg else open_session
    try:
        async with session_factory() as session:
            if session is None:
                raise BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, "PostgreSQL session 不可用。")
            async with session.begin():
                entity = await _sat_run_dao.get_by_progress_external_task_id(session, task_id=task_id)
                if entity is None:
                    return
                run_id = int(entity.run_id)
                await _sat_run_dao.mark_failed(session, run_id=run_id, error_summary=error_summary)
    except BusinessException:
        raise
    except Exception as exc:
        _module_logger.error("[ASYNC_RX] persist failure failed task_id=%s: %s", task_id, exc)
        if _sat_persist_required():
            raise BusinessException.of(ErrorCode.STORAGE_UNAVAILABLE, "任务失败账本更新失败。") from exc


def _sync_complete_async_task_ledger(task_id: str, result_payload: dict[str, Any]) -> None:
    try:
        asyncio.run(_complete_async_task_ledger(task_id=task_id, result_payload=result_payload, isolated_pg=True))
    except Exception as exc:
        _module_logger.error("[ASYNC_RX] persist_task_success hook failed task_id=%s: %s", task_id, exc)
        if _sat_persist_required():
            raise


def _sync_fail_async_task_ledger(task_id: str, message: str) -> None:
    try:
        asyncio.run(_fail_async_task_ledger(task_id=task_id, message=message, isolated_pg=True))
    except Exception as exc:
        _module_logger.error("[ASYNC_RX] persist_task_failure hook failed task_id=%s: %s", task_id, exc)
        if _sat_persist_required():
            raise
