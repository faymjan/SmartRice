"""TDD：卫星消息化成功后 ZIP 入队；快照含 output_dir；ZIP job 可用绝对 output_dir。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_build_result_snapshot_includes_output_dir():
    from service.satellite_busi_finalize import build_result_snapshot

    snap = build_result_snapshot(
        {
            "mode": "quantitative",
            "message": "ok",
            "output_dir": r"F:\data\prescription-upload\1\output",
        }
    )
    assert snap.get("output_dir") == r"F:\data\prescription-upload\1\output"
    assert snap.get("mode") == "quantitative"


def test_enqueue_zip_package_accepts_output_dir(tmp_path):
    from service import rgb_zip_package_service as zip_svc

    out = tmp_path / "42" / "output"
    out.mkdir(parents=True)
    (out / "a.txt").write_text("x", encoding="utf-8")

    with (
        patch.object(zip_svc.zip_dao, "upsert_pending"),
        patch.object(zip_svc, "_dispatch_zip_job", return_value="inprocess") as dispatch,
        patch.object(zip_svc, "resolve_rust_fs_settings", return_value=MagicMock(bucket_name="b")),
        patch.object(zip_svc, "next_snowflake_id", return_value=1),
        patch.object(zip_svc.rgb_svc, "_require_pg", MagicMock()),
    ):
        ret = zip_svc.enqueue_zip_package(
            prescription_task_id="42",
            run_id="99",
            trigger="auto",
            output_dir=str(out),
        )
    assert ret["status"] == zip_svc.zip_dao.STATUS_PENDING
    assert dispatch.call_args.kwargs.get("output_dir") == str(out)


def test_run_zip_package_job_uses_explicit_output_dir(tmp_path):
    from service import rgb_zip_package_service as zip_svc

    out = tmp_path / "7" / "output"
    out.mkdir(parents=True)
    zip_file = out / "project_all_bundle.zip"
    zip_file.write_bytes(b"PK")

    pg = MagicMock()
    with (
        patch.object(zip_svc.rgb_svc, "_require_pg", return_value=pg),
        patch.object(zip_svc.zip_dao, "mark_running"),
        patch.object(zip_svc.zip_dao, "mark_ready", return_value={"status": "ready"}) as ready,
        patch.object(zip_svc.zip_dao, "mark_failed"),
        patch.object(
            zip_svc.rgb_svc,
            "resolve_download_zip_path",
            return_value=zip_file,
        ) as resolve,
        patch.object(
            zip_svc,
            "upload_file",
            return_value={"bucket": "b", "object_key": "k", "size_bytes": 1, "etag": "e"},
        ),
        patch.object(zip_svc.rgb_analysis_run_dao, "query_by_id") as q,
    ):
        zip_svc.run_zip_package_job(
            prescription_task_id="7",
            run_id="88",
            job_id="j1",
            trigger="auto",
            output_dir=str(out),
        )
    q.assert_not_called()
    resolve.assert_called_once_with(str(out))
    ready.assert_called_once()


def test_finalize_busi_auto_rx_success_enqueues_zip(tmp_path):
    from service import satellite_busi_finalize as fin

    out = str((tmp_path / "2090" / "output").resolve())
    with (
        patch("service.satellite_busi_message_service._persist_busi_finish") as persist,
        patch("common.algorithm_progress_bus.publish_algorithm_event"),
        patch("service.rgb_zip_package_service.enqueue_zip_package") as enqueue,
    ):
        fin.finalize_busi_auto_rx_success(
            platform_task_id="2090",
            algorithm_task_id="uuid-1",
            run_id=1001,
            response_data={"message": "ok", "mode": "quantitative"},
            output_dir=out,
            busi_task_dir=str(Path(out).parent),
        )
    enqueue.assert_called_once()
    kwargs = enqueue.call_args.kwargs
    assert kwargs["prescription_task_id"] == "2090"
    assert kwargs["run_id"] == 1001
    assert kwargs["output_dir"] == out
    assert kwargs["trigger"] == "auto"
    persist.assert_called_once()
