"""TDD：消息化须由 Java 传绝对 outputDir；Python 不再配置 upload-temp-dir。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SERVER_ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_application_yml_has_no_upload_temp_dir():
    yml = SERVER_ROOT / "application.yml"
    text = yml.read_text(encoding="utf-8")
    assert "upload-temp-dir:" not in text
    assert "prescription-upload-dir:" not in text


def test_no_get_prescription_upload_dir_in_config():
    from config import rgb_fertilizer_config as cfg

    assert not hasattr(cfg, "get_prescription_upload_dir")
    assert not hasattr(cfg, "get_upload_temp_dir")


def test_rgb_handler_requires_output_dir():
    from common.handlers import rgb_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "rgb_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {"imagePath": r"F:\data\prescription-upload\1\image.tif"},
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_rgb_command(envelope)
        mock_emit.assert_called()
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"
        assert "outputDir" in str(env.get("message", "")).lower() or "output" in str(
            env.get("message", "")
        ).lower()


def test_satellite_handler_requires_output_dir():
    from common.handlers import satellite_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "satellite_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {
            "aoiGeojson": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
            "inputParams": {"dateStart": "2024-06-01", "dateEnd": "2024-06-30"},
        },
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_satellite_command(envelope)
        mock_emit.assert_called()
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"
        msg = str(env.get("message", "")).lower()
        assert "output" in msg


def test_rgb_handler_passes_output_dir_to_start():
    from common.handlers import rgb_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "rgb_prescription",
        "action": "start",
        "platformTaskId": "42",
        "ts": 1,
        "payload": {
            "imagePath": r"F:\data\prescription-upload\42\image.tif",
            "outputDir": r"F:\data\prescription-upload\42\output",
        },
    }
    with patch.object(
        h, "start_prescription_from_path", return_value={"task_id": "t1", "run_id": "9"}
    ) as mock_start:
        h.handle_rgb_command(envelope)
        kwargs = mock_start.call_args.kwargs
        assert kwargs["output_dir"] == r"F:\data\prescription-upload\42\output"
        assert kwargs["prescription_task_id"] == "42"


def test_satellite_handler_passes_output_dir_to_start():
    from common.handlers import satellite_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "satellite_prescription",
        "action": "start",
        "platformTaskId": "42",
        "ts": 1,
        "payload": {
            "aoiGeojson": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
            "inputParams": {"dateStart": "2024-06-01", "dateEnd": "2024-06-30"},
            "outputDir": r"F:\data\prescription-upload\42\output",
        },
    }
    with patch.object(
        h, "start_satellite_from_busi", return_value={"task_id": "t1", "run_id": "9"}
    ) as mock_start:
        h.handle_satellite_command(envelope)
        kwargs = mock_start.call_args.kwargs
        assert kwargs["output_dir"] == r"F:\data\prescription-upload\42\output"


if __name__ == "__main__":
    # Will fail until impl
    for fn in [
        test_application_yml_has_no_upload_temp_dir,
        test_rgb_handler_requires_output_dir,
        test_satellite_handler_requires_output_dir,
    ]:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
