"""UAV busi 真算联调：任务 2091089894536232961（single_band，本地数据盘）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PLATFORM_TASK_ID = "2091089894536232961"
TASK_HOME = Path(rf"D:\data\prescription-upload\{PLATFORM_TASK_ID}")
OUTPUT_DIR = TASK_HOME / "output"
INPUT_DIR = TASK_HOME / "input"
BAND_KEYS = ("image_r", "image_g", "image_re", "image_nir")


def _task_data_ready() -> bool:
    if not INPUT_DIR.is_dir():
        return False
    return all((INPUT_DIR / f"{k}.tif").is_file() for k in BAND_KEYS)


@pytest.mark.skipif(not _task_data_ready(), reason="联调数据盘未就绪")
def test_run_task_uav_busi_integration_task_2091089894536232961():
    from service import uav_busi_worker as worker
    from service.uav_busi_paths import BUSI_OUTPUT_TIF

    band_paths = {k: str(INPUT_DIR / f"{k}.tif") for k in BAND_KEYS}
    params = {
        "ns": 100,
        "dat": 30,
        "fertilizerType": "urea",
        "nitrogenPercent": 46,
        "levels": 5,
        "classificationMode": "quantile",
        "bandOrder": "AUTO",
        "upload_mode": "single_band",
        "prescription_task_id": PLATFORM_TASK_ID,
        "busi_output_dir": str(OUTPUT_DIR),
        "band_paths": band_paths,
        "rProduct": 15,
        "vegIndexMode": "auto",
    }
    out_tif = OUTPUT_DIR / BUSI_OUTPUT_TIF
    if out_tif.is_file():
        out_tif.unlink()

    def _ts_dir_names() -> set[str]:
        return {
            p.name
            for p in OUTPUT_DIR.iterdir()
            if p.is_dir() and len(p.name) >= 20 and p.name[:8].isdigit()
        }

    ts_before = _ts_dir_names()

    finished: dict = {}

    def capture_finish(task_id, response_data):
        finished["task_id"] = task_id
        finished["response"] = response_data

    with (
        patch("service.uav_busi_finalize.finalize_busi_uav_success"),
        patch("service.uav_busi_wms_service.publish_busi_uav_wms", return_value=None),
        patch("common.algorithm_progress_bus.publish_algorithm_event"),
        patch("common.algorithm_cancel_registry.raise_if_cancelled"),
        patch.object(worker.progress_manager, "finish", side_effect=capture_finish),
    ):
        worker.run_task_uav_busi(
            "integration-test-2091089894536232961",
            params,
            "",
            keep_input_file=True,
            path_mode_meta={
                "platform_task_id": PLATFORM_TASK_ID,
                "run_id": "2091093105624354816",
                "requested_output_folder_abs": str(OUTPUT_DIR),
                "upload_mode": "single_band",
            },
        )

    assert out_tif.is_file(), f"缺少 busi 处方 TIF: {out_tif}"
    assert out_tif.stat().st_size > 0
    assert finished.get("response"), "progress_manager.finish 未写入结果"

    response = finished["response"]
    assert Path(str(response.get("output_dir") or "")).resolve() == OUTPUT_DIR.resolve()

    # busi 扁平 output：本次运行不得新增 timestamp 子目录（历史遗留目录可能因文件锁无法删除）
    ts_after = _ts_dir_names()
    assert ts_after == ts_before, f"不应新增 timestamp 目录: before={ts_before} after={ts_after}"

    fert_png = OUTPUT_DIR / "fertilizer_thematic_rgb.png"
    assert fert_png.is_file(), "缺少 fertilizer_thematic_rgb.png"
    thematic_files = response.get("thematic_files") or []
    assert "fertilizer_thematic_rgb.png" in thematic_files
    if (OUTPUT_DIR / "agb_ms.tif").is_file():
        assert (OUTPUT_DIR / "agb_thematic_rgb.png").is_file()
        assert "agb_thematic_rgb.png" in thematic_files
