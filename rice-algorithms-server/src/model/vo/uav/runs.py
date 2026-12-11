"""Pydantic schemas and enums for /uav/api/runs (snowflake IDs as string in JSON)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer

_RUN_ID_PATTERN = re.compile(r'^\d+$')

UavRunStatus = Literal['created', 'running', 'succeeded', 'failed', 'cancelled']
UavRunType = Literal['uav_async_upload', 'uav_multifile', 'uav_path']

ALLOWED_RUN_STATUSES = frozenset({'created', 'running', 'succeeded', 'failed', 'cancelled'})
ALLOWED_RUN_TYPES = frozenset({'uav_async_upload', 'uav_multifile', 'uav_path'})
ALLOWED_STORAGE_ROLES = frozenset({
    'prescription_map', 'prescription_level', 'nitrogen_requirement',
    'thematic_agb', 'thematic_pnc', 'thematic_nni', 'thematic_cluster',
    'prescription_preview', 'thematic_figure', 'report_pdf',
    'zip_bundle', 'metadata_json', 'other',
})
ALLOWED_LAYER_KINDS = frozenset({
    'prescription_map', 'prescription_level', 'nitrogen_requirement',
    'thematic_agb', 'thematic_pnc', 'thematic_nni', 'thematic_cluster',
})


def parse_run_id(value: str) -> int:
    text = str(value or '').strip()
    if not text or not _RUN_ID_PATTERN.match(text):
        raise ValueError('run_id must be a decimal numeric string')
    parsed = int(text)
    if parsed <= 0:
        raise ValueError('run_id must be positive')
    return parsed


def parse_output_id(value: str) -> int:
    return parse_run_id(value)


def assert_run_status(status: str) -> None:
    if status not in ALLOWED_RUN_STATUSES:
        raise ValueError(f'invalid run status: {status}')


def assert_run_type(run_type: str) -> None:
    if run_type not in ALLOWED_RUN_TYPES:
        raise ValueError(f'invalid run_type: {run_type}')


def assert_storage_role(role: str) -> None:
    if role not in ALLOWED_STORAGE_ROLES:
        raise ValueError(f'invalid storage_role: {role}')


def assert_layer_kind(layer_kind: str) -> None:
    if layer_kind not in ALLOWED_LAYER_KINDS:
        raise ValueError(f'invalid layer_kind: {layer_kind}')


_RUN_ID_OPENAPI = {
    'type': 'string',
    'pattern': r'^\d+$',
    'example': '18446744073709551617',
    'description': '雪花 ID（JSON 必须用 string，禁止 number）',
}


class UavAnalysisRunSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    run_id: str = Field(..., alias='runId', json_schema_extra=_RUN_ID_OPENAPI)
    run_type: str = Field(..., alias='runType')
    status: str
    task_dir: str | None = Field(None, alias='taskDir')
    session_id: str | None = Field(None, alias='sessionId')
    progress_external_task_id: str | None = Field(None, alias='progressExternalTaskId')
    caller_system: str = Field('uav_unified_server', alias='callerSystem')
    created_time: datetime | None = Field(None, alias='createdTime')
    updated_time: datetime | None = Field(None, alias='updatedTime')
    completed_time: datetime | None = Field(None, alias='completedTime')

    @field_serializer('run_id')
    @classmethod
    def serialize_run_id(cls, value: str) -> str:
        return str(value)


class UavRunOutputItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    output_id: str = Field(..., alias='outputId', json_schema_extra=_RUN_ID_OPENAPI)
    run_id: str = Field(..., alias='runId', json_schema_extra=_RUN_ID_OPENAPI)
    storage_role: str = Field(..., alias='storageRole')
    file_path_rel: str | None = Field(None, alias='filePathRel')
    mime_type: str | None = Field(None, alias='mimeType')
    size_bytes: str | None = Field(None, alias='sizeBytes')
    is_primary: bool = Field(False, alias='isPrimary')
    wms_eligible: bool = Field(False, alias='wmsEligible')
    georeference: dict[str, Any] = Field(default_factory=dict)
    file_meta: dict[str, Any] = Field(default_factory=dict, alias='fileMeta')
    created_time: datetime | None = Field(None, alias='createdTime')

    @field_serializer('output_id', 'run_id')
    @classmethod
    def serialize_ids(cls, value: str) -> str:
        return str(value)

    @field_serializer('size_bytes')
    @classmethod
    def serialize_size_bytes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return str(value)


class UavAnalysisRunDetail(UavAnalysisRunSummary):
    input_snapshot: dict[str, Any] = Field(default_factory=dict, alias='inputSnapshot')
    result_snapshot: dict[str, Any] = Field(default_factory=dict, alias='resultSnapshot')
    outputs_index: list[Any] = Field(default_factory=list, alias='outputsIndex')
    ui_hint: dict[str, Any] = Field(default_factory=dict, alias='uiHint')
    error_summary: dict[str, Any] = Field(default_factory=dict, alias='errorSummary')
    outputs: list[UavRunOutputItem] = Field(default_factory=list)
    map_service: dict[str, Any] | None = Field(None, alias='mapService')


class UavRunPageResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[UavAnalysisRunSummary]
    page: int
    page_size: int = Field(..., alias='pageSize')
    total: int


def row_to_uav_run_summary(row: dict[str, Any]) -> UavAnalysisRunSummary:
    return UavAnalysisRunSummary(
        runId=str(row['run_id']),
        runType=str(row['run_type']),
        status=str(row['status']),
        taskDir=row.get('task_dir'),
        sessionId=row.get('session_id'),
        progressExternalTaskId=row.get('progress_external_task_id'),
        callerSystem=str(row.get('caller_system') or 'uav_unified_server'),
        createdTime=row.get('created_time'),
        updatedTime=row.get('updated_time'),
        completedTime=row.get('completed_time'),
    )


def row_to_uav_run_output(row: dict[str, Any]) -> UavRunOutputItem:
    size = row.get('size_bytes')
    return UavRunOutputItem(
        outputId=str(row['output_id']),
        runId=str(row['run_id']),
        storageRole=str(row['storage_role']),
        filePathRel=row.get('file_path_rel'),
        mimeType=row.get('mime_type'),
        sizeBytes=str(size) if size is not None else None,
        isPrimary=bool(row.get('is_primary')),
        wmsEligible=bool(row.get('wms_eligible')),
        georeference=row.get('georeference') or {},
        fileMeta=row.get('file_meta') or {},
        createdTime=row.get('created_time'),
    )


def row_to_uav_run_detail(
    row: dict[str, Any],
    *,
    outputs: list[dict[str, Any]] | None = None,
    map_publish: dict[str, Any] | None = None,
) -> UavAnalysisRunDetail:
    from model.vo.uav.map import row_to_uav_map_service

    summary = row_to_uav_run_summary(row)
    map_service_payload: dict[str, Any] | None = None
    if map_publish:
        map_service_payload = row_to_uav_map_service(map_publish).model_dump(by_alias=True, mode='json')
    return UavAnalysisRunDetail(
        **summary.model_dump(by_alias=False),
        inputSnapshot=row.get('input_snapshot') or {},
        resultSnapshot=row.get('result_snapshot') or {},
        outputsIndex=row.get('outputs_index') or [],
        uiHint=row.get('ui_hint') or {},
        errorSummary=row.get('error_summary') or {},
        outputs=[row_to_uav_run_output(item) for item in (outputs or [])],
        mapService=map_service_payload,
    )
