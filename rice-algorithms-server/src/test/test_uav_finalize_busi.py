"""UAV finalize：succeeded 事件 + ZIP 入队。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_finalize_busi_uav_success_publishes_succeeded_and_enqueues_zip(tmp_path):
    from service import uav_busi_finalize as fin

    out_dir = str(tmp_path / "output")
    Path(out_dir).mkdir(parents=True)

    with patch("common.algorithm_progress_bus.publish_algorithm_event") as mock_pub, patch(
        "service.rgb_zip_package_service.enqueue_zip_package"
    ) as mock_zip, patch(
        "service.uav_busi_message_service._persist_busi_finish"
    ) as mock_finish:
        fin.finalize_busi_uav_success(
            platform_task_id="501",
            algorithm_task_id="alg-501",
            run_id=9001,
            response_data={"message": "ok", "prescription_file": "fertilizer_rgb.tif"},
            output_dir=out_dir,
            busi_task_dir="501",
        )

    mock_finish.assert_called_once()
    mock_pub.assert_called_once()
    pub_kwargs = mock_pub.call_args.kwargs
    assert pub_kwargs["type"] == "uav_prescription"
    assert pub_kwargs["event"] == "succeeded"
    assert pub_kwargs["platform_task_id"] == "501"
    assert pub_kwargs["payload"]["result"]["message"] == "ok"

    mock_zip.assert_called_once()
    zip_kwargs = mock_zip.call_args.kwargs
    assert zip_kwargs["prescription_task_id"] == "501"
    assert zip_kwargs["output_dir"] == out_dir


def test_uav_wms_publish_id_contract():
    src = (ROOT / "service" / "uav_busi_wms_service.py").read_text(encoding="utf-8")
    assert 'gs_publish_id = f"uav_{platform_task_id}"' in src
