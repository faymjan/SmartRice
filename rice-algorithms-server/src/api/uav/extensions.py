"""Extension routes: prescription preview, diagnosis, pack-info."""
from __future__ import annotations

from api.uav.response import fail, ok

import os
import shutil
import tempfile
from typing import Any, Callable

from fastapi import File, Form, UploadFile
from pydantic import BaseModel, Field


class MultispectralDiagnosisReq(BaseModel):
    multi_band_path: str = Field(..., description='多光谱影像路径')
    fertilizer_type: str = Field('urea', description='肥料类型')
    nitrogen_percent: float | None = Field(None, description='自定义肥料氮含量')
    Ns: float = Field(100.0, description='标准纯氮量')
    DAT: int = Field(30, description='移栽后天数')
    band_order: str = Field('AUTO', description='波段顺序')


def register_extension_routes(app: Any, deps: dict[str, Any]) -> None:
    save_upload_file_async = deps['save_upload_file_async']
    to_float_or_none = deps['to_float_or_none']
    tmp_root_getter: Callable[[], str] = deps['tmp_root_getter']
    normalize_task_rel_path = deps['normalize_task_rel_path_getter']
    ensure_task_output_dir_rel = deps['ensure_task_output_dir_rel_getter']
    output_base_getter: Callable[[], str] = deps['output_base_getter']
    download_url = deps['download_url_getter']

    @app.post('/api/prescription-preview')
    async def api_prescription_preview(
        image: UploadFile = File(...),
        fertilizer_type: str = Form('urea'),
        nitrogen_percent: str | None = Form(None),
        Ns: float = Form(100.0),
        DAT: int = Form(30),
        band_order: str = Form('AUTO'),
        suggest_levels: str = Form('2,3,4,5'),
    ):
        """Compute preview fertilizer range; returns {success, preview} for the frontend."""
        from service import uav_algorithm_service as uav_svc

        tmp_dir = tempfile.mkdtemp(prefix='preview_', dir=tmp_root_getter())
        try:
            tmp_path = os.path.join(tmp_dir, os.path.basename(image.filename) or 'upload.tif')
            await save_upload_file_async(image, tmp_path)
            levels = tuple(int(x) for x in str(suggest_levels).split(',') if str(x).strip().isdigit())
            info = uav_svc.preview_prescription(
                tmp_path,
                fertilizer_type=fertilizer_type,
                nitrogen_percent=to_float_or_none(nitrogen_percent),
                Ns=float(Ns),
                DAT=int(DAT),
                band_order=band_order,
                suggest_levels=levels or (2, 3, 4, 5),
            )
            return ok({'preview': info}, msg='预览完成')
        except Exception as exc:
            return fail(400, 'PARAM_INVALID', str(exc))
        finally:
            try:
                shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

    @app.post('/api/multispectral-diagnosis')
    async def api_multispectral_diagnosis(req: MultispectralDiagnosisReq):
        """多光谱诊断接口：透传 multispectral_diagnosis 返回结构。"""
        from service import uav_algorithm_service as uav_svc

        return uav_svc.multispectral_diagnosis(
            multi_band_path=req.multi_band_path,
            fertilizer_type=req.fertilizer_type,
            nitrogen_percent=req.nitrogen_percent,
            Ns=req.Ns,
            DAT=req.DAT,
            band_order=req.band_order,
        )

    @app.get('/api/pack-info/{task_path:path}')
    async def api_pack_info(task_path: str):
        task_rel = normalize_task_rel_path()(task_path)
        ensure_task_output_dir_rel()(task_rel)

        bundles = {
            'project_all': {'zip_rel': f'{task_rel}/project_all.zip'},
            'rasters_all': {'zip_rel': f'{task_rel}/rasters_all.zip'},
            'meta_bundle': {'zip_rel': f'{task_rel}/meta_bundle.zip'},
            'prescription_bundle': {'zip_rel': f'{task_rel}/prescription_bundle.zip'},
            'prescription_machine': {'zip_rel': f'{task_rel}/prescription_machine.zip'},
        }

        for k, v in bundles.items():
            zip_rel = v['zip_rel']
            abs_p = os.path.realpath(os.path.join(output_base_getter(), zip_rel))
            if os.path.isfile(abs_p):
                v['zip_url'] = download_url()(zip_rel)
                continue

            if k == 'project_all':
                v['zip_url'] = f'/api/download-zip/{task_rel}'
            elif k == 'rasters_all':
                v['zip_url'] = f'/api/download-hd-zip/{task_rel}'
            elif k == 'prescription_machine':
                v['zip_url'] = f'/api/download-pack/prescription_machine/{task_rel}'
            else:
                v['zip_url'] = ''

        return ok({'bundles': bundles}, msg='打包信息获取成功')
