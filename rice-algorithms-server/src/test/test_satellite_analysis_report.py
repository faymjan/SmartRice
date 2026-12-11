"""TDD：卫星分析 PDF 须嵌入施肥专题图与描述文本。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _tiny_png(path: Path) -> None:
    from PIL import Image as PILImage

    PILImage.new("RGB", (8, 8), color=(200, 80, 40)).save(path, format="PNG")


def test_build_report_story_includes_thematic_image_and_caption(tmp_path):
    from reportlab.platypus import Image, Paragraph

    from algorithm.satellite.report import build_analysis_report_story

    out = tmp_path / "output"
    out.mkdir()
    png = out / "fertilizer_thematic_rgb.png"
    _tiny_png(png)

    story = build_analysis_report_story(
        result={"platform_task_id": "2090", "mode": "quantitative"},
        stats={
            "total_area_ha": 1.0,
            "min_f": 190.0,
            "max_f": 230.0,
            "mean_f": 220.0,
            "total_fertilizer_kg": 100.0,
            "crop": "水稻",
        },
        output_dir=str(out),
    )
    types = [type(x).__name__ for x in story]
    assert "Image" in types
    images = [x for x in story if isinstance(x, Image)]
    assert images
    assert Path(images[0].filename).name == "fertilizer_thematic_rgb.png"

    texts = []
    for x in story:
        if isinstance(x, Paragraph):
            texts.append(x.getPlainText())
    joined = "\n".join(texts)
    assert "专题图" in joined
    assert "kg/ha" in joined
    assert "推荐施肥" in joined or "施肥量" in joined


def test_generate_report_pdf_embeds_thematic_when_png_present(tmp_path):
    from algorithm.satellite.report import generate_analysis_report_from_stats

    out = tmp_path / "output"
    out.mkdir()
    _tiny_png(out / "fertilizer_thematic_rgb.png")

    ret = generate_analysis_report_from_stats(
        result={"platform_task_id": "2090", "mode": "quantitative"},
        stats={
            "total_area_ha": 1.0,
            "min_f": 190.0,
            "max_f": 230.0,
            "mean_f": 220.0,
            "total_fertilizer_kg": 50.0,
        },
        output_dir=str(out),
    )
    pdf = Path(ret["report_path"])
    assert pdf.is_file()
    raw = pdf.read_bytes()
    # reportlab 嵌入位图时 PDF 中会出现图像对象标记
    assert b"/XObject" in raw or b"/Image" in raw
    assert pdf.stat().st_size > 2000


def test_generate_report_without_thematic_still_succeeds(tmp_path):
    from algorithm.satellite.report import generate_analysis_report_from_stats

    out = tmp_path / "output"
    out.mkdir()
    ret = generate_analysis_report_from_stats(
        result={"platform_task_id": "1", "mode": "quantitative"},
        stats={"total_area_ha": 1.0, "min_f": 1.0, "max_f": 2.0, "mean_f": 1.5},
        output_dir=str(out),
    )
    assert Path(ret["report_path"]).is_file()


def test_busi_artifacts_report_import_bypasses_prescription():
    """busi PDF 入口不得经 prescription（避免 sklearn/pyarrow 等重依赖）。"""
    text = (
        Path(__file__).resolve().parents[1]
        / "service"
        / "satellite_busi_artifacts.py"
    ).read_text(encoding="utf-8")
    assert "algorithm.satellite.report" in text
    assert "from algorithm.satellite.prescription import generate_analysis_report" not in text
