"""UAV 消息化产物目录：消费 Java 下发的绝对 outputDir。"""
from __future__ import annotations

import os
from pathlib import Path

from service.satellite_busi_paths import (
    BUSI_OUTPUT_PREVIEW,
    BUSI_OUTPUT_TIF,
    BUSI_OUTPUT_ZIP,
    ensure_absolute_output_dir,
    task_home_from_output_dir,
)

BUSI_OUTPUT_PDF = "analysis_report_rgb.pdf"

__all__ = [
    "BUSI_OUTPUT_TIF",
    "BUSI_OUTPUT_PREVIEW",
    "BUSI_OUTPUT_ZIP",
    "BUSI_OUTPUT_PDF",
    "ensure_absolute_output_dir",
    "task_home_from_output_dir",
]


def input_dir_from_task_home(task_home: str | Path) -> Path:
    path = Path(task_home).resolve()
    inp = path / "input"
    inp.mkdir(parents=True, exist_ok=True)
    return inp


def band_storage_name(file_role: str) -> str:
    role = str(file_role or "image").strip().lower()
    if role == "image":
        return "image.tif"
    if role.startswith("image_"):
        return f"{role}.tif"
    return f"{role}.tif"


def merged_input_path(task_home: str | Path, file_role: str) -> Path:
    home = Path(task_home).resolve()
    role = str(file_role or "image").strip().lower()
    if role == "image":
        return home / "image.tif"
    return input_dir_from_task_home(home) / band_storage_name(role)
