"""UAV 命令 Handler 契约与 cancel 协作。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_handle_start_single_band_passes_band_paths():
    from common.handlers import uav_command_handler as h

    band_paths = {
        "image_r": r"F:\data\1\input\image_r.tif",
        "image_g": r"F:\data\1\input\image_g.tif",
        "image_re": r"F:\data\1\input\image_re.tif",
        "image_nir": r"F:\data\1\input\image_nir.tif",
    }
    envelope = {
        "messageId": "m1",
        "type": "uav_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {
            "uploadMode": "single_band",
            "outputDir": r"F:\data\1\output",
            "bandPaths": band_paths,
        },
    }
    with patch.object(
        h, "start_uav_from_busi", return_value={"task_id": "t1", "run_id": "9"}
    ) as mock_start:
        h.handle_uav_command(envelope)
        kwargs = mock_start.call_args.kwargs
        assert kwargs["upload_mode"] == "single_band"
        assert kwargs["band_paths"] == band_paths
        assert kwargs["image_path"] is None


def test_uav_cancel_without_running_task_emits_cancelled():
    from common.algorithm_cancel_registry import clear
    from common.handlers import uav_command_handler as h

    clear("4099")
    envelope = {
        "type": "uav_prescription",
        "action": "cancel",
        "platformTaskId": "4099",
        "payload": {},
    }
    with patch("common.algorithm_progress_bus.publish_algorithm_event") as mock_pub:
        h.handle_uav_command(envelope)
        mock_pub.assert_called_once()
        kwargs = mock_pub.call_args.kwargs
        assert kwargs["event"] == "cancelled"
        assert kwargs["type"] == "uav_prescription"
        assert kwargs["platform_task_id"] == "4099"


def test_uav_cancel_with_running_task_sets_flag_does_not_emit_yet():
    from common.algorithm_cancel_registry import clear, is_cancelled, register
    from common.handlers import uav_command_handler as h

    clear("4100")
    register("4100", algorithm_task_id="uav-x")
    envelope = {
        "type": "uav_prescription",
        "action": "cancel",
        "platformTaskId": "4100",
        "payload": {},
    }
    with patch("common.algorithm_progress_bus.publish_algorithm_event") as mock_pub:
        h.handle_uav_command(envelope)
        mock_pub.assert_not_called()
        assert is_cancelled("4100")
    clear("4100")


def test_worker_imports_uav_handler():
    src = (ROOT / "common" / "algorithm_commands_worker.py").read_text(encoding="utf-8")
    assert "uav_command_handler" in src
