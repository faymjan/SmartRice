import json


def test_submit_preserves_accepted_execution_identity(monkeypatch):
    from service import cultivation_algorithm_service as service
    from service import canonical_algorithm_client as client
    identity = {"source_commit": "accepted", "contract_fingerprint": "fingerprint"}
    monkeypatch.setattr(client, "cultivation_submit", lambda payload: {"task_id": "field-task", "canonical_execution": identity})
    result = service.start_pdf_save_task({"externalSoil": {"moisture_g_per_kg": None}})
    assert result == {"task_id": "field-task", "canonical_execution": identity}


def test_canonical_report_uses_existing_business_summary_mapping(tmp_path, monkeypatch):
    from service import cultivation_algorithm_service as service
    path = tmp_path / "result.json"
    original = {"plantingVariety": "南粳46", "targetYield": 600, "externalSoil": {"moisture_g_per_kg": None}}
    document = {"report_id": "field-report", "plan": {"original_input": original}}
    path.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setattr(service, "_materialize_canonical_artifact", lambda report, kind: path)
    summary = service.load_download_summary("field-report")
    assert summary["reportId"] == "field-report"
    assert summary["plantingVariety"] == "南粳46"
    assert summary["targetYield"] == 600
    assert summary["plan"]["original_input"]["externalSoil"]["moisture_g_per_kg"] is None
    assert json.loads(path.read_text(encoding="utf-8")) == document
