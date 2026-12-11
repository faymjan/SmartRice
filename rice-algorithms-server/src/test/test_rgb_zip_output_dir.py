"""ZIP 打包须用账本中的绝对 output_dir，不能仅凭 taskId 基名。"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_absolute_output_dir_from_run_entity_prefers_result_snapshot(tmp_path):
    from service import rgb_algorithm_service as svc

    out = tmp_path / "2090" / "output"
    out.mkdir(parents=True)
    entity = SimpleNamespace(
        task_dir="2090",
        result_snapshot={"output_dir": str(out), "task_dir": "2090"},
        input_snapshot={},
    )
    got = svc._absolute_output_dir_from_run_entity(entity)
    assert Path(got).resolve() == out.resolve()


def test_absolute_output_dir_from_run_entity_falls_back_input_snapshot(tmp_path):
    from service import rgb_algorithm_service as svc

    out = tmp_path / "42" / "output"
    out.mkdir(parents=True)
    entity = SimpleNamespace(
        task_dir="42",
        result_snapshot={},
        input_snapshot={"output_root": str(out)},
    )
    got = svc._absolute_output_dir_from_run_entity(entity)
    assert Path(got).resolve() == out.resolve()


def test_resolve_download_zip_path_excludes_nested_zips(tmp_path):
    """整包不得再打入 *_DJI_Prescription.zip 等已有 zip（避免嵌套）。"""
    from unittest.mock import patch

    from service import rgb_algorithm_service as svc

    out = tmp_path / "1" / "output"
    out.mkdir(parents=True)
    (out / "fertilizer_rgb.tif").write_bytes(b"TIF")
    (out / "analysis_report_rgb.pdf").write_bytes(b"%PDF")
    (out / "fertilizer_rgb_Prescription_DJI_Prescription.zip").write_bytes(b"PK")

    captured: dict = {}

    def fake_build(out_dir: str, all_rel: list, zip_path: str):
        captured["all_rel"] = list(all_rel)
        Path(zip_path).write_bytes(b"PK")

    with patch.object(svc, "build_zip_from_files", side_effect=fake_build):
        zip_path = svc.resolve_download_zip_path(str(out))
    assert zip_path.is_file()
    names = [n.replace("\\", "/").lower() for n in captured["all_rel"]]
    assert any(n.endswith("fertilizer_rgb.tif") for n in names)
    assert any("analysis_report_rgb.pdf" in n for n in names)
    assert not any(n.endswith(".zip") for n in names)
    # 建包后清掉大疆侧车 zip，目录只留 project_all_bundle.zip
    assert (out / "project_all_bundle.zip").is_file()
    assert not (out / "fertilizer_rgb_Prescription_DJI_Prescription.zip").exists()


def test_resolve_download_zip_path_accepts_absolute(tmp_path):
    from unittest.mock import patch

    from service import rgb_algorithm_service as svc

    out = tmp_path / "1" / "output"
    out.mkdir(parents=True)
    (out / "a.txt").write_text("x", encoding="utf-8")

    def fake_build(out_dir: str, all_rel: list, zip_path: str):
        Path(zip_path).write_bytes(b"PK")

    with patch.object(svc, "build_zip_from_files", side_effect=fake_build):
        zip_path = svc.resolve_download_zip_path(str(out))
    assert zip_path.is_file()
    assert zip_path.name == "project_all_bundle.zip"
