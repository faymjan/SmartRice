"""卫星 busi 产物路径：仅消费绝对 outputDir。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_ensure_absolute_output_dir_creates(tmp_path):
    from service import satellite_busi_paths as paths

    out = tmp_path / "42" / "output"
    got = paths.ensure_absolute_output_dir(str(out))
    assert got.is_dir()
    assert got == out.resolve()


def test_ensure_absolute_output_dir_rejects_relative():
    from service import satellite_busi_paths as paths

    with pytest.raises(ValueError, match="绝对"):
        paths.ensure_absolute_output_dir("relative/output")


def test_ensure_absolute_output_dir_rejects_empty():
    from service import satellite_busi_paths as paths

    with pytest.raises(ValueError, match="不能为空"):
        paths.ensure_absolute_output_dir("")


def test_task_home_from_output_dir(tmp_path):
    from service import satellite_busi_paths as paths

    out = tmp_path / "99" / "output"
    out.mkdir(parents=True)
    assert paths.task_home_from_output_dir(out) == (tmp_path / "99").resolve()
