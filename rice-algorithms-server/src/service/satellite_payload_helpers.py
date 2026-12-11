"""Payload / download / quality-trace helpers for satellite routes."""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable

from config.agronomy_config import normalize_crop_type
from algorithm.satellite.scene_mode import (
    build_actionable_explain as scene_build_actionable_explain,
    choose_rx_mode_from_scene as scene_choose_rx_mode_from_scene,
    format_candidate_scenes_for_ui as scene_format_candidate_scenes_for_ui,
    merge_mode_decisions as scene_merge_mode_decisions,
)


def make_payload_helpers(
    *,
    output_base_str: str,
    output_url_prefix: str,
    logger: logging.Logger,
) -> dict[str, Callable[..., Any]]:
    """Build bound helper callables used across route registration."""

    def build_manifest_index(result: dict | None):
        return svc_build_manifest_index(result, logger=logger)

    def output_abs(path: str | None) -> str:
        return svc_output_abs(path)

    def output_rel(path: str | None) -> str:
        return svc_output_rel(path, output_base_str)

    def download_url(rel: str | None) -> str:
        return svc_download_url(rel, output_url_prefix)

    def collect_download_payload(result: dict[str, Any]):
        return svc_collect_download_payload(
            result,
            output_base_str=output_base_str,
            output_url_prefix=output_url_prefix,
            logger=logger,
        )

    def normalize_quality_trace(raw: dict | None) -> dict:
        src = dict(raw or {})
        return {
            'execution_state': src.get('execution_state'),
            'confidence': str(src.get('confidence') or '').strip().lower() or None,
            'quantitative_score': src.get('quantitative_score'),
            'quantitative_score_adjusted': src.get('quantitative_score_adjusted'),
            'reasons': list(src.get('reasons') or []),
        }

    def build_quality_trace_payload(mode_decision: dict | None) -> dict:
        md = dict(mode_decision or {})
        return {
            'execution_state': md.get('execution_state'),
            'confidence': md.get('confidence'),
            'quantitative_score': md.get('quantitative_score'),
            'quantitative_score_adjusted': md.get('quantitative_score_adjusted'),
            'degrade_trigger': md.get('degrade_trigger'),
            'reasons': list(md.get('reasons') or []),
        }

    def build_download_assets(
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

    def resolve_quality_trace_for_report(result: dict, out_dir_abs: str) -> dict:
        mode_decision = result.get('mode_decision') if isinstance(result.get('mode_decision'), dict) else None
        if mode_decision:
            qt = normalize_quality_trace(mode_decision)
            if any(v is not None and v != [] for v in qt.values()):
                qt['source'] = 'result.mode_decision'
                return qt

        direct_qt = result.get('quality_trace') if isinstance(result.get('quality_trace'), dict) else None
        if direct_qt:
            qt = normalize_quality_trace(direct_qt)
            if any(v is not None and v != [] for v in qt.values()):
                qt['source'] = 'result.quality_trace'
                return qt

        if out_dir_abs:
            meta_path = os.path.join(out_dir_abs, 'metadata.json')
            if os.path.isfile(meta_path):
                try:
                    with open(meta_path, 'r', encoding='utf-8') as f:
                        meta = json.load(f)
                    meta_qt = meta.get('quality_trace') if isinstance(meta, dict) else None
                    if isinstance(meta_qt, dict):
                        qt = normalize_quality_trace(meta_qt)
                        if any(v is not None and v != [] for v in qt.values()):
                            qt['source'] = 'metadata.quality_trace'
                            return qt
                except (OSError, ValueError, TypeError) as e:
                    logger.warning('读取 report quality_trace 失败: %s', e)

        return {}

    def validate_report_info(rep_info, context: str = ''):
        if not isinstance(rep_info, dict):
            if context:
                logger.warning('report info invalid (%s): %r', context, rep_info)
            return None
        report_path = rep_info.get('report_path') or rep_info.get('pdf_path')
        if not report_path or not isinstance(report_path, str):
            if context:
                logger.warning('report path missing (%s): %r', context, rep_info)
            return None
        if not os.path.exists(report_path):
            if context:
                logger.warning('report path not found (%s): %s', context, report_path)
            return None
        rep_info['report_path'] = report_path
        return rep_info

    def rx_download_url_from_path(path: str | None) -> str:
        if not path:
            return ''
        name = os.path.basename(str(path).strip())
        return f'/api/rx-download/{name}' if name else ''

    def normalize_push_mode(raw: Any) -> str:
        mode = str(raw or 'local_qr').strip().lower()
        return mode if mode in ('local_qr', 'dji_cloud') else 'local_qr'

    def build_dynamic_zone_legend(zone_count: int, crop_type: str) -> list[dict[str, Any]]:
        count = max(3, int(zone_count))
        crop_key = normalize_crop_type(crop_type)
        colors = ['#27ae60', '#2ecc71', '#f1c40f', '#e67e22', '#e74c3c']
        if count <= 3:
            labels = ['低', '中', '高'] if crop_key == 'rice' else ['偏低', '正常', '偏高']
        else:
            labels = ['很低', '偏低', '正常', '偏高', '很高']
        legend: list[dict[str, Any]] = []
        for idx in range(1, count + 1):
            lid = idx if idx <= len(labels) else len(labels)
            cid = idx if idx <= len(colors) else len(colors)
            legend.append(
                {
                    'id': int(idx),
                    'name': f'zone_{int(idx)}',
                    'label': str(labels[lid - 1]),
                    'color': str(colors[cid - 1]),
                }
            )
        return legend

    def normalize_execution_layer_payload(execution_layer: dict | None, crop_type: str) -> dict[str, Any]:
        layer = dict(execution_layer or {})
        zone_count = max(3, int(layer.get('zone_count') or 3))
        zone_labels = dict(layer.get('zone_labels') or {})
        if len(zone_labels) < zone_count:
            zone_labels = {str(item['id']): item['label'] for item in build_dynamic_zone_legend(zone_count, crop_type)}
        layer['zone_count'] = int(zone_count)
        layer['zone_labels'] = zone_labels
        layer['zone_legend'] = build_dynamic_zone_legend(zone_count, crop_type)
        return layer

    def external_base_url(request) -> str:
        base = str(os.environ.get('PUBLIC_BASE_URL') or '').strip().rstrip('/')
        if base:
            return base
        return str(request.base_url).rstrip('/')

    def choose_rx_mode_from_scene(scene_info: dict, **kwargs):
        return scene_choose_rx_mode_from_scene(scene_info=scene_info, **kwargs)

    def merge_mode_decisions(scene_decision: dict | None, engine_decision: dict | None) -> dict:
        return scene_merge_mode_decisions(scene_decision=scene_decision, engine_decision=engine_decision)

    def build_actionable_explain(mode_decision: dict | None, candidate_scenes: list[dict] | None = None) -> dict:
        return scene_build_actionable_explain(mode_decision=mode_decision, candidate_scenes=candidate_scenes)

    def format_candidate_scenes_for_ui(candidate_scenes: list[dict] | None, selected_scene_id: str | None) -> list[dict]:
        return scene_format_candidate_scenes_for_ui(candidate_scenes=candidate_scenes, selected_scene_id=selected_scene_id)

    return {
        'build_manifest_index': build_manifest_index,
        'output_abs': output_abs,
        'output_rel': output_rel,
        'download_url': download_url,
        'collect_download_payload': collect_download_payload,
        'build_quality_trace_payload': build_quality_trace_payload,
        'build_download_assets': build_download_assets,
        'resolve_quality_trace_for_report': resolve_quality_trace_for_report,
        'validate_report_info': validate_report_info,
        'rx_download_url_from_path': rx_download_url_from_path,
        'normalize_push_mode': normalize_push_mode,
        'normalize_execution_layer_payload': normalize_execution_layer_payload,
        'external_base_url': external_base_url,
        'choose_rx_mode_from_scene': choose_rx_mode_from_scene,
        'merge_mode_decisions': merge_mode_decisions,
        'build_actionable_explain': build_actionable_explain,
        'format_candidate_scenes_for_ui': format_candidate_scenes_for_ui,
    }


import json
import os
from typing import Any, cast

from common.output_paths import download_url, output_abs, output_rel


def _to_entry(name: str, value: Any) -> dict | None:
    if not name:
        return None
    if isinstance(value, dict):
        entry = dict(value)
        entry.setdefault('name', name)
        if not entry.get('path') and entry.get('abs'):
            entry['path'] = entry.get('abs')
        return entry
    if isinstance(value, str):
        return {'name': name, 'path': value}
    return None


def _apply_manifest_aliases(index: dict[str, dict]) -> dict[str, dict]:
    alias_pairs = [
        ('crop_n_requirement_tif', 'rice_n_requirement_tif'),
        ('crop_fertilizer_prescription_tif', 'rice_fertilizer_prescription_tif'),
        ('crop_fertilizer_prescription_tif_quick', 'rice_fertilizer_prescription_tif_quick'),
        ('crop_fertilizer_prescription_tif_gq', 'rice_fertilizer_prescription_tif_gq'),
        ('crop_fertilizer_prescription_tif_10mb', 'rice_fertilizer_prescription_tif_10mb'),
    ]
    for new_key, old_key in alias_pairs:
        if new_key not in index and old_key in index:
            index[new_key] = dict(index[old_key])
            index[new_key]['name'] = new_key
        if old_key not in index and new_key in index:
            index[old_key] = dict(index[new_key])
            index[old_key]['name'] = old_key
    return index


def build_manifest_index(result: dict | None, logger=None) -> tuple[dict[str, dict], dict[str, Any]]:
    result = result or {}
    stats = result.get('stats') or {}

    manifest_raw = result.get('outputs') or stats.get('outputs') or []
    index: dict[str, dict] = {}

    if isinstance(manifest_raw, dict):
        for name, value in manifest_raw.items():
            entry = _to_entry(str(name), value)
            if entry:
                index[str(name)] = entry
        return _apply_manifest_aliases(index), stats

    if isinstance(manifest_raw, (list, tuple)):
        for i, item in enumerate(manifest_raw):
            if isinstance(item, dict):
                name = str(item.get('name') or item.get('key') or '').strip()
                if not name:
                    p = str(item.get('path') or item.get('abs') or '').strip()
                    if p:
                        name = os.path.splitext(os.path.basename(p))[0] or f'output_{i}'
                entry = _to_entry(name, item)
                if entry:
                    index[name] = entry
            elif isinstance(item, str):
                p = item.strip()
                if not p:
                    continue
                name = os.path.splitext(os.path.basename(p))[0] or f'output_{i}'
                index[name] = {'name': name, 'path': p}
            else:
                if logger:
                    logger.warning('忽略未知 outputs 项类型: %s', type(item).__name__)
        return _apply_manifest_aliases(index), stats

    if logger:
        logger.warning('outputs 结构非法，期望 list/dict，实际=%s', type(manifest_raw).__name__)
    return _apply_manifest_aliases(index), stats


def load_manifest_index_from_metadata(out_dir: str, logger=None) -> dict[str, dict]:
    meta_path = os.path.join(out_dir, 'metadata.json')
    if not os.path.isfile(meta_path):
        return {}
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
    except (OSError, ValueError, TypeError) as e:
        if logger:
            logger.warning('metadata.json 加载失败: %s (%s)', meta_path, e)
        return {}
    idx, _stats = build_manifest_index(meta, logger=logger)
    return idx


def _manifest_abs(index: dict[str, dict], name: str, fallback: str | None = None) -> str:
    entry = index.get(name)
    abs_path = entry.get('path') if entry else None
    return output_abs(abs_path or fallback)


def _manifest_rel(index: dict[str, dict], name: str, output_base_str: str, fallback: str | None = None) -> str:
    entry = index.get(name)
    abs_path = entry.get('path') if entry else None
    rel = output_rel(abs_path, output_base_str) if abs_path else ''
    if rel:
        return rel
    if fallback:
        if os.path.isabs(str(fallback)):
            return output_rel(str(fallback), output_base_str)
        return str(fallback).replace('\\', '/')
    return ''


def manifest_rel_from_index(
    index: dict[str, dict],
    name: str,
    *,
    output_base_str: str,
    fallback: str | None = None,
) -> str:
    """Public helper: resolve one manifest entry to rel path with fallback."""
    return _manifest_rel(index, name, output_base_str=output_base_str, fallback=fallback)


def resolve_manifest_rel_from_metadata(
    out_dir: str,
    names: list[str] | tuple[str, ...],
    *,
    logger=None,
) -> str:
    """Load metadata manifest and return the first matched relative path in `out_dir`."""
    if not out_dir or not names:
        return ''
    manifest_index = load_manifest_index_from_metadata(out_dir, logger=logger)
    for name in names:
        rel = _manifest_rel(manifest_index, str(name), output_base_str=out_dir)
        if rel:
            return rel
    return ''


def resolve_sr_result_links(
    result_paths: dict[str, Any],
    *,
    output_base_str: str,
    output_url_prefix: str,
) -> dict[str, str]:
    """Resolve SR/vector outputs to rel paths and public URLs under OUTPUT_BASE."""
    result_paths = dict(result_paths or {})
    sr_tif_rel = output_rel(str(result_paths.get('sr_tif_path') or ''), output_base_str)
    shp_rel = output_rel(str(result_paths.get('boundary_shp_path') or ''), output_base_str)
    geojson_rel = output_rel(str(result_paths.get('boundary_geojson_path') or ''), output_base_str)
    diag_geojson_rel = output_rel(str(result_paths.get('diagnostic_geojson_path') or ''), output_base_str)
    return {
        'sr_tif_rel': sr_tif_rel,
        'shp_rel': shp_rel,
        'geojson_rel': geojson_rel,
        'diag_geojson_rel': diag_geojson_rel,
        'sr_tif_url': download_url(sr_tif_rel, output_url_prefix),
        'geojson_url': download_url(geojson_rel, output_url_prefix),
        'diag_geojson_url': download_url(diag_geojson_rel, output_url_prefix),
        'shp_url': download_url(shp_rel, output_url_prefix),
    }


def collect_shapefile_sidecar_rels(output_dir: str, boundary_shp_path: str | None) -> list[str]:
    """Collect one shapefile dataset (*.shp + sidecars) as rel paths under output_dir."""
    shp_path = str(boundary_shp_path or '').strip()
    if not shp_path:
        return []
    shp_base = os.path.splitext(os.path.basename(shp_path))[0]
    rels = [
        fn.replace('\\', '/')
        for fn in os.listdir(output_dir)
        if fn.startswith(shp_base + '.') and not fn.lower().endswith('.geojson')
    ]
    return sorted(set(rels))


def collect_download_payload(
    result: dict[str, Any],
    *,
    output_base_str: str,
    output_url_prefix: str,
    logger=None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    manifest_index, stats = build_manifest_index(result, logger=logger)

    out_dir = result.get('output_dir') or stats.get('output_dir') or ''
    out_dir_abs = output_abs(out_dir) if out_dir else ''
    out_dir_rel = output_rel(out_dir_abs, output_base_str) if out_dir_abs else ''
    out_dir_url = download_url(out_dir_rel, output_url_prefix) if out_dir_rel else ''
    out_dir_public = out_dir_rel or (out_dir.replace('\\', '/') if isinstance(out_dir, str) else '')

    zip_bundles = cast(dict[str, Any], (result.get('zip_bundles') or stats.get('zip_bundles') or {}))
    for key in ('project_all', 'rasters_all', 'meta_bundle', 'prescription_bundle'):
        if key not in zip_bundles:
            zip_bundles[key] = ''

    def _coalesce(*vals: Any) -> str:
        for v in vals:
            if v is None:
                continue
            s = str(v).strip()
            if s:
                return s
        return ''

    def _manifest_abs_alias(primary: str, legacy: str) -> str:
        return _manifest_abs(manifest_index, primary, None) or _manifest_abs(manifest_index, legacy, None)

    crop_n_abs = _manifest_abs_alias('crop_n_requirement_tif', 'rice_n_requirement_tif')
    crop_f_abs = _manifest_abs_alias('crop_fertilizer_prescription_tif', 'rice_fertilizer_prescription_tif')
    fert_overlay_abs = _manifest_abs(manifest_index, 'fertilizer_overlay_png', None)

    if not crop_n_abs:
        crop_n_abs = output_abs(_coalesce(result.get('fertilizer_n_tif'), stats.get('fertilizer_n_tif')))
    if not crop_f_abs:
        crop_f_abs = output_abs(_coalesce(result.get('fertilizer_f_tif'), stats.get('fertilizer_f_tif')))

    if out_dir_abs:
        if not crop_n_abs:
            cand = os.path.join(out_dir_abs, 'rice_n_req_ms.tif')
            crop_n_abs = output_abs(cand) if os.path.exists(cand) else ''
        if not crop_f_abs:
            cand = os.path.join(out_dir_abs, 'rice_prescription_ms.tif')
            crop_f_abs = output_abs(cand) if os.path.exists(cand) else ''

    crop_f_quick_abs = _manifest_abs_alias('crop_fertilizer_prescription_tif_quick', 'rice_fertilizer_prescription_tif_quick') or (
        output_abs(os.path.join(out_dir_abs, 'rice_fertilizer_prescription_quicklook.tif'))
        if out_dir_abs and os.path.exists(os.path.join(out_dir_abs, 'rice_fertilizer_prescription_quicklook.tif'))
        else ''
    )
    crop_f_gq_abs = _manifest_abs_alias('crop_fertilizer_prescription_tif_gq', 'rice_fertilizer_prescription_tif_gq') or (
        output_abs(os.path.join(out_dir_abs, 'rice_fertilizer_prescription_gq.tif'))
        if out_dir_abs and os.path.exists(os.path.join(out_dir_abs, 'rice_fertilizer_prescription_gq.tif'))
        else ''
    )
    crop_f_10mb_abs = _manifest_abs_alias('crop_fertilizer_prescription_tif_10mb', 'rice_fertilizer_prescription_tif_10mb')

    crop_n_rel = output_rel(crop_n_abs, output_base_str)
    crop_f_rel = output_rel(crop_f_abs, output_base_str)
    fert_overlay_rel = output_rel(fert_overlay_abs, output_base_str)

    extra_abs = {
        'fertilizer_n_tif_abs': crop_n_abs,
        'fertilizer_f_tif_abs': crop_f_abs,
        'crop_n_requirement_tif_abs': crop_n_abs,
        'crop_fertilizer_prescription_tif_abs': crop_f_abs,
        'crop_fertilizer_prescription_tif_quick_abs': crop_f_quick_abs,
        'crop_fertilizer_prescription_tif_gq_abs': crop_f_gq_abs,
        'crop_fertilizer_prescription_tif_10mb_abs': crop_f_10mb_abs,
        'rice_n_requirement_tif_abs': crop_n_abs,
        'rice_fertilizer_prescription_tif_abs': crop_f_abs,
        'rice_fertilizer_prescription_tif_quick_abs': crop_f_quick_abs,
        'rice_fertilizer_prescription_tif_gq_abs': crop_f_gq_abs,
        'rice_fertilizer_prescription_tif_10mb_abs': crop_f_10mb_abs,
        'output_dir_abs': out_dir_abs,
        'output_dir_rel': out_dir_rel,
        'output_dir_url': out_dir_url,
    }

    def _fallback_rel(rel_name: str) -> str:
        if not out_dir_rel:
            return ''
        return f"{out_dir_rel.rstrip('/')}/{rel_name}".replace('\\', '/')

    download_groups = {
        'rasters': {
            'rice_n_requirement_tif_url': download_url(crop_n_rel, output_url_prefix),
            'rice_fertilizer_prescription_tif_url': download_url(crop_f_rel, output_url_prefix),
            'rice_fertilizer_prescription_tif_10mb_url': download_url(output_rel(crop_f_10mb_abs, output_base_str), output_url_prefix),
            'crop_n_requirement_tif_url': download_url(crop_n_rel, output_url_prefix),
            'crop_fertilizer_prescription_tif_url': download_url(crop_f_rel, output_url_prefix),
            'crop_fertilizer_prescription_tif_10mb_url': download_url(output_rel(crop_f_10mb_abs, output_base_str), output_url_prefix),
            'fertilizer_overlay_png_url': download_url(fert_overlay_rel, output_url_prefix),
            'fertilizer_tif_url': download_url(_manifest_rel(manifest_index, 'fertilizer_tif', output_base_str), output_url_prefix),
            'agb_tif_url': download_url(_manifest_rel(manifest_index, 'agb_tif', output_base_str), output_url_prefix),
            'pnc_tif_url': download_url(_manifest_rel(manifest_index, 'pnc_tif', output_base_str), output_url_prefix),
            'nni_tif_url': download_url(_manifest_rel(manifest_index, 'nni_tif', output_base_str), output_url_prefix),
            'cluster_labels_tif_url': download_url(_manifest_rel(manifest_index, 'cluster_labels_tif', output_base_str), output_url_prefix),
        },
        'prescription_main': {
            'tif_rel': crop_f_rel,
            'tif_url': download_url(crop_f_rel, output_url_prefix),
            'tif_gq_rel': output_rel(crop_f_gq_abs, output_base_str),
            'tif_gq_url': download_url(output_rel(crop_f_gq_abs, output_base_str), output_url_prefix),
            'tif_10mb_rel': output_rel(crop_f_10mb_abs, output_base_str),
            'tif_10mb_url': download_url(output_rel(crop_f_10mb_abs, output_base_str), output_url_prefix),
            'n_tif_rel': crop_n_rel,
            'n_tif_url': download_url(crop_n_rel, output_url_prefix),
            'n_tif_10mb_rel': '',
            'n_tif_10mb_url': '',
            'nreq_tif_rel': crop_n_rel,
            'nreq_tif_url': download_url(crop_n_rel, output_url_prefix),
            'overlay_png_rel': fert_overlay_rel,
            'overlay_png_url': download_url(fert_overlay_rel, output_url_prefix),
        },
        'meta': {
            'metadata_url': download_url(
                _manifest_rel(manifest_index, 'metadata_json', output_base_str, _fallback_rel('metadata.json')),
                output_url_prefix,
            ),
            'analysis_report_url': download_url(
                _manifest_rel(manifest_index, 'analysis_report_pdf', output_base_str, _fallback_rel('analysis_report_ms.pdf')),
                output_url_prefix,
            ),
        },
        'zips': zip_bundles,
    }

    extra = {
        **extra_abs,
        'output_dir': out_dir_public,
    }
    return extra, download_groups, zip_bundles


_PACK_SCAN_EXTS = ('.tif', '.tiff', '.tfw', '.prj', '.ovr', '.aux.xml', '.xml', '.json')


def list_prescription_pack_rels(out_dir: str) -> list[str]:
    """Collect prescription raster/sidecar files, preferring the prescription_tif folder."""
    rels: list[str] = []
    pres_dir = os.path.join(out_dir, 'prescription_tif')
    scan_root = pres_dir if os.path.isdir(pres_dir) else out_dir
    for root, _dirs, files in os.walk(scan_root):
        for fn in files:
            if not fn.lower().endswith(_PACK_SCAN_EXTS):
                continue
            abs_p = os.path.join(root, fn)
            if os.path.isfile(abs_p):
                rels.append(os.path.relpath(abs_p, out_dir).replace('\\', '/'))

    for cand in ('preview.png', 'preview_gq.png'):
        p = os.path.join(out_dir, cand)
        if os.path.isfile(p):
            rels.append(cand)

    return sorted(set(rels))


def resolve_overlay_pack_rels(out_dir: str, overlay_rel: str | None = None) -> list[str]:
    """Collect overlay png (+ optional world file) and preview images for overlay pack."""
    rels: list[str] = list_prescription_pack_rels(out_dir)
    overlay_candidates: list[str] = []
    if overlay_rel:
        overlay_candidates.append(str(overlay_rel))
    overlay_candidates.extend([
        'fertilizer_overlay.png',
        'fertilizer_overlay_ms.png',
        'fertilizer_overlay.png',
        'overlay.png',
    ])

    for cand in overlay_candidates:
        if not cand:
            continue
        cand_rel = str(cand).replace('\\', '/')
        p = os.path.join(out_dir, cand_rel)
        if os.path.isfile(p):
            rels.append(cand_rel)
            base, _ext = os.path.splitext(cand_rel)
            for wext in ('.pgw', '.wld'):
                wp = os.path.join(out_dir, base + wext)
                if os.path.isfile(wp):
                    rels.append((base + wext).replace('\\', '/'))
            break

    return sorted(set(rels))


def resolve_meta_pack_rels(out_dir: str) -> list[str]:
    rels: list[str] = []
    for cand in ('metadata.json', 'report/analysis_report_ms.pdf'):
        p = os.path.join(out_dir, cand)
        if os.path.isfile(p):
            rels.append(cand)
    return sorted(set(rels))


def resolve_machine_prescription_tif_rel(out_dir: str, manifest_rel: str | None = None) -> str:
    """Pick the machine-import prescription tif with optional manifest-first preference."""
    rel_candidates: list[str] = []
    if manifest_rel:
        rel_candidates.append(str(manifest_rel))
    rel_candidates.extend([
        'prescription_tif/crop_prescription_ms.tif',
        'crop_prescription_ms.tif',
        'prescription_tif/rice_prescription_ms.tif',
        'rice_prescription_ms.tif',
    ])

    for cand in rel_candidates:
        if not cand:
            continue
        cand_rel = str(cand).replace('\\', '/')
        p = os.path.join(out_dir, cand_rel)
        if os.path.isfile(p):
            return cand_rel
    return ''


def resolve_machine_pack_rels(out_dir: str, manifest_rel: str | None = None) -> list[str]:
    rels: list[str] = []
    tif_rel = resolve_machine_prescription_tif_rel(out_dir, manifest_rel=manifest_rel)
    if tif_rel:
        rels.append(tif_rel)
        base, _ext = os.path.splitext(tif_rel)
        tfw_rel = f'{base}.tfw'
        if os.path.isfile(os.path.join(out_dir, tfw_rel)):
            rels.append(tfw_rel)
    return sorted(set(rels))


_GROUP_ALIAS = {
    'metadata': 'meta',
    'meta_bundle': 'meta',
    'pres': 'prescription',
    'rx': 'prescription',
    'prescription_bundle': 'prescription',
    'machine': 'prescription_machine',
    'rx_machine': 'prescription_machine',
    'prescriptionmachine': 'prescription_machine',
}
_ALLOWED_GROUPS = {'prescription', 'meta', 'prescription_machine'}


def normalize_pack_group(group: str) -> str:
    canonical = str(group or '').strip().lower()
    canonical = _GROUP_ALIAS.get(canonical, canonical)
    if canonical not in _ALLOWED_GROUPS:
        raise ValueError('未知的打包分组')
    return canonical


def resolve_group_pack_rels(out_dir: str, group: str, *, manifest_rel: str | None = None) -> tuple[str, list[str]]:
    canonical = normalize_pack_group(group)
    if canonical == 'meta':
        return canonical, resolve_meta_pack_rels(out_dir)
    if canonical == 'prescription':
        return canonical, list_prescription_pack_rels(out_dir)
    return canonical, resolve_machine_pack_rels(out_dir, manifest_rel=manifest_rel)


def resolve_overlay_pack_rels_from_metadata(out_dir: str, logger=None) -> list[str]:
    """Resolve overlay pack rels using metadata manifest first, then filename fallback."""
    overlay_rel = ''
    try:
        manifest_index = load_manifest_index_from_metadata(out_dir, logger=logger)
        overlay_rel = _manifest_rel(manifest_index, 'fertilizer_overlay_png', output_base_str=out_dir)
    except Exception:
        overlay_rel = ''
    return resolve_overlay_pack_rels(out_dir, overlay_rel=overlay_rel or None)
