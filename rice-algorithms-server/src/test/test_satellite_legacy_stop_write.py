"""全量拔根：legacy 假开关已移除；WMS 必须有 platform_task_id。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_should_write_legacy_removed():
    import service.satellite_busi_finalize as fin

    assert not hasattr(fin, "should_write_legacy_alg_ledger")


def test_resolve_wms_busi_with_ptid():
    from service.satellite_busi_finalize import resolve_auto_rx_wms_publisher

    kind, fn_name = resolve_auto_rx_wms_publisher("2090")
    assert kind == "busi"
    assert fn_name == "publish_busi_satellite_wms"


def test_resolve_wms_requires_ptid():
    from service.satellite_busi_finalize import resolve_auto_rx_wms_publisher

    try:
        resolve_auto_rx_wms_publisher(None)
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "platform_task_id" in str(exc)
