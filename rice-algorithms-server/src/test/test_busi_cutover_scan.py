"""P3/B3：新栈主写断言 — dao 不得 INSERT 旧 alg_rgb / 旧 tb 账本表。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DAO_DIR = ROOT / "dao"

_LEGACY_INSERT_NEEDLES = (
    "INSERT INTO PUBLIC.ALG_RGB_ANALYSIS_RUN",
    "INSERT INTO ALG_RGB_ANALYSIS_RUN",
    "INSERT INTO PUBLIC.ALG_RGB_RUN_OUTPUT",
    "INSERT INTO ALG_RGB_RUN_OUTPUT",
    "INSERT INTO PUBLIC.TB_PRESCRIPTION_ARTIFACT_PACKAGE",
    "INSERT INTO TB_PRESCRIPTION_ARTIFACT_PACKAGE",
    "INSERT INTO PUBLIC.TB_COG_TRANSFER_TASK",
    "INSERT INTO TB_COG_TRANSFER_TASK",
)


def test_no_new_insert_into_legacy_rgb_run_table():
    offenders = []
    for path in DAO_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        upper = text.upper()
        for needle in _LEGACY_INSERT_NEEDLES:
            if needle in upper:
                offenders.append(f"{path.name}:{needle}")
    assert not offenders, f"legacy insert still present: {offenders}"


def test_busi_analysis_run_dao_present():
    from dao import busi_analysis_run_dao as dao

    assert "busi_analysis_run" in dao.INSERT_ONE_SQL
    assert "platform_task_id" in dao.INSERT_ONE_SQL


def test_zip_writes_busi_jsonb():
    text = (DAO_DIR / "busi_prescription_task_zip_dao.py").read_text(encoding="utf-8")
    assert "zip_package" in text


def test_java_cog_service_does_not_import_legacy_mapper():
    """T1：Java CogTransfer 实现不得再依赖 CogTransferTaskMapper。"""
    # __file__ = .../rice-algorithms-server/src/test/this.py → parents[3]=CODE
    code_root = Path(__file__).resolve().parents[3]
    roots = [
        code_root / "server" / "smart-rice-business",
        Path(__file__).resolve().parents[2].parent / "server" / "smart-rice-business",
    ]
    impl = None
    for root in roots:
        cand = root / "src/main/java/com/smartrice/gis/service/impl/CogTransferTaskServiceImpl.java"
        if cand.is_file():
            impl = cand
            break
    assert impl is not None, f"CogTransferTaskServiceImpl.java not found under {roots}"
    text = impl.read_text(encoding="utf-8")
    assert "CogTransferTaskMapper" not in text
    assert "BusiPrescriptionTaskMapper" in text


if __name__ == "__main__":
    test_no_new_insert_into_legacy_rgb_run_table()
    test_busi_analysis_run_dao_present()
    test_zip_writes_busi_jsonb()
    test_java_cog_service_does_not_import_legacy_mapper()
    print("ok")
