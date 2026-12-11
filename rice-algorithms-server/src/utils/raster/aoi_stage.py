"""AOI staging directory helpers and preview env knobs."""
from __future__ import annotations

import os
import shutil
import time

from config.satellite_config import PrescriptionError, load_satellite_runtime_settings

AOI_STAGE_BASE = ''


def configure_aoi_stage(input_base_str: str) -> str:
    global AOI_STAGE_BASE
    AOI_STAGE_BASE = os.path.join(str(input_base_str), 'aoi_stage')
    os.makedirs(AOI_STAGE_BASE, exist_ok=True)
    return AOI_STAGE_BASE


def aoi_retention_seconds() -> int:
    return load_satellite_runtime_settings().aoi_stage_retention_seconds


def aoi_max_preview_side() -> int:
    return load_satellite_runtime_settings().aoi_preview_max_side


def aoi_max_window_wh() -> tuple[int, int]:
    s = load_satellite_runtime_settings()
    return (s.aoi_max_window_width, s.aoi_max_window_height)


def aoi_preview_mode() -> str:
    return load_satellite_runtime_settings().aoi_preview_mode


def frontend_raster_parse_max_mb() -> int:
    return load_satellite_runtime_settings().frontend_raster_parse_max_mb

def cleanup_aoi_stage_dirs(base_dir: str | None = None, *, retention_seconds: int | None = None) -> int:
    root = os.path.realpath(base_dir or AOI_STAGE_BASE)
    if not os.path.isdir(root):
        return 0
    keep_sec = int(retention_seconds) if retention_seconds is not None else aoi_retention_seconds()
    now = time.time()
    deleted = 0
    for name in os.listdir(root):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        try:
            age = now - os.path.getmtime(path)
            if age >= keep_sec:
                shutil.rmtree(path, ignore_errors=True)
                deleted += 1
        except Exception:
            continue
    return deleted


def aoi_stage_dir(file_id: str) -> str:
    safe_id = ''.join(ch for ch in str(file_id or '') if ch.isalnum() or ch in ('_', '-')).strip()
    if not safe_id:
        raise PrescriptionError('AOI_FILE_ID_INVALID', 'file_id 非法')
    p = os.path.realpath(os.path.join(AOI_STAGE_BASE, safe_id))
    base = os.path.realpath(AOI_STAGE_BASE)
    if not p.startswith(base + os.sep):
        raise PrescriptionError('AOI_FILE_ID_INVALID', 'file_id 非法')
    return p
