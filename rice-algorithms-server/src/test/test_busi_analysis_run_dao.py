"""busi_analysis_run DAO 契约测试（无真实 PG）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dao import busi_analysis_run_dao as dao


def test_sql_targets_busi_table():
    assert "busi_analysis_run" in dao.INSERT_ONE_SQL
    assert "platform_task_id" in dao.INSERT_ONE_SQL
    assert "algorithm_type" in dao.INSERT_ONE_SQL
    assert "outputs_index" in dao.INSERT_ONE_SQL
    assert "alg_rgb_analysis_run" not in dao.INSERT_ONE_SQL


def test_jsonb_helper():
    assert dao._jsonb(None) == "{}"
    assert dao._jsonb({"a": 1}) == '{"a": 1}'
    assert dao._jsonb([1, 2]).startswith("[")


if __name__ == "__main__":
    test_sql_targets_busi_table()
    test_jsonb_helper()
    print("ok")
