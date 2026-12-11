"""Upload saving, TIFF validation, and band-mapping helpers for satellite."""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import rasterio
from fastapi import HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from config.satellite_config import APP_LOGGER_NAMESPACE, PrescriptionError, load_satellite_runtime_settings
from utils.file_utils import detect_band_order
from common.logging_utils import get_logger

logger = get_logger(f"{APP_LOGGER_NAMESPACE}.web_app")

VALID_TIFF_HEADERS = (b'II*\x00', b'MM\x00*', b'II+\x00', b'MM\x00+')


def strict_tiff_magic_enabled() -> bool:
    return load_satellite_runtime_settings().strict_tiff_magic


def save_upload_file_sync(upload, target_path: str) -> None:
    with open(target_path, 'wb') as f:
        while True:
            chunk = upload.file.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)


async def validate_tiff_magic(upload: UploadFile) -> None:
    try:
        header = await upload.read(4)
        is_valid = any(header.startswith(sig) for sig in VALID_TIFF_HEADERS)
        if not is_valid:
            if strict_tiff_magic_enabled():
                raise HTTPException(
                    status_code=415,
                    detail=f'Unsupported Media Type: 文件 {upload.filename} 不是合法的 TIFF 影像格式。',
                )
            logger.warning(
                '[安全警告] 上传的文件 %s 缺失 TIFF 魔数，可能为伪造后缀！header=%r',
                upload.filename,
                header,
            )
    finally:
        try:
            await upload.seek(0)
        except Exception:
            pass


async def save_upload_file_async(upload: UploadFile, target_path: str, chunk_size: int = 1024 * 1024) -> None:
    os.makedirs(os.path.dirname(target_path), exist_ok=True)

    try:
        import aiofiles  # type: ignore
    except Exception as e:
        logger.warning('aiofiles not available (%s); falling back to threadpool upload save', e)
        await run_in_threadpool(save_upload_file_sync, upload, target_path)
        return

    try:
        fn = (upload.filename or '').lower()
        if fn.endswith('.tif') or fn.endswith('.tiff'):
            await validate_tiff_magic(upload)
    except HTTPException:
        raise
    except Exception as e:
        logger.warning('TIFF magic validation skipped due to error: %s', e)
        try:
            await upload.seek(0)
        except Exception:
            pass

    async with aiofiles.open(target_path, 'wb') as f:
        while True:
            chunk = await upload.read(chunk_size)
            if not chunk:
                break
            await f.write(chunk)


async def collect_named_band_uploads_async(files: list[UploadFile], input_dir: str) -> dict[str, str]:
    band_aliases = {
        'red': 'R',
        'green': 'G',
        'blue': 'B',
        'rededge': 'RE',
        're': 'RE',
        'nir': 'NIR',
    }
    saved_paths: dict[str, str] = {}
    os.makedirs(input_dir, exist_ok=True)
    for idx, file in enumerate(files or [], start=1):
        raw_name = os.path.basename(file.filename or f'band_{idx}.tif')
        target_path = os.path.join(input_dir, raw_name)
        await save_upload_file_async(file, target_path)
        lower_name = raw_name.lower()
        if not lower_name.endswith(('.tif', '.tiff')):
            continue
        for suffix, band_tag in band_aliases.items():
            if f'_{suffix}.tif' in lower_name or f'_{suffix}.tiff' in lower_name:
                saved_paths[band_tag] = target_path
                break
    return saved_paths


def parse_band_mapping_json(raw: str | None) -> dict[str, int] | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    data = json.loads(text)
    if not isinstance(data, dict):
        raise PrescriptionError('BAND_MAPPING_INVALID', 'band_mapping_json 必须是 JSON 对象。')
    return data


def resolve_red_re_nir_mapping(multi_band_path: str, manual_mapping: dict[str, int] | None = None) -> dict[str, int]:
    with rasterio.open(multi_band_path) as src:
        band_count = int(src.count)

    if manual_mapping is not None:
        try:
            red_idx = int(manual_mapping['red'])
            rededge_idx = int(manual_mapping['rededge'])
            nir_idx = int(manual_mapping['nir'])
        except Exception as e:
            raise PrescriptionError('BAND_MAPPING_INVALID', '手工映射必须包含 red、rededge、nir 的整数波段号。') from e
        if (
            red_idx <= 0
            or rededge_idx <= 0
            or nir_idx <= 0
            or red_idx > band_count
            or rededge_idx > band_count
            or nir_idx > band_count
        ):
            raise PrescriptionError('BAND_MAPPING_INVALID', '手工映射波段号超出影像波段范围。')
        return {'red': red_idx, 'rededge': rededge_idx, 'nir': nir_idx}

    if band_count < 3:
        raise PrescriptionError('BAND_COUNT_INSUFFICIENT', '正式处方至少需要 red、rededge、nir 三个关键波段。')

    tags = [str(t or '').strip().upper() for t in detect_band_order(multi_band_path)]
    if 'R' in tags and 'RE' in tags and 'NIR' in tags:
        return {'red': tags.index('R') + 1, 'rededge': tags.index('RE') + 1, 'nir': tags.index('NIR') + 1}

    if band_count == 3:
        return {'red': 1, 'rededge': 2, 'nir': 3}

    raise PrescriptionError('BAND_IDENTIFY_FAILED', '未识别到 RED/RE/NIR，请上传含三关键波段的影像或传入 band_mapping_json。')
