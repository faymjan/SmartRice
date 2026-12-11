"""TDD：卫星/RGB Handler cancel 须走协作取消（非仅 ACK）。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_satellite_cancel_without_running_task_emits_cancelled():
    from common.algorithm_cancel_registry import clear
    from common.handlers import satellite_command_handler as h

    clear("2099")
    envelope = {
        "type": "satellite_prescription",
        "action": "cancel",
        "platformTaskId": "2099",
        "payload": {},
    }
    with patch("common.algorithm_progress_bus.publish_algorithm_event") as mock_pub:
        h.handle_satellite_command(envelope)
        mock_pub.assert_called_once()
        kwargs = mock_pub.call_args.kwargs
        assert kwargs["event"] == "cancelled"
        assert kwargs["platform_task_id"] == "2099"


def test_satellite_cancel_with_running_task_sets_flag_does_not_emit_yet():
    from common.algorithm_cancel_registry import clear, is_cancelled, register
    from common.handlers import satellite_command_handler as h

    clear("2100")
    register("2100", algorithm_task_id="alg-x")
    envelope = {
        "type": "satellite_prescription",
        "action": "cancel",
        "platformTaskId": "2100",
        "payload": {},
    }
    with patch("common.algorithm_progress_bus.publish_algorithm_event") as mock_pub:
        h.handle_satellite_command(envelope)
        mock_pub.assert_not_called()
        assert is_cancelled("2100")
    clear("2100")


def test_rgb_cancel_with_running_task_sets_flag_does_not_emit_yet():
    from common.algorithm_cancel_registry import clear, is_cancelled, register
    from common.handlers import rgb_command_handler as h

    clear("3100")
    register("3100", algorithm_task_id="rgb-x")
    envelope = {
        "type": "rgb_prescription",
        "action": "cancel",
        "platformTaskId": "3100",
        "payload": {},
    }
    with patch("common.algorithm_progress_bus.publish_algorithm_event") as mock_pub:
        h.handle_rgb_command(envelope)
        mock_pub.assert_not_called()
        assert is_cancelled("3100")
    clear("3100")


def test_satellite_worker_cb_raises_when_cancelled():
    """进度回调须在取消后抛 AlgorithmCancelled，避免继续 succeeded。"""
    from common.algorithm_cancel_registry import (
        AlgorithmCancelled,
        clear,
        register,
        request_cancel,
    )

    clear("2200")
    register("2200")
    request_cancel("2200")

    # 模拟 run_task_auto_rx 内 cb 开头的检查
    from common.algorithm_cancel_registry import raise_if_cancelled

    try:
        raise_if_cancelled("2200")
        assert False, "expected AlgorithmCancelled"
    except AlgorithmCancelled:
        pass
    finally:
        clear("2200")
