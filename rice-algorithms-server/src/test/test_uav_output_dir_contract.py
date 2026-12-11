"""TDD：UAV 消息化须由 Java 传绝对 outputDir 与输入路径。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_uav_handler_module_exists():
    from common.handlers import uav_command_handler as h

    assert hasattr(h, "handle_uav_command")
    assert h.TYPE_UAV == "uav_prescription"


def test_uav_handler_requires_output_dir():
    from common.handlers import uav_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "uav_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {
            "uploadMode": "multi_band",
            "imagePath": r"F:\data\prescription-upload\1\input\image.tif",
        },
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_uav_command(envelope)
        mock_emit.assert_called()
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"
        assert "output" in str(env.get("message", "")).lower()


def test_uav_handler_multi_band_passes_output_dir():
    from common.handlers import uav_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "uav_prescription",
        "action": "start",
        "platformTaskId": "42",
        "ts": 1,
        "payload": {
            "uploadMode": "multi_band",
            "imagePath": r"F:\data\prescription-upload\42\input\image.tif",
            "outputDir": r"F:\data\prescription-upload\42\output",
            "inputParams": {"Ns": 100, "DAT": 30},
        },
    }
    with patch.object(
        h, "start_uav_from_busi", return_value={"task_id": "t1", "run_id": "9"}
    ) as mock_start:
        h.handle_uav_command(envelope)
        kwargs = mock_start.call_args.kwargs
        assert kwargs["output_dir"] == r"F:\data\prescription-upload\42\output"
        assert kwargs["prescription_task_id"] == "42"
        assert kwargs["upload_mode"] == "multi_band"


def test_uav_handler_single_band_requires_band_paths():
    from common.handlers import uav_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "uav_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {
            "uploadMode": "single_band",
            "outputDir": r"F:\data\prescription-upload\1\output",
            "bandPaths": {"image_r": r"F:\data\prescription-upload\1\input\image_r.tif"},
        },
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_uav_command(envelope)
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"
        msg = str(env.get("message", "")).lower()
        assert "band" in msg or "nir" in msg or "path" in msg
