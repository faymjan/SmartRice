"""卫星命令 Handler（TDD）：须调用真算入口（非 stub）。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_handle_start_calls_start_satellite_from_busi():
    from common.handlers import satellite_command_handler as h

    envelope = {
        "messageId": "m1",
        "type": "satellite_prescription",
        "action": "start",
        "platformTaskId": "2090400000000000001",
        "ts": 1,
        "payload": {
            "aoiGeojson": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]},
            "outputDir": r"F:\data\prescription-upload\2090400000000000001\output",
            "inputParams": {
                "dateStart": "2024-06-01",
                "dateEnd": "2024-06-30",
                "maxCloudCover": 15,
                "Ns": 100,
                "DAT": 30,
            },
        },
    }
    with patch.object(
        h, "start_satellite_from_busi", return_value={"task_id": "uuid-sat-1", "run_id": "88"}
    ) as mock_start:
        h.handle_satellite_command(envelope)
        mock_start.assert_called_once()
        kwargs = mock_start.call_args.kwargs
        assert kwargs["prescription_task_id"] == "2090400000000000001"
        assert kwargs["aoi_geojson"]["type"] == "Polygon"
        assert kwargs["output_dir"] == r"F:\data\prescription-upload\2090400000000000001\output"
        assert kwargs["input_params"]["dateStart"] == "2024-06-01"


def test_handle_start_requires_aoi_emits_failed():
    from common.handlers import satellite_command_handler as h

    envelope = {
        "messageId": "m2",
        "type": "satellite_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {"inputParams": {"dateStart": "2024-06-01", "dateEnd": "2024-06-30"}},
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_satellite_command(envelope)
        mock_emit.assert_called()
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"
        assert "aoi" in str(env.get("message", "")).lower()


def test_handle_start_requires_dates_emits_failed():
    from common.handlers import satellite_command_handler as h

    envelope = {
        "messageId": "m3",
        "type": "satellite_prescription",
        "action": "start",
        "platformTaskId": "1",
        "ts": 1,
        "payload": {
            "aoiGeojson": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
            "inputParams": {},
        },
    }
    with patch.object(h, "emit_event") as mock_emit:
        h.handle_satellite_command(envelope)
        mock_emit.assert_called()
        env = mock_emit.call_args[0][0]
        assert env["action"] == "failed"


def test_build_gen_rx_payload_maps_camel_case_input_params():
    from common.handlers.satellite_command_handler import build_gen_rx_kwargs

    aoi = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}
    kwargs = build_gen_rx_kwargs(
        aoi_geojson=aoi,
        prescription_task_id="42",
        input_params={
            "dateStart": "2024-07-01",
            "dateEnd": "2024-07-15",
            "maxCloudCover": 20,
            "preferredSceneId": "S2A_x",
            "ns": 90.0,
            "dat": 28,
        },
    )
    assert kwargs["aoi_geojson"] == aoi
    assert kwargs["date_start"] == "2024-07-01"
    assert kwargs["date_end"] == "2024-07-15"
    assert kwargs["max_cloud_cover"] == 20
    assert kwargs["preferred_scene_id"] == "S2A_x"
    assert kwargs["Ns"] == 90.0
    assert kwargs["DAT"] == 28
    assert kwargs["prescription_task_id"] == "42"


def test_worker_imports_satellite_handler():
    import common.algorithm_commands_worker as worker

    src = Path(worker.__file__).read_text(encoding="utf-8")
    assert "satellite_command_handler" in src


if __name__ == "__main__":
    test_build_gen_rx_payload_maps_camel_case_input_params()
    print("partial ok; run full suite after handler exists")
