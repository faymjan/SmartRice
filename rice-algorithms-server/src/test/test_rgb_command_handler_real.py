"""RGB 命令 Handler：须调用真算入口（非 stub）。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_handle_start_calls_start_prescription_from_path():
    from common.handlers import rgb_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "rgb_prescription",
        "action": "start",
        "platformTaskId": "123456789",
        "ts": 1,
        "payload": {
            "imagePath": r"F:\upload\123456789\image.tif",
            "outputDir": r"F:\upload\123456789\output",
            "inputParams": {"Ns": 100, "DAT": 30},
        },
    }
    with patch.object(
        h, "start_prescription_from_path", return_value={"task_id": "uuid-1", "run_id": "99"}
    ) as mock_start:
        h.handle_rgb_command(envelope)
        mock_start.assert_called_once()
        kwargs = mock_start.call_args.kwargs
        assert kwargs["image_path"] == r"F:\upload\123456789\image.tif"
        assert kwargs["prescription_task_id"] == "123456789"
        assert kwargs["output_dir"] == r"F:\upload\123456789\output"
        assert kwargs["input_params"]["Ns"] == 100


def test_handle_start_requires_image_path_emits_failed():
    from common.handlers import rgb_command_handler as h

    envelope = {
        "messageId": "m2",
        "type": "rgb_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {},
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_rgb_command(envelope)
        mock_emit.assert_called()
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"


def test_publish_algorithm_event_body_has_action_and_message_id():
    """A0：双写 Stream 的 JSON 须含 action/messageId，供 Java envelope 校验。"""
    from common import algorithm_progress_bus as bus

    captured = {}

    class FakeClient:
        def publish(self, channel, raw):
            captured["pubsub"] = raw
            return 1

        def xadd(self, stream, fields):
            captured["stream"] = fields.get("payload")
            return b"1-0"

    class FakeRedis:
        client = FakeClient()

    with patch("config.deps.get_redis_db", return_value=FakeRedis()):
        ok = bus.publish_algorithm_event(
            type=bus.TYPE_RGB_PRESCRIPTION,
            event="progress",
            platform_task_id="42",
            progress=10,
            message="hi",
            payload={"runId": "7"},
        )
    assert ok
    import json

    body = json.loads(captured["pubsub"])
    assert body["action"] == "progress"
    assert body["event"] == "progress"
    assert body.get("messageId")
    assert body.get("runId") == "7"
    assert json.loads(captured["stream"])["action"] == "progress"


if __name__ == "__main__":
    test_publish_algorithm_event_body_has_action_and_message_id()
    test_handle_start_requires_image_path_emits_failed()
    print("run with mock for start path in pytest")
