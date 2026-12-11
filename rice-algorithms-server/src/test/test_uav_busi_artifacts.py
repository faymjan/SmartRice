"""TDD：UAV busi 专题图/PDF 直写 output/ 根目录。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_uav_artifacts_constants_align_busi_whitelist():
    from service import uav_busi_artifacts as art

    assert art.FERTILIZER_THEMATIC == "fertilizer_thematic_rgb.png"
    assert art.AGB_THEMATIC == "agb_thematic_rgb.png"
    assert art.PNC_THEMATIC == "pnc_thematic_rgb.png"
    assert art.NNI_THEMATIC == "nni_thematic_rgb.png"
    assert art.CLUSTER_THEMATIC == "cluster_thematic_rgb.png"


def test_ensure_uav_busi_display_artifacts_writes_fertilizer_thematic(tmp_path):
    from service import uav_busi_artifacts as art

    out = tmp_path / "output"
    out.mkdir()
    fertilizer_tif = out / "fertilizer_rgb.tif"
    _write_fake_tif(fertilizer_tif, np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32))

    rendered: list[dict] = []

    def fake_render(**kwargs):
        rendered.append(kwargs)
        Path(kwargs["output_path"]).write_bytes(b"png")

    with patch.object(art, "render_thematic_figure", side_effect=fake_render):
        ret = art.ensure_uav_busi_display_artifacts(
            output_dir=str(out),
            response_data={"platform_task_id": "99"},
            fertilizer_abs=str(fertilizer_tif),
        )

    assert (out / art.FERTILIZER_THEMATIC).is_file()
    assert art.FERTILIZER_THEMATIC in ret["thematic_files"]
    assert rendered[0]["title"] == "无人机多光谱处方施肥专题图"
    assert "卫星" not in rendered[0]["title"]


def test_ensure_uav_busi_display_artifacts_writes_agb_pnc_nni_cluster_when_tifs_exist(tmp_path):
    from service import uav_busi_artifacts as art

    out = tmp_path / "output"
    out.mkdir()
    _write_fake_tif(out / "fertilizer_rgb.tif", np.ones((2, 2), dtype=np.float32))
    _write_fake_tif(out / "agb_ms.tif", np.ones((2, 2), dtype=np.float32) * 100)
    _write_fake_tif(out / "pnc_ms.tif", np.ones((2, 2), dtype=np.float32) * 0.02)
    _write_fake_tif(out / "nni_ms.tif", np.ones((2, 2), dtype=np.float32) * 1.1)
    _write_fake_tif(out / "cluster_labels_ms.tif", np.array([[0, 1], [2, 1]], dtype=np.float32))

    with patch.object(art, "render_thematic_figure", side_effect=_fake_render_png):
        ret = art.ensure_uav_busi_display_artifacts(
            output_dir=str(out),
            response_data={"stats": {"level_rates": [1, 2, 3]}},
            fertilizer_abs=str(out / "fertilizer_rgb.tif"),
        )

    for name in (
        art.FERTILIZER_THEMATIC,
        art.AGB_THEMATIC,
        art.PNC_THEMATIC,
        art.NNI_THEMATIC,
        art.CLUSTER_THEMATIC,
    ):
        assert (out / name).is_file()
        assert name in ret["thematic_files"]


def test_ensure_uav_busi_display_artifacts_skips_missing_derivatives(tmp_path):
    from service import uav_busi_artifacts as art

    out = tmp_path / "output"
    out.mkdir()
    _write_fake_tif(out / "fertilizer_rgb.tif", np.ones((2, 2), dtype=np.float32))

    with patch.object(art, "render_thematic_figure", side_effect=_fake_render_png):
        ret = art.ensure_uav_busi_display_artifacts(
            output_dir=str(out),
            response_data={},
            fertilizer_abs=str(out / "fertilizer_rgb.tif"),
        )

    assert ret["thematic_files"] == [art.FERTILIZER_THEMATIC]
    assert not (out / art.AGB_THEMATIC).exists()


def _fake_render_png(**kwargs):
    Path(kwargs["output_path"]).write_bytes(b"png")


def _write_fake_tif(path: Path, arr: np.ndarray) -> None:
    import rasterio
    from rasterio.transform import Affine

    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=arr.shape[0],
        width=arr.shape[1],
        count=1,
        dtype=arr.dtype,
        crs="EPSG:4326",
        transform=Affine.translation(0, 0) * Affine.scale(1, -1),
    ) as dst:
        dst.write(arr, 1)
