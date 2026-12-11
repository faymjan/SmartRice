"""Prescription task start routes: upload, multifiles, path."""
from __future__ import annotations

from api.uav.response import fail, ok

import os
import shutil
from typing import Any, Callable

from fastapi import BackgroundTasks, File, Form, Request, UploadFile
from pydantic import BaseModel, Field


class StartPrescriptionPathReq(BaseModel):
    input_file_path: str | None = Field(None, description='多波段TIFF绝对路径')
    input_single_bands: dict[str, str] | None = Field(
        None,
        description='单波段路径字典, 例如 {"R":"/path/R.tif", "G":"...", ...}',
    )
    output_folder: str | None = Field(None, description='【可选】指定输出目录。若不传，则默认走系统内部规则')


def _parse_floats_csv(s: str) -> list[float]:
    if not s:
        return []
    out: list[float] = []
    for part in str(s).split(','):
        part = part.strip()
        if not part:
            continue
        out.append(float(part))
    return out


def _parse_ranges(s: str) -> list[tuple[float, float]] | None:
    if not s or not str(s).strip():
        return None
    raw = str(s).strip()
    pairs: list[tuple[float, float]] = []
    for seg in raw.split(';'):
        seg = seg.strip()
        if not seg:
            continue
        if '-' in seg and ',' not in seg:
            a, b = seg.split('-', 1)
        else:
            parts = [p.strip() for p in seg.split(',') if p.strip()]
            if len(parts) < 2:
                continue
            a, b = parts[0], parts[1]
        try:
            pairs.append((float(a), float(b)))
        except ValueError:
            continue
    return pairs or None


