"""rgb_run_output 须登记到 busi_analysis_run.outputs_index（禁止写旧 alg_rgb_run_output）。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dao import rgb_run_output_dao as dao


def test_dao_does_not_insert_legacy_output_table():
    src = Path(dao.__file__).read_text(encoding="utf-8").upper()
    assert "INSERT INTO PUBLIC.ALG_RGB_RUN_OUTPUT" not in src
    assert "INSERT INTO ALG_RGB_RUN_OUTPUT" not in src
    assert "BUSI_ANALYSIS_RUN" in src
    assert "OUTPUTS_INDEX" in src


def test_upsert_into_outputs_index_roundtrip():
    """无真实 PG：模拟 fetch/update，断言按 storage_role 合并。"""
    store = {"outputs": []}

    def fake_execute(sql, params=None):
        if "UPDATE" in sql.upper() and "outputs_index" in sql:
            # params: (json, run_id)
            import json

            store["outputs"] = json.loads(params[0])
            return 1
        return 0

    def fake_query_one(sql, params=None):
        if "outputs_index" in sql and "SELECT" in sql.upper():
            return (store["outputs"],)
        return None

    pg = MagicMock()
    pg.execute = fake_execute
    pg.query_one = fake_query_one

    item = {
        "output_id": 111,
        "storage_role": "prescription_map",
        "file_path_abs": r"F:\x\fertilizer_rgb.tif",
        "is_primary": True,
        "wms_eligible": True,
    }
    dao.insert_one(pg, run_id=999, item=item)
    got = dao.get_by_run_and_role(pg, run_id=999, storage_role="prescription_map")
    assert got is not None
    assert int(got["output_id"]) == 111
    assert got["storage_role"] == "prescription_map"


if __name__ == "__main__":
    test_dao_does_not_insert_legacy_output_table()
    print("ok static")
