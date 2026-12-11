from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
SERVICE = PROJECT_ROOT / "rice-algorithms-server" / "src" / "service" / "rgb_cog_service.py"


def test_cog_uses_process_isolation_instead_of_only_a_background_thread():
    source = SERVICE.read_text(encoding="utf-8")
    assert 'EXECUTION_MODEL = "PROCESS"' in source
    assert 'multiprocessing.get_context("spawn")' in source
    assert "context.Process(" in source
    assert "threading.Thread(target=_run" in source
    assert "target=_convert_in_subprocess" in source


def test_process_worker_preserves_progress_result_and_failure_contracts():
    source = SERVICE.read_text(encoding="utf-8")
    for event_type in ('"metadata"', '"progress"', '"success"', '"failure"'):
        assert event_type in source
    assert 'status="success", progress=100' in source
    assert 'status="failed"' in source
    assert 'error_class=_classify_exception(exc)' in source
    assert 'result["reused"] = False' in source
    assert 'result["skipped_convert"] = False' in source
