"""TDD：卫星 busi 专题 PNG + PDF 落盘（轻量，mock 渲染/报告）。"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_render_thematic_figure_import_resolves():
    """回归：专题图入口必须能 import，禁止再出现 No module named 'reporting'。"""
    import importlib
    import warnings

    import numpy as np

    mod = importlib.import_module("algorithm.satellite.infra.reporting")
    assert callable(getattr(mod, "render_thematic_figure"))

    from service import satellite_busi_artifacts as art

    out = Path(__file__).resolve().parents[1] / "tmp_thematic_import_probe.png"
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            art.render_thematic_figure(
                data=np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32),
                mask=None,
                pix_area_m2=None,
                title="卫星处方施肥专题图",
                unit="kg/ha",
                cmap="viridis",
                output_path=str(out),
            )
        glyph_missing = [
            w
            for w in caught
            if "Glyph" in str(w.message) and "missing" in str(w.message).lower()
        ]
        assert not glyph_missing, f"CJK font missing glyphs: {glyph_missing[:3]}"
    finally:
        if out.is_file():
            out.unlink(missing_ok=True)


def test_ensure_matplotlib_cjk_font_sets_sans_serif():
    """对齐 RGB：配置中文字体，避免标题显示为方块。"""
    import matplotlib

    from algorithm.satellite.infra.reporting import ensure_matplotlib_cjk_font

    name = ensure_matplotlib_cjk_font()
    assert name
    sans = list(matplotlib.rcParams.get("font.sans-serif") or [])
    assert sans
    assert sans[0] == name or name in sans
    assert matplotlib.rcParams.get("axes.unicode_minus") is False


def test_prescription_render_thematic_import_path():
    """prescription.render_thematic_figure 须指向 algorithm.satellite.infra.reporting。"""
    text = (
        Path(__file__).resolve().parents[1]
        / "algorithm"
        / "satellite"
        / "prescription.py"
    ).read_text(encoding="utf-8")
    assert re.search(r"(?m)^\s*import\s+reporting\b", text) is None
    assert "algorithm.satellite.infra" in text and "reporting" in text


def test_ensure_artifacts_writes_fertilizer_thematic(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        report_dir = Path(output_dir) / "report"
        report_dir.mkdir(parents=True, exist_ok=True)
        p = report_dir / "analysis_report_ms.pdf"
        p.write_bytes(b"%PDF")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
    ):
        arr = np.array([[10.0, 12.0], [11.0, 15.0]], dtype=np.float32)
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={"mode": "quantitative", "message": "ok"},
            fertilizer_array=arr,
        )
    assert "fertilizer_thematic_rgb.png" in ret["thematic_files"]
    assert (out / "fertilizer_thematic_rgb.png").is_file()
    assert ret.get("pdf_file") == "analysis_report_rgb.pdf"
    assert (out / "analysis_report_rgb.pdf").is_file()


def test_ensure_artifacts_writes_cluster_when_zone_array(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        report_dir = Path(output_dir) / "report"
        report_dir.mkdir(parents=True, exist_ok=True)
        p = report_dir / "analysis_report_ms.pdf"
        p.write_bytes(b"%PDF")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
    ):
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={},
            fertilizer_array=np.ones((2, 2), dtype=np.float32),
            zone_array=np.array([[1, 2], [2, 3]], dtype=np.float32),
        )
    assert "cluster_thematic_rgb.png" in ret["thematic_files"]


def test_ensure_artifacts_missing_input_no_throw(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts

    out = tmp_path / "empty"
    out.mkdir()
    with patch(
        "service.satellite_busi_artifacts.generate_analysis_report_from_stats",
        side_effect=RuntimeError("boom"),
    ):
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={},
        )
    assert ret["thematic_files"] == []
    assert ret.get("pdf_file") is None


def test_ensure_artifacts_pdf_failure_still_returns_thematic(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch(
            "service.satellite_busi_artifacts.generate_analysis_report_from_stats",
            side_effect=RuntimeError("pdf fail"),
        ),
    ):
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={},
            fertilizer_array=np.ones((2, 2), dtype=np.float32),
        )
    assert "fertilizer_thematic_rgb.png" in ret["thematic_files"]
    assert ret.get("pdf_file") is None


def test_ensure_artifacts_resolves_tif_under_output_dir_when_prescription_rel_only(tmp_path):
    """相对 prescription_file 时，应回退读 output_dir/fertilizer_rgb.tif。"""
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "2090" / "output"
    out.mkdir(parents=True)
    (out / "fertilizer_rgb.tif").write_bytes(b"fake-tif")

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        report_dir = Path(output_dir) / "report"
        report_dir.mkdir(parents=True, exist_ok=True)
        p = report_dir / "analysis_report_ms.pdf"
        p.write_bytes(b"%PDF")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
        patch(
            "service.satellite_busi_artifacts._try_read_tif",
            side_effect=lambda p: np.ones((2, 2), dtype=np.float32)
            if "fertilizer_rgb.tif" in str(p)
            else None,
        ) as read_tif,
    ):
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={"prescription_file": "fertilizer_rgb.tif"},
        )
    assert "fertilizer_thematic_rgb.png" in ret["thematic_files"]
    assert any("fertilizer_rgb.tif" in str(c.args[0]) for c in read_tif.call_args_list)


def test_ensure_artifacts_uses_fertilizer_abs_kwarg(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()
    abs_tif = tmp_path / "elsewhere" / "rx.tif"
    abs_tif.parent.mkdir()
    abs_tif.write_bytes(b"x")

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        p = Path(output_dir) / "report" / "analysis_report_ms.pdf"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"%PDF")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
        patch(
            "service.satellite_busi_artifacts._try_read_tif",
            return_value=np.ones((2, 2), dtype=np.float32),
        ) as read_tif,
    ):
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={},
            fertilizer_abs=str(abs_tif),
        )
    assert "fertilizer_thematic_rgb.png" in ret["thematic_files"]
    read_tif.assert_called()
    assert str(abs_tif) in str(read_tif.call_args.args[0])


def test_normalize_satellite_report_stats_maps_mu_to_ha():
    from service.satellite_busi_artifacts import normalize_satellite_report_stats
    import numpy as np

    stats = normalize_satellite_report_stats(
        {
            "total_area_mu": 15.0,
            "avg_fertilizer_per_mu": 10.0,
            "total_fertilizer_kg": 140346.0,
        },
        fertilizer_array=np.array([[10.0, 20.0], [15.0, 12.0]], dtype=np.float32),
        platform_task_id="2090718599294636033",
    )
    assert abs(float(stats["total_area_ha"]) - 1.0) < 1e-6
    assert abs(float(stats["mean_f"]) - 150.0) < 1e-6
    assert float(stats["min_f"]) == 150.0
    assert float(stats["max_f"]) == 300.0
    assert float(stats["total_fertilizer_kg"]) == 140346.0
    assert stats.get("task_id") == "2090718599294636033"


def test_normalize_ignores_nodata_negative_range():
    """栅格 nodata=-9999 不得乘 15 变成 -149985。"""
    from service.satellite_busi_artifacts import normalize_satellite_report_stats
    import numpy as np

    arr = np.array([[-9999.0, 15.0], [14.5, -9999.0]], dtype=np.float32)
    stats = normalize_satellite_report_stats(
        {"avg_fertilizer_per_mu": 15.0, "total_area_mu": 15.0},
        fertilizer_array=arr,
    )
    assert float(stats["min_f"]) > 0
    assert float(stats["max_f"]) > 0
    assert float(stats["min_f"]) == 217.5  # 14.5 * 15
    assert float(stats["max_f"]) == 225.0  # 15 * 15


def test_prepare_fertilizer_thematic_display_masks_nodata_and_scales_to_ha():
    """专题图展示：剔 nodata，有效像元 ×15 为 kg/ha。"""
    from service.satellite_busi_artifacts import prepare_fertilizer_thematic_display
    import numpy as np

    arr = np.array([[-9999.0, 15.0], [14.5, -9999.0]], dtype=np.float32)
    display, valid = prepare_fertilizer_thematic_display(arr)
    assert valid.dtype == bool or np.issubdtype(valid.dtype, np.bool_)
    assert int(valid.sum()) == 2
    assert not bool(valid[0, 0]) and not bool(valid[1, 1])
    vals = display[valid]
    assert float(np.nanmin(vals)) == 217.5
    assert float(np.nanmax(vals)) == 225.0
    assert float(np.nanmin(display)) >= 0.0 or np.isnan(float(np.nanmin(display)))
    assert np.all(np.isnan(display[~valid]))


def test_ensure_artifacts_passes_valid_mask_and_ha_array_to_thematic(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()
    captured: dict = {}

    def fake_render(**kwargs):
        captured["kwargs"] = dict(kwargs)
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        p = Path(output_dir) / "analysis_report_rgb.pdf"
        p.write_bytes(b"%PDF")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
    ):
        ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={"platform_task_id": "1"},
            fertilizer_array=np.array([[-9999.0, 10.0], [12.0, -9999.0]], dtype=np.float32),
        )
    kw = captured["kwargs"]
    assert kw.get("mask") is not None
    mask = np.asarray(kw["mask"], dtype=bool)
    data = np.asarray(kw["data"], dtype=np.float32)
    assert int(mask.sum()) == 2
    assert float(np.nanmin(data[mask])) >= 0.0
    assert abs(float(np.nanmin(data[mask])) - 150.0) < 1e-3
    assert abs(float(np.nanmax(data[mask])) - 180.0) < 1e-3
    assert kw.get("unit") == "kg/ha"


def test_ensure_artifacts_single_pdf_no_report_subdir(tmp_path):
    """busi 目录只保留 analysis_report_rgb.pdf，不残留 report/analysis_report_ms.pdf。"""
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        report_dir = Path(output_dir) / "report"
        report_dir.mkdir(parents=True, exist_ok=True)
        p = report_dir / "analysis_report_ms.pdf"
        p.write_bytes(b"%PDF-ms")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
    ):
        ret = ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={"platform_task_id": "1"},
            fertilizer_array=np.array([[10.0, 12.0]], dtype=np.float32),
        )
    assert ret.get("pdf_file") == "analysis_report_rgb.pdf"
    assert (out / "analysis_report_rgb.pdf").is_file()
    assert not (out / "report" / "analysis_report_ms.pdf").exists()


def test_cleanup_removes_dji_zip_keeps_platform_bundle(tmp_path):
    from service.satellite_busi_artifacts import cleanup_busi_sidecar_outputs

    out = tmp_path / "output"
    out.mkdir()
    (out / "project_all_bundle.zip").write_bytes(b"PK")
    (out / "fertilizer_rgb_Prescription_DJI_Prescription.zip").write_bytes(b"PK")
    report = out / "report"
    report.mkdir()
    (report / "analysis_report_ms.pdf").write_bytes(b"%PDF")

    cleanup_busi_sidecar_outputs(str(out))
    assert (out / "project_all_bundle.zip").is_file()
    assert not (out / "fertilizer_rgb_Prescription_DJI_Prescription.zip").exists()
    assert not (report / "analysis_report_ms.pdf").exists()


def test_ensure_artifacts_passes_normalized_stats_and_task_id(tmp_path):
    from service.satellite_busi_artifacts import ensure_satellite_display_artifacts
    import numpy as np

    out = tmp_path / "output"
    out.mkdir()
    captured = {}

    def fake_render(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"PNG")

    def fake_pdf(*, result, stats, output_dir):
        captured["stats"] = dict(stats)
        captured["result"] = dict(result)
        p = Path(output_dir) / "report" / "analysis_report_ms.pdf"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"%PDF")
        return {"report_path": str(p)}

    with (
        patch("service.satellite_busi_artifacts.render_thematic_figure", side_effect=fake_render),
        patch("service.satellite_busi_artifacts.generate_analysis_report_from_stats", side_effect=fake_pdf),
    ):
        ensure_satellite_display_artifacts(
            output_dir=str(out),
            response_data={
                "mode": "quantitative",
                "platform_task_id": "2090",
                "statistics": {
                    "total_area_mu": 30.0,
                    "avg_fertilizer_per_mu": 12.0,
                    "total_fertilizer_kg": 100.0,
                },
            },
            fertilizer_array=np.array([[5.0, 7.0]], dtype=np.float32),
        )
    assert "total_area_ha" in captured["stats"]
    assert captured["stats"]["mean_f"] == 180.0
    assert str(captured["result"].get("platform_task_id") or captured["result"].get("task_id")) == "2090"


def test_prepare_on_real_task_output_tif_skips_if_missing():
    """本地验收产物存在时：真实 TIF 有效范围 ≥0 且为 kg/ha 量级。"""
    import numpy as np
    import pytest
    from service.satellite_busi_artifacts import prepare_fertilizer_thematic_display

    tif = Path(r"F:\data\prescription-upload\2090730538620026881\output\fertilizer_rgb.tif")
    if not tif.is_file():
        pytest.skip("real task output tif not present")
    try:
        import tifffile
    except ImportError:
        pytest.skip("tifffile not available")
    arr = np.asarray(tifffile.imread(str(tif)), dtype=np.float32)
    display, valid = prepare_fertilizer_thematic_display(arr)
    assert int(valid.sum()) > 0
    vals = display[valid]
    assert float(np.nanmin(vals)) >= 0.0
    # 亩制约 10~20 ×15 → 百公斤级 kg/ha，绝非 -9999
    assert float(np.nanmax(vals)) < 5000.0
    assert float(np.nanmax(vals)) > 50.0
