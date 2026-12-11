"""卫星 run_task_auto_rx 消息化事件 TDD（无真实 STAC/PG）。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _base_payload(**extra):
    body = {
        "aoi_geojson": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
        },
        "date_start": "2024-06-01",
        "date_end": "2024-06-30",
        "max_cloud_cover": 15,
        "DAT": 30,
        "crop_type": "rice",
        "prescription_task_id": "2090400000000000001",
    }
    body.update(extra)
    return body


def test_run_task_auto_rx_publishes_progress_then_failed_on_stac_error(tmp_path):
    from service import satellite_rx_service as rx

    events: list[dict] = []

    def capture_event(**kwargs):
        events.append(kwargs)
        return True

    progress = MagicMock()

    with (
        patch.object(rx, "get_tmp_root", return_value=tmp_path / "tmp"),
        patch.object(rx, "get_output_base", return_value=tmp_path / "out"),
        patch.object(rx, "get_output_url_prefix", return_value="/out"),
        patch.object(rx, "release_auto_rx_slot"),
            patch.object(rx, "progress_manager", progress),
            patch(
                "service.canonical_algorithm_client.run_satellite_auto",
                side_effect=RuntimeError("stac boom"),
        ),
        patch(
            "common.algorithm_progress_bus.publish_algorithm_event",
            side_effect=capture_event,
        ),
        patch.object(rx, "_persist_busi_finish", create=True),
        patch(
            "service.satellite_busi_message_service._persist_busi_finish",
        ) as persist_finish,
    ):
        rx.run_task_auto_rx(
            "algo-task-1",
            _base_payload(output_dir=str((tmp_path / "task" / "output").resolve())),
            run_id=77001,
        )

    assert events, "须至少发布一条消息化事件"
    assert events[0]["event"] == "progress"
    assert events[0]["type"] == "satellite_prescription"
    assert events[0]["platform_task_id"] == "2090400000000000001"
    assert events[0]["algorithm_task_id"] == "algo-task-1"

    failed = [e for e in events if e.get("event") == "failed"]
    assert len(failed) == 1
    assert failed[0]["platform_task_id"] == "2090400000000000001"
    assert "stac boom" in str(failed[0].get("message") or "")
    persist_finish.assert_called()
    assert persist_finish.call_args.kwargs["status"] == "failed"
    assert persist_finish.call_args.kwargs["run_id"] == 77001
    progress.fail.assert_called()


def test_run_task_auto_rx_requires_platform_task_id(tmp_path):
    """源码契约：入口强制 prescription_task_id（避免 import 拉起 geopandas）。"""
    src = Path(__file__).resolve().parents[1] / "service" / "satellite_rx_service.py"
    text = src.read_text(encoding="utf-8")
    assert 'platform_task_id = str(payload.get("prescription_task_id")' in text
    assert "if not platform_task_id:" in text


if __name__ == "__main__":
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as d:
        p = Path(d)
        test_run_task_auto_rx_publishes_progress_then_failed_on_stac_error(p / "a")
        test_run_task_auto_rx_requires_platform_task_id(p / "b")
    print("ALL PASS")
