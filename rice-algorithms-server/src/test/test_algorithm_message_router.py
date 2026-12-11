"""algorithm_message_router 契约测试（无 Redis）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import algorithm_message_router as router


def test_build_and_validate_envelope():
    env = router.build_envelope(
        type="rgb_prescription",
        action="start",
        platform_task_id="123",
        payload={"imagePath": "/tmp/a.tif"},
    )
    router.validate_envelope(env)
    assert env["type"] == "rgb_prescription"
    assert env["platformTaskId"] == "123"


def test_dispatch_routes_to_handler():
    seen = {}

    def h(e):
        seen["e"] = e

    router.register_handler("rgb_prescription", h)
    env = router.build_envelope(
        type="rgb_prescription",
        action="start",
        platform_task_id="1",
    )
    router.dispatch_command(env)
    assert seen["e"]["action"] == "start"


def test_constants_match_scheme_a():
    assert router.EVENTS_PUBSUB == "smart-rice:algorithm:events:pubsub"
    assert router.COMMANDS_STREAM == "smart-rice:algorithm:commands"
    assert router.EVENTS_STREAM == "smart-rice:algorithm:events"


if __name__ == "__main__":
    test_build_and_validate_envelope()
    test_dispatch_routes_to_handler()
    test_constants_match_scheme_a()
    print("ok")
