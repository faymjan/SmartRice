"""TDD：busi 模式直写 output/ 根，禁止 timestamp 子目录与 copy/link。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_build_generate_prescription_kwargs_includes_busi_flat_output_when_set():
    from service.uav_busi_params import build_generate_prescription_kwargs

    raw = {"ns": 100, "busi_flat_output": True}
    kw = build_generate_prescription_kwargs(raw, output_root="/data/1/output")
    assert kw.get("busi_flat_output") is True


def test_resolve_busi_flat_output_dir_uses_output_root_directly(tmp_path):
    from algorithm.uav.prescription import resolve_prescription_output_dir

    out = tmp_path / "output"
    out.mkdir()
    out_dir, name, _prefix = resolve_prescription_output_dir(str(out), busi_flat_output=True)
    assert out_dir == str(out.resolve())
    assert name == "output"
    assert not any(p.is_dir() and p.name.startswith("202") for p in out.iterdir())


def test_run_task_uav_busi_delegates_to_canonical_flat_output_and_no_symlink(tmp_path):
    from service import uav_busi_worker as worker

    out_dir = str(tmp_path / "output")
    Path(out_dir).mkdir(parents=True)
    params = {
        "upload_mode": "multi_band",
        "busi_output_dir": out_dir,
    }
    captured: dict = {}

    def fake_run_uav(image_path, output_root, canonical_params, callback):
        captured.update(image_path=image_path, output_root=output_root, params=canonical_params)
        return {
            "stats": {"mode": "quantitative", "level_rates": [1, 2]},
            "fertilizer_f_tif": os.path.join(out_dir, "fertilizer_rgb.tif"),
            "output_dir": out_dir,
        }

    with (
        patch.object(worker, "_resolve_image_path", return_value=str(tmp_path / "image.tif")),
        patch("service.canonical_algorithm_client.run_uav", side_effect=fake_run_uav),
        patch("service.farm_scope_postprocess.mask_prescription_raster", return_value={}),
        patch.object(worker, "force_group_sidecars"),
        patch("service.uav_busi_artifacts.ensure_uav_busi_display_artifacts", return_value={}),
        patch("service.uav_busi_finalize.finalize_busi_uav_success"),
        patch("service.uav_busi_wms_service.publish_busi_uav_wms", return_value=None),
        patch.object(worker.progress_manager, "update"),
        patch.object(worker.progress_manager, "finish"),
        patch("common.algorithm_progress_bus.publish_algorithm_event"),
        patch("common.algorithm_cancel_registry.raise_if_cancelled"),
    ):
        worker.run_task_uav_busi(
            "task-flat",
            params,
            str(tmp_path / "image.tif"),
            path_mode_meta={"platform_task_id": "1", "requested_output_folder_abs": out_dir},
        )

    assert captured.get("output_root") == str(Path(out_dir).resolve())
    assert not hasattr(worker, "_symlink_or_copy_prescription_tif")
