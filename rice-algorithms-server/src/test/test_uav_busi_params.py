"""TDD：busi inputParams 须映射为 generate_prescription 合法关键字（禁止 ns 等小写泄漏）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_build_generate_prescription_kwargs_maps_java_fields():
    from service.uav_busi_params import build_generate_prescription_kwargs, _GENERATE_PRESCRIPTION_KEYS

    raw = {
        "ns": 120,
        "dat": 45,
        "fertilizerType": "urea",
        "nitrogenPercent": 46,
        "levels": 5,
        "classificationMode": "quantile",
        "bandOrder": "AUTO",
        "uploadMode": "multi_band",
        "prescription_task_id": "2091089894536232961",
        "upload_mode": "multi_band",
        "busi_output_dir": r"D:\data\prescription-upload\2091089894536232961\output",
        "rProduct": 15,
        "vegIndexMode": "auto",
    }
    out_dir = r"D:\data\prescription-upload\2091089894536232961\output"
    kw = build_generate_prescription_kwargs(raw, output_root=out_dir)

    assert "ns" not in kw
    assert "dat" not in kw
    assert "prescription_task_id" not in kw
    assert kw["Ns"] == 120
    assert kw["DAT"] == 45
    assert kw["fertilizer_type"] == "urea"
    assert kw["nitrogen_percent"] == 46
    assert kw["levels"] == 5
    assert kw["classification_mode"] == "quantile"
    assert kw["band_order"] == "AUTO"
    assert kw["output_root"] == out_dir

    assert set(kw.keys()).issubset(_GENERATE_PRESCRIPTION_KEYS)


def test_scoped_uav_busi_output_base_sets_env():
    from service.uav_busi_params import scoped_uav_busi_output_base

    prev = os.environ.get("OUTPUT_BASE")
    home = r"D:\data\prescription-upload\2091089894536232961"
    try:
        with scoped_uav_busi_output_base(home):
            assert os.environ.get("OUTPUT_BASE") == str(Path(home).resolve())
    finally:
        if prev is None:
            os.environ.pop("OUTPUT_BASE", None)
        else:
            os.environ["OUTPUT_BASE"] = prev


def test_run_task_uav_busi_output_root_is_busi_output_dir_not_task_home():
    import os

    from service import uav_busi_worker as worker

    out_dir = r"D:\data\prescription-upload\2091089894536232961\output"
    task_home = r"D:\data\prescription-upload\2091089894536232961"
    params = {
        "ns": 100,
        "dat": 30,
        "upload_mode": "multi_band",
        "prescription_task_id": "2091089894536232961",
        "busi_output_dir": out_dir,
    }
    fake_image = r"D:\data\prescription-upload\2091089894536232961\input\image.tif"
    captured: dict = {}
    def fake_run_uav(image_path, output_root, canonical_params, callback):
        captured.update(image_path=image_path, output_root=output_root, params=canonical_params)
        return {
            "stats": {"mode": "quantitative"},
            "fertilizer_f_tif": None,
            "output_dir": out_dir,
        }

    with (
        patch.object(worker, "_resolve_image_path", return_value=fake_image),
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
            "task-output-root",
            params,
            fake_image,
            path_mode_meta={
                "platform_task_id": "2091089894536232961",
                "requested_output_folder_abs": out_dir,
                "upload_mode": "multi_band",
            },
        )

    assert captured.get("output_root") == str(Path(out_dir).resolve())
    assert captured.get("output_root") != task_home


def test_run_task_uav_busi_passes_params_to_canonical_adapter():
    from service import uav_busi_worker as worker

    params = {
        "ns": 100,
        "dat": 30,
        "fertilizerType": "urea",
        "levels": 5,
        "upload_mode": "multi_band",
        "prescription_task_id": "2091089894536232961",
        "busi_output_dir": r"D:\data\prescription-upload\2091089894536232961\output",
        "output_root": r"D:\data\prescription-upload\2091089894536232961\output",
    }
    out_dir = params["busi_output_dir"]
    fake_image = r"D:\data\prescription-upload\2091089894536232961\image.tif"

    captured: dict = {}

    def fake_run_uav(image_path, output_root, canonical_params, callback):
        captured.update(image_path=image_path, output_root=output_root, params=canonical_params)
        return {
            "stats": {"mode": "quantitative"},
            "fertilizer_f_tif": None,
            "output_dir": out_dir,
        }

    with (
        patch.object(worker, "_resolve_image_path", return_value=fake_image),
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
            "task-test",
            params,
            fake_image,
            path_mode_meta={
                "platform_task_id": "2091089894536232961",
                "run_id": "2091093105624354816",
                "requested_output_folder_abs": out_dir,
                "upload_mode": "multi_band",
            },
        )

    assert captured["output_root"] == str(Path(out_dir).resolve())
    assert captured["params"]["ns"] == 100
    assert captured["params"]["dat"] == 30
    assert "_service_area_scope" not in captured["params"]
