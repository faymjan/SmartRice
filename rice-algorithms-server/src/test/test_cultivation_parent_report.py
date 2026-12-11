from __future__ import annotations

from service.cultivation_parent_report import PARENT_REPORT_SCHEMA, render_parent_report


def field(index: int) -> dict:
    return {
        "fieldId": str(index),
        "fieldName": f"长江农场-{index:03d}",
        "status": "SUCCESS",
        "taskId": f"task-{index}",
        "reportId": f"result-{index}",
        "completedAt": "2026-09-13T12:00:00Z",
        "canonicalExecution": {
            "source_commit": "f68bd7f0f2d8f33e28183f57e52d3063badfad2d",
            "contract_fingerprint": "de29f52fce5a66016d254dfbc31e6b8ccb7b1d052e543dd71ae55b4443213a61",
        },
        "soilEligibility": {
            "status": "READY_PRIMARY_SAMPLE",
            "variables": {
                "organic_matter_g_per_kg": {
                    "value": 31.2,
                    "unit": "g/kg",
                    "sourceTestId": 1000 + index,
                    "status": "IN_FIELD_MEASURED",
                }
            },
        },
        "resultSummary": {"plantingVariety": "南粳46", "targetYield": 600},
    }


def payload(count: int) -> dict:
    return {
        "schema": PARENT_REPORT_SCHEMA,
        "parent": {
            "id": "77",
            "planName": "父级汇总处方",
            "farmId": "1",
            "season": "2026",
            "generatedAt": "2026-09-13T12:00:00Z",
        },
        "fields": [field(i) for i in range(1, count + 1)],
    }


def test_mocked_115_fields_render_one_parent_pdf():
    content = render_parent_report(payload(115))
    assert content.startswith(b"%PDF")
    assert len(content) > 10_000


def test_duplicate_field_identity_is_rejected():
    body = payload(2)
    body["fields"][1]["fieldId"] = "1"
    try:
        render_parent_report(body)
    except ValueError as exc:
        assert "duplicated" in str(exc)
    else:
        raise AssertionError("duplicate field identity must fail closed")


def test_failed_child_cannot_generate_parent_report():
    body = payload(2)
    body["fields"][1]["status"] = "FAILED"
    try:
        render_parent_report(body)
    except ValueError as exc:
        assert "successful" in str(exc)
    else:
        raise AssertionError("failed child must prevent parent report")
