"""Download and zip pack routes."""
from __future__ import annotations

from api.uav.response import fail, ok

import os
from typing import Any, Callable

from fastapi import HTTPException
from fastapi.responses import FileResponse


def register_download_routes(app: Any, deps: dict[str, Any]) -> None:
    from service import uav_algorithm_service as uav_svc

    mvp_tag = deps['mvp_tag']
    output_base_getter: Callable[[], str] = deps['output_base_getter']
    normalize_task_rel_path = deps['normalize_task_rel_path_getter']
    ensure_task_output_dir_rel = deps['ensure_task_output_dir_rel_getter']
    load_manifest_index_from_metadata = deps['load_manifest_index_from_metadata_getter']
    manifest_rel = deps['manifest_rel_getter']

    @app.get('/api/download-pack/prescription_with_overlay/{task_path:path}')
    async def api_download_pack_prescription_with_overlay(task_path: str):
        """Download a ZIP containing prescription GeoTIFF(s) and overlay PNG together."""
        out_dir = ensure_task_output_dir_rel()(task_path)

        uav_svc.force_group_sidecars(out_dir)

        rels: list[str] = []

        pres_dir = os.path.join(out_dir, 'prescription_tif')
        exts = ('.tif', '.tiff', '.tfw', '.prj', '.ovr', '.aux.xml', '.xml', '.json')
        if os.path.isdir(pres_dir):
            for root, _, files in os.walk(pres_dir):
                for fn in files:
                    if not fn.lower().endswith(exts):
                        continue
                    abs_p = os.path.join(root, fn)
                    if os.path.isfile(abs_p):
                        rels.append(os.path.relpath(abs_p, str(out_dir)).replace('\\', '/'))
        else:
            for root, _, files in os.walk(out_dir):
                for fn in files:
                    if not fn.lower().endswith(exts):
                        continue
                    abs_p = os.path.join(root, fn)
                    if os.path.isfile(abs_p):
                        rels.append(os.path.relpath(abs_p, str(out_dir)).replace('\\', '/'))

        overlay_rel = None
        try:
            manifest_index = load_manifest_index_from_metadata()(out_dir)
            overlay_rel = manifest_rel()(manifest_index, 'fertilizer_overlay_png')
        except Exception:
            overlay_rel = None

        overlay_candidates: list[str] = []
        if overlay_rel:
            overlay_candidates.append(overlay_rel)
        overlay_candidates.extend([
            'fertilizer_overlay.png',
            'fertilizer_overlay_ms.png',
            'fertilizer_overlay.png',
            'overlay.png',
        ])

        for cand in overlay_candidates:
            if not cand:
                continue
            cand_rel = cand.replace('\\', '/')
            p = os.path.join(out_dir, cand_rel)
            if os.path.isfile(p):
                rels.append(cand_rel)
                base, _ = os.path.splitext(cand_rel)
                for wext in ('.pgw', '.wld'):
                    wp = os.path.join(out_dir, base + wext)
                    if os.path.isfile(wp):
                        rels.append((base + wext).replace('\\', '/'))
                break

        for cand in ('preview.png', 'preview_gq.png'):
            p = os.path.join(out_dir, cand)
            if os.path.isfile(p):
                rels.append(cand)

        rels = sorted(set(rels))
        if not rels:
            raise HTTPException(status_code=404, detail='没有可打包的文件')

        zip_name = 'prescription_with_overlay.zip'
        zip_abs = os.path.join(out_dir, zip_name)
        uav_svc.build_zip_from_files(out_dir, rels, zip_abs)
        return FileResponse(zip_abs, filename=zip_name)

    @app.get('/api/download-pack/{group}/{task_path:path}')
    async def api_download_pack(group: str, task_path: str):
        out_dir = ensure_task_output_dir_rel()(task_path)

        uav_svc.force_group_sidecars(out_dir)

        group = str(group).strip().lower()
        group_alias = {
            'metadata': 'meta',
            'meta_bundle': 'meta',
            'pres': 'prescription',
            'rx': 'prescription',
            'prescription_bundle': 'prescription',
            'machine': 'prescription_machine',
            'rx_machine': 'prescription_machine',
            'prescriptionmachine': 'prescription_machine',
        }
        group = group_alias.get(group, group)
        allowed = {'prescription', 'meta', 'prescription_machine'}
        if group not in allowed:
            raise HTTPException(status_code=400, detail='未知的打包分组')

        rels: list[str] = []

        if group == 'meta':
            for cand in ('metadata.json', 'report/analysis_report_ms.pdf'):
                p = os.path.join(out_dir, cand)
                if os.path.isfile(p):
                    rels.append(cand)

        elif group == 'prescription':
            pres_dir = os.path.join(out_dir, 'prescription_tif')

            if os.path.isdir(pres_dir):
                exts = ('.tif', '.tiff', '.tfw', '.prj', '.ovr', '.aux.xml', '.xml', '.json')
                for root, _, files in os.walk(pres_dir):
                    for fn in files:
                        if not fn.lower().endswith(exts):
                            continue
                        abs_p = os.path.join(root, fn)
                        if os.path.isfile(abs_p):
                            rels.append(os.path.relpath(abs_p, str(out_dir)).replace('\\', '/'))
            else:
                exts = ('.tif', '.tiff', '.tfw', '.prj', '.ovr', '.aux.xml', '.xml', '.json')
                for root, _, files in os.walk(out_dir):
                    for fn in files:
                        if not fn.lower().endswith(exts):
                            continue
                        abs_p = os.path.join(root, fn)
                        if os.path.isfile(abs_p):
                            rels.append(os.path.relpath(abs_p, str(out_dir)).replace('\\', '/'))

            for cand in ('preview.png', 'preview_gq.png'):
                p = os.path.join(out_dir, cand)
                if os.path.isfile(p):
                    rels.append(cand)

        elif group == 'prescription_machine':
            rel_candidates: list[str] = []
            try:
                manifest_index = load_manifest_index_from_metadata()(out_dir)
                rel = manifest_rel()(manifest_index, 'rice_fertilizer_prescription_tif')
                if rel:
                    rel_candidates.append(rel)
            except Exception:
                pass

            rel_candidates.extend([
                'prescription_tif/rice_prescription_ms.tif',
                'rice_prescription_ms.tif',
            ])

            selected_tif_rel = None
            for cand in rel_candidates:
                if not cand:
                    continue
                cand_rel = cand.replace('\\', '/')
                p = os.path.join(out_dir, cand_rel)
                if os.path.isfile(p):
                    selected_tif_rel = cand_rel
                    break

            if selected_tif_rel:
                rels.append(selected_tif_rel)
                base, _ext = os.path.splitext(selected_tif_rel)
                tfw_rel = f'{base}.tfw'
                if os.path.isfile(os.path.join(out_dir, tfw_rel)):
                    rels.append(tfw_rel)

        rels = sorted(set(rels))

        if not rels:
            raise HTTPException(status_code=404, detail='没有可打包的文件')

        zip_name = f'{group}.zip'
        zip_abs = os.path.join(out_dir, zip_name)

        uav_svc.build_zip_from_files(out_dir, rels, zip_abs)
        return FileResponse(zip_abs, filename=zip_name)

    @app.get('/api/download-hd-zip/{task_path:path}')
    async def api_download_hd_zip(task_path: str):
        out_dir = ensure_task_output_dir_rel()(task_path)

        uav_svc.force_group_sidecars(out_dir)

        zip_name = 'rasters_all.zip'
        zip_abs = os.path.join(out_dir, zip_name)

        if not os.path.isfile(zip_abs):
            rels: list[str] = []
            exts = ('.tif', '.tiff', '.tfw', '.prj', '.ovr', '.aux.xml', '.png', '.pdf', '.json', '.xml')
            for root, _, files in os.walk(out_dir):
                for fn in files:
                    if not fn.lower().endswith(exts):
                        continue
                    abs_p = os.path.join(root, fn)
                    if not os.path.isfile(abs_p):
                        continue
                    rels.append(os.path.relpath(abs_p, out_dir).replace('\\', '/'))

            if not rels:
                raise HTTPException(status_code=404, detail='没有可打包的高清文件')
            uav_svc.build_zip_from_files(out_dir, rels, zip_abs)

        return FileResponse(zip_abs, filename=zip_name)
