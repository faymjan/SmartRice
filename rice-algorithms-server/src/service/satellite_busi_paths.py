"""卫星消息化产物目录：消费 Java 下发的绝对 outputDir。"""
from __future__ import annotations

import os
from pathlib import Path

# 与 BusiPrescriptionArtifactPaths / RGB 正式产物文件名对齐，便于 busi 下载直读
BUSI_OUTPUT_TIF = "fertilizer_rgb.tif"
BUSI_OUTPUT_PREVIEW = "prescription_preview_rgb.png"
BUSI_OUTPUT_ZIP = "prescription_package.zip"


def ensure_absolute_output_dir(output_dir: str | None) -> Path:
    """校验并创建绝对 output 目录（由 Facade payload.outputDir 下发）。"""
    text = str(output_dir or "").strip()
    if not text:
        raise ValueError("output_dir 不能为空")
    if not os.path.isabs(text):
        raise ValueError("output_dir 必须是绝对路径")
    path = Path(text).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def task_home_from_output_dir(output_dir: str | Path) -> Path:
    """.../{taskId}/output → 任务根 .../{taskId}/。"""
    path = Path(output_dir).resolve()
    if path.name == "output":
        return path.parent
    return path