def register_prescription_routes(app: Any, deps: dict[str, Any]) -> None:
    mvp_tag = deps['mvp_tag']
    progress_manager = deps['progress_manager']
    input_base_getter: Callable[[], str] = deps['input_base_getter']
    output_base_getter: Callable[[], str] = deps['output_base_getter']
    begin_uav_persist_run = deps['begin_uav_persist_run']
    enqueue_generate_prescription = deps['enqueue_generate_prescription']
    run_task_generate_prescription_getter = deps['run_task_generate_prescription_getter']
    run_task_generate_prescription_inline_getter = deps['run_task_generate_prescription_inline_getter']
    save_upload_file_async = deps['save_upload_file_async']
    to_float_or_none = deps['to_float_or_none']
    collect_named_band_uploads_async = deps['collect_named_band_uploads_async']
    resolve_user_path = deps['resolve_user_path']
    is_path_allowed = deps['is_path_allowed']

    @app.post('/api/start-prescription-multifiles')
    async def start_prescription_multifiles(
        background_tasks: BackgroundTasks,
        files: list[UploadFile] = File(...),
        fertilizer_type: str = Form('urea'),
        nitrogen_percent: str | None = Form(None),
        levels: int = Form(3),
        classification_mode: str = Form('kmeans'),
        Ns: float = Form(100.0),
        DAT: int = Form(30),
        x_mode: str = Form('r-b'),
        pnc_scale: float = Form(10.0),
    ):
        _ = background_tasks, x_mode, pnc_scale
        task_id = progress_manager.create_task()
        input_base = input_base_getter()
        output_base = output_base_getter()
        input_dir = os.path.join(input_base, f'task_{task_id}')

        if not files:
            msg = '请至少上传一个 TIFF 文件。'
            progress_manager.fail(task_id, msg)
            return fail(400, 'PARAM_INVALID', msg)

        try:
            saved_paths = await collect_named_band_uploads_async(files, input_dir)
        except Exception as exc:
            msg = f'上传文件保存失败: {exc}'
            progress_manager.fail(task_id, msg)
            return fail(400, 'PARAM_INVALID', msg)

        required = ('R', 'G', 'RE', 'NIR')
        if not all(tag in saved_paths for tag in required):
            msg = '缺失必要的波段文件，请确保上传 R、G、RE、NIR 四个波段文件。'
            progress_manager.fail(task_id, msg)
            return fail(400, 'PARAM_INVALID', msg)

        merged_path = os.path.join(input_dir, f'merged_rgb_{task_id}.tif')
        try:
            from service import uav_algorithm_service as uav_svc

            merged_path, used_order = uav_svc.merge_single_bands_to_multiband(saved_paths, merged_path)
        except Exception as exc:
            msg = f'波段合并失败: {exc}'
            progress_manager.fail(task_id, msg)
            return fail(500, 'INTERNAL_ERROR', msg)

        params: dict[str, Any] = {
            'output_root': output_base,
            'fertilizer_type': fertilizer_type,
            'nitrogen_percent': to_float_or_none(nitrogen_percent),
            'global_min': None,
            'global_max': None,
            'levels': int(levels),
            'level_rates': None,
            'classification_mode': classification_mode,
            'Ns': float(Ns),
            'DAT': int(DAT),
            'band_order': ','.join(used_order) if used_order else 'AUTO',
            'generate_level_raster': False,
            'level_ranges': None,
            'skip_classification': False,
        }

        await begin_uav_persist_run(
            run_type='uav_multifile',
            task_id=task_id,
            params=params,
            tif_path=merged_path,
        )

        enqueue_generate_prescription(
            task_id=task_id,
            params=params,
            img_path=merged_path,
            keep_input_file=False,
            runner=run_task_generate_prescription_getter(),
            runner_inline=run_task_generate_prescription_inline_getter(),
        )

        return ok({'task_id': task_id}, msg='多波段文件已存入 input 目录并合并，正在后台分析...')

    @app.post('/api/start-prescription-path')
    async def api_start_prescription_path(req: StartPrescriptionPathReq):
        """Path-mode entrypoint."""
        input_file_path = str(req.input_file_path or '').strip()
        input_single_bands = req.input_single_bands or None
        output_folder = str(req.output_folder or '').strip()
        output_base = output_base_getter()

        if not input_file_path and not input_single_bands:
            return fail(400, 'PARAM_INVALID', '必须提供 input_file_path 或 input_single_bands')
        if output_folder and not os.path.isabs(output_folder):
            return fail(
                400,
                'PARAM_INVALID',
                'output_folder 必须是绝对路径',
                detail=[{'field': 'output_folder', 'reason': 'not_absolute'}],
            )
        if input_file_path and not os.path.isabs(input_file_path):
            return fail(
                400,
                'PARAM_INVALID',
                'input_file_path 必须是绝对路径',
                detail=[{'field': 'input_file_path', 'reason': 'not_absolute'}],
            )

        band_paths_dict: dict[str, str] = {}
        if input_single_bands and not input_file_path:
            if not isinstance(input_single_bands, dict):
                return fail(400, 'PARAM_INVALID', 'input_single_bands 必须是字典类型')
            for band_name, raw_path in input_single_bands.items():
                if not raw_path:
                    continue
                if not os.path.isabs(str(raw_path)):
                    return fail(
                        400,
                        'PARAM_INVALID',
                        'input_single_bands 中的路径必须是绝对路径',
                        detail=[{'band': band_name, 'reason': 'not_absolute'}],
                    )
                abs_path = resolve_user_path(str(raw_path))
                if not is_path_allowed(abs_path):
                    return fail(
                        403,
                        'FORBIDDEN',
                        '路径不在允许范围内（ALLOWED_PATH_BASES）',
                        detail=[{'band': band_name, 'path': abs_path}],
                    )
                if not os.path.isfile(abs_path):
                    return fail(
                        404,
                        'NOT_FOUND',
                        f'输入文件不存在: {abs_path}',
                        detail=[{'band': band_name, 'path': abs_path}],
                    )
                band_paths_dict[str(band_name).upper()] = abs_path

        input_abs = ''
        computed_band_order = None
        if input_file_path:
            input_abs = resolve_user_path(input_file_path)
            if not is_path_allowed(input_abs):
                return fail(
                    403,
                    'FORBIDDEN',
                    '路径不在允许范围内（ALLOWED_PATH_BASES）',
                    detail=[{'input_file_path_abs': input_abs}],
                )
            if not os.path.isfile(input_abs):
                return fail(
                    404,
                    'NOT_FOUND',
                    f'输入文件不存在: {input_abs}',
                    detail=[{'input_file_path_abs': input_abs}],
                )
            if not input_abs.lower().endswith(('.tif', '.tiff')):
                return fail(
                    400,
                    'PARAM_INVALID',
                    'input_file_path 必须是 .tif/.tiff',
                    detail=[{'input_file_path_abs': input_abs, 'reason': 'not_tif'}],
                )

        if not req.output_folder:
            requested_output_folder_abs = output_base
        else:
            requested_output_folder_abs = resolve_user_path(req.output_folder)

        base_out = os.path.realpath(output_base)
        req_out = os.path.realpath(requested_output_folder_abs)
        try:
            if os.path.commonpath([base_out, req_out]) != base_out:
                return fail(400, 'PARAM_INVALID', 'output_folder 必须位于 OUTPUT_BASE 下')
        except Exception:
            return fail(400, 'PARAM_INVALID', 'output_folder 必须位于 OUTPUT_BASE 下')

        if not is_path_allowed(requested_output_folder_abs):
            return fail(
                403,
                'FORBIDDEN',
                '路径不在允许范围内（ALLOWED_PATH_BASES）',
                detail=[{'output_folder_abs': requested_output_folder_abs}],
            )

        try:
            os.makedirs(requested_output_folder_abs, exist_ok=True)
        except Exception as exc:
            return fail(
                400,
                'PARAM_INVALID',
                f'无法创建输出目录: {requested_output_folder_abs}: {exc}',
                detail=[{'output_folder_abs': requested_output_folder_abs}],
            )

        task_id = progress_manager.create_task()
        output_subdir = f'task_{task_id}'
        output_root = resolve_user_path(os.path.join(requested_output_folder_abs, output_subdir))

        if not is_path_allowed(output_root):
            return fail(
                403,
                'FORBIDDEN',
                '输出目录不在允许范围内（output_root 越界）',
                detail=[{'output_root_abs': output_root}],
            )

        try:
            os.makedirs(output_root, exist_ok=True)
        except Exception as exc:
            return fail(
                400,
                'PARAM_INVALID',
                f'无法创建输出目录: {output_root}: {exc}',
                detail=[{'output_root_abs': output_root}],
            )

        if band_paths_dict and not input_file_path:
            from service import uav_algorithm_service as uav_svc

            merged_path = os.path.join(output_root, 'merged_input.tif')
            try:
                input_abs, used_order = uav_svc.merge_single_bands_to_multiband(band_paths_dict, merged_path)
                computed_band_order = ','.join(used_order)
            except Exception as exc:
                return fail(400, 'PARAM_INVALID', f'单波段合并失败: {exc}')

        if not input_abs:
            return fail(400, 'PARAM_INVALID', '必须提供 input_file_path 或 input_single_bands')

        params: dict[str, Any] = {
            'output_root': output_root,
            'fertilizer_type': 'urea',
            'nitrogen_percent': None,
            'global_min': None,
            'global_max': None,
            'levels': 3,
            'level_rates': None,
            'classification_mode': 'kmeans',
            'Ns': 100.0,
            'DAT': 30,
            'band_order': computed_band_order or 'AUTO',
            'generate_level_raster': False,
            'level_ranges': None,
            'skip_classification': False,
        }

        await begin_uav_persist_run(
            run_type='uav_path',
            task_id=task_id,
            params=params,
            tif_path=input_abs,
        )

        enqueue_generate_prescription(
            task_id=task_id,
            params=params,
            img_path=input_abs,
            keep_input_file=True,
            path_mode_meta={
                'input_file_path_abs': input_abs,
                'requested_output_folder_abs': requested_output_folder_abs,
                'output_subdir': output_subdir,
            },
            runner=run_task_generate_prescription_getter(),
            runner_inline=run_task_generate_prescription_inline_getter(),
        )

        return ok({'task_id': task_id}, msg='任务已创建，正在后台分析影像...')
