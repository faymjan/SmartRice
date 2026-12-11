"""Pydantic schemas for /api/runs (snowflake IDs as string in JSON)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer

_RUN_ID_PATTERN = re.compile(r"^\d+$")


def parse_run_id(value: str) -> int:
    text = str(value or "").strip()
    if not text or not _RUN_ID_PATTERN.match(text):
        raise ValueError("run_id must be a decimal numeric string")
    parsed = int(text)
    if parsed <= 0:
        raise ValueError("run_id must be positive")
    return parsed


def _id_to_str(value: int | str | None) -> str | None:
    if value is None:
        return None
    return str(value)


_RUN_ID_OPENAPI = {
    "type": "string",
    "pattern": r"^\d+$",
    "example": "18446744073709551617",
    "description": "Snowflake ID (JSON must use string, not number)",
}


class AnalysisRunSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    run_id: str = Field(..., alias="runId", json_schema_extra=_RUN_ID_OPENAPI)
    run_type: str = Field(..., alias="runType")
    status: str
    session_id: str | None = Field(None, alias="sessionId")
    progress_external_task_id: str | None = Field(None, alias="progressExternalTaskId")
    caller_system: str = Field("satellite_unified_server", alias="callerSystem")
    created_time: datetime | None = Field(None, alias="createdTime")
    updated_time: datetime | None = Field(None, alias="updatedTime")
    completed_time: datetime | None = Field(None, alias="completedTime")

    @field_serializer("run_id")
    @classmethod
    def serialize_run_id(cls, value: str) -> str:
        return str(value)


class RunOutputItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    output_id: str = Field(..., alias="outputId", json_schema_extra=_RUN_ID_OPENAPI)
    run_id: str = Field(..., alias="runId", json_schema_extra=_RUN_ID_OPENAPI)
    storage_role: str = Field(..., alias="storageRole")
    file_path_rel: str | None = Field(None, alias="filePathRel")
    mime_type: str | None = Field(None, alias="mimeType")
    size_bytes: str | None = Field(None, alias="sizeBytes")
    is_primary: bool = Field(False, alias="isPrimary")
    georeference: dict[str, Any] = Field(default_factory=dict)
    file_meta: dict[str, Any] = Field(default_factory=dict, alias="fileMeta")
    created_time: datetime | None = Field(None, alias="createdTime")

    @field_serializer("output_id", "run_id")
    @classmethod
    def serialize_ids(cls, value: str) -> str:
        return str(value)

    @field_serializer("size_bytes")
    @classmethod
    def serialize_size_bytes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return str(value)


class AnalysisRunDetail(AnalysisRunSummary):
    input_snapshot: dict[str, Any] = Field(default_factory=dict, alias="inputSnapshot")
    result_snapshot: dict[str, Any] = Field(default_factory=dict, alias="resultSnapshot")
    candidates: list[Any] = Field(default_factory=list)
    outputs_index: list[Any] = Field(default_factory=list, alias="outputsIndex")
    ui_hint: dict[str, Any] = Field(default_factory=dict, alias="uiHint")
    error_summary: dict[str, Any] = Field(default_factory=dict, alias="errorSummary")
    outputs: list[RunOutputItem] = Field(default_factory=list)
    map_service: dict[str, Any] | None = Field(None, alias="mapService")


class RunPageResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[AnalysisRunSummary]
    page: int
    page_size: int = Field(..., alias="pageSize")
    total: int


def row_to_run_summary(row: dict[str, Any]) -> AnalysisRunSummary:
    return AnalysisRunSummary(
        runId=str(row["run_id"]),
        runType=str(row["run_type"]),
        status=str(row["status"]),
        sessionId=row.get("session_id"),
        progressExternalTaskId=row.get("progress_external_task_id"),
        callerSystem=str(row.get("caller_system") or "satellite_unified_server"),
        createdTime=row.get("created_time"),
        updatedTime=row.get("updated_time"),
        completedTime=row.get("completed_time"),
    )


def row_to_run_output(row: dict[str, Any]) -> RunOutputItem:
    size = row.get("size_bytes")
    return RunOutputItem(
        outputId=str(row["output_id"]),
        runId=str(row["run_id"]),
        storageRole=str(row["storage_role"]),
        filePathRel=row.get("file_path_rel"),
        mimeType=row.get("mime_type"),
        sizeBytes=str(size) if size is not None else None,
        isPrimary=bool(row.get("is_primary")),
        georeference=row.get("georeference") or {},
        fileMeta=row.get("file_meta") or {},
        createdTime=row.get("created_time"),
    )


def row_to_run_detail(
    row: dict[str, Any],
    *,
    outputs: list[dict[str, Any]] | None = None,
    map_publish: dict[str, Any] | None = None,
) -> AnalysisRunDetail:
    from model.vo.satellite.map import row_to_map_service

    summary = row_to_run_summary(row)
    map_service_payload: dict[str, Any] | None = None
    if map_publish:
        map_service_payload = row_to_map_service(map_publish).model_dump(by_alias=True, mode="json")
    return AnalysisRunDetail(
        **summary.model_dump(by_alias=False),
        inputSnapshot=row.get("input_snapshot") or {},
        resultSnapshot=row.get("result_snapshot") or {},
        candidates=row.get("candidates") or [],
        outputsIndex=row.get("outputs_index") or [],
        uiHint=row.get("ui_hint") or {},
        errorSummary=row.get("error_summary") or {},
        outputs=[row_to_run_output(item) for item in (outputs or [])],
        mapService=map_service_payload,
    )
