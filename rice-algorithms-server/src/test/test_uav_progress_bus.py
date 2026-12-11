"""UAV 进度总线 type 契约。"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_publish_algorithm_event_uses_uav_type():
    from common import algorithm_progress_bus as bus

    captured: dict[str, str] = {}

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
            type=bus.TYPE_UAV_PRESCRIPTION,
            event="progress",
            platform_task_id="88",
            algorithm_task_id="alg-88",
            progress=40,
            message="processing",
        )
    assert ok is True
    body = json.loads(captured["pubsub"])
    assert body["type"] == "uav_prescription"
    assert body["action"] == "progress"
    assert body["platformTaskId"] == "88"
    assert body["progress"] == 40
