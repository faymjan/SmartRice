"""Smart Rice compatibility facade for canonical cultivation execution.

Only protocol/error/artifact translation belongs here. The retired local
cultivation implementation is intentionally not imported by this runtime.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from common.logging_utils import get_logger
from config.cultivation_algorithm_config import ensure_resource_dirs, get_output_dir
from service.cultivation_errors import CultivationServiceError

logger = get_logger(__name__)

ALGO_VERSION_INFO = {
    "id": "smart-rice-cultivation-adapter",
    "version": "1.0.0",
    "runtime": "canonical-required",
}
ALGO_MANIFEST = {
    "id": "smart-rice-cultivation-adapter",
    "service_type": "compatibility_adapter",
    "mount_prefix": "/cultivation",
    "canonical_algorithm_key": "cultivation",
    "start_endpoint": "POST /analyze",
    "progress_endpoint": "GET /progress/{task_id}",
    "download_endpoints": [
        "GET /download/pdf/{report_id}",
        "GET /download/json/{report_id}",
        "GET /download/summary/{report_id}",
    ],
    "legacy_scientific_fallback": False,
}

__all__ = (
    "CultivationServiceError",
    "ALGO_VERSION_INFO",
    "ALGO_MANIFEST",
    "probe_health",
    "ensure_resource_dirs",
    "start_pdf_save_task",
    "get_progress",
    "resolve_download_pdf",
    "resolve_download_json",
    "load_download_summary",
    "render_parent_report",
)


def probe_health() -> dict[str, Any]:
    """Probe the required canonical cultivation service; never fall back."""
    from service.canonical_algorithm_client import cultivation_health

    try:
        data = cultivation_health()
    except Exception as exc:
        logger.warning("canonical cultivation health failed: %s", exc)
        return {
            "ok": False,
            "module": "cultivation",
            "mount": "/cultivation",
            "runtime": "canonical",
            "error": type(exc).__name__,
        }
    return {
        **data,
        "ok": bool(data.get("ok")),
        "module": "cultivation",
        "mount": "/cultivation",
        "runtime": "canonical",
    }


def start_pdf_save_task(payload: dict) -> dict[str, str]:
    from service.canonical_algorithm_client import cultivation_submit

    try:
        result = cultivation_submit(payload if isinstance(payload, dict) else {})
    except Exception as exc:
        raise CultivationServiceError(
            503,
            "CANONICAL_ALGORITHM_UNAVAILABLE",
            "Canonical cultivation service is unavailable.",
            detail=[{"error": type(exc).__name__}],
        ) from exc
    task_id = str(result.get("task_id") or "").strip()
    if not task_id:
        raise CultivationServiceError(
            502,
            "CANONICAL_CONTRACT_INVALID",
            "Canonical cultivation service did not return task_id.",
        )
    return {"task_id": task_id, "canonical_execution": result.get("canonical_execution")}


def get_progress(task_id: str) -> dict[str, Any]:
    if not task_id or not isinstance(task_id, str):
        raise CultivationServiceError(400, "PARAM_INVALID", "task_id is required", detail=[])
    from service.canonical_algorithm_client import cultivation_progress

    try:
        return cultivation_progress(task_id)
    except Exception as exc:
        raise CultivationServiceError(
            503,
            "CANONICAL_ALGORITHM_UNAVAILABLE",
            "Canonical cultivation progress is unavailable.",
            detail=[{"task_id": task_id, "error": type(exc).__name__}],
        ) from exc


def resolve_download_pdf(report_id: str) -> Path:
    return _materialize_canonical_artifact(report_id, "pdf")


def resolve_download_json(report_id: str) -> Path:
    return _materialize_canonical_artifact(report_id, "json")


def load_download_summary(report_id: str) -> dict[str, Any]:
    path = _materialize_canonical_artifact(report_id, "json")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CultivationServiceError(
            502, "CANONICAL_CONTRACT_INVALID", "Canonical cultivation JSON is invalid."
        ) from exc
    plan = document.get("plan") if isinstance(document, dict) else None
    from service.cultivation_plan_summary import build_plan_result_summary

    return {
        **build_plan_result_summary(plan if isinstance(plan, dict) else document, report_id=report_id),
        "report_id": report_id,
        "plan": plan if isinstance(plan, dict) else document,
        "source": "canonical",
    }


def render_parent_report(payload: dict[str, Any]) -> bytes:
    """Render one aggregate parent report without invoking Canonical formulas."""
    from service.cultivation_parent_report import render_parent_report as render

    try:
        return render(payload if isinstance(payload, dict) else {})
    except ValueError as exc:
        raise CultivationServiceError(
            422, "PARENT_REPORT_INVALID", str(exc), detail=[]
        ) from exc
    except Exception as exc:
        logger.exception("parent cultivation report rendering failed")
        raise CultivationServiceError(
            500, "PARENT_REPORT_FAILED", "Parent cultivation report rendering failed.",
            detail=[{"error": type(exc).__name__}],
        ) from exc


def _materialize_canonical_artifact(report_id: str, kind: str) -> Path:
    from service.canonical_algorithm_client import cultivation_download

    safe_id = str(report_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", safe_id):
        raise CultivationServiceError(400, "PARAM_INVALID", "Invalid report_id.")
    filename = "result_plan.pdf" if kind == "pdf" else "result.json"
    target = get_output_dir() / "canonical-cache" / safe_id / filename
    if target.is_file() and target.stat().st_size > 0:
        return target
    try:
        content = cultivation_download(kind, safe_id)
    except Exception as exc:
        raise CultivationServiceError(
            503,
            "CANONICAL_ALGORITHM_UNAVAILABLE",
            f"Canonical cultivation {kind} artifact is unavailable.",
            detail=[{"report_id": safe_id, "error": type(exc).__name__}],
        ) from exc
    if not content:
        raise CultivationServiceError(
            502, "CANONICAL_CONTRACT_INVALID", "Canonical cultivation artifact is empty."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return target
