"""RGB 分析运行实体 — 对应 public.alg_rgb_analysis_run。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Optional

from model.enums.rgb import RgbCallerSystem, RgbRunStatus, RgbRunType


@dataclass
class RgbAnalysisRun:
    run_id: Optional[int] = None
    run_type: str = RgbRunType.ASYNC_UPLOAD.code
    status: str = RgbRunStatus.CREATED.code
    progress_external_task_id: Optional[str] = None
    task_dir: Optional[str] = None
    input_snapshot: dict[str, Any] = field(default_factory=dict)
    result_snapshot: dict[str, Any] = field(default_factory=dict)
    outputs_index: list[Any] = field(default_factory=list)
    session_id: Optional[str] = None
    ui_hint: dict[str, Any] = field(default_factory=dict)
    error_summary: dict[str, Any] = field(default_factory=dict)
    alg_job_id: Optional[str] = None
    caller_system: str = RgbCallerSystem.UNIFIED.code
    created_time: Optional[str] = None
    updated_time: Optional[str] = None
    completed_time: Optional[str] = None

    @classmethod
    def from_db_row(cls, row) -> "RgbAnalysisRun":
        if row is None:
            return cls()
        return cls(
            run_id=row[0],
            run_type=row[1],
            status=row[2],
            progress_external_task_id=row[3],
            task_dir=row[4],
            input_snapshot=_as_dict(row[5]),
            result_snapshot=_as_dict(row[6]),
            outputs_index=_as_list(row[7]),
            session_id=row[8],
            ui_hint=_as_dict(row[9]),
            error_summary=_as_dict(row[10]),
            alg_job_id=str(row[11]) if row[11] is not None else None,
            caller_system=row[12],
            created_time=str(row[13]) if row[13] is not None else None,
            updated_time=str(row[14]) if row[14] is not None else None,
            completed_time=str(row[15]) if row[15] is not None else None,
        )


@dataclass
class RgbAnalysisRunVO:
    """对外 VO：雪花 run_id 序列化为 str。"""

    run_id: Optional[str] = None
    run_type: Optional[str] = None
    status: Optional[str] = None
    progress_external_task_id: Optional[str] = None
    task_dir: Optional[str] = None
    input_snapshot: Optional[dict[str, Any]] = None
    result_snapshot: Optional[dict[str, Any]] = None
    outputs_index: Optional[list[Any]] = None
    session_id: Optional[str] = None
    error_summary: Optional[dict[str, Any]] = None
    created_time: Optional[str] = None
    updated_time: Optional[str] = None
    completed_time: Optional[str] = None

    @classmethod
    def from_entity(cls, entity: RgbAnalysisRun | None) -> Optional["RgbAnalysisRunVO"]:
        if entity is None:
            return None
        return cls(
            run_id=str(entity.run_id) if entity.run_id is not None else None,
            run_type=entity.run_type,
            status=entity.status,
            progress_external_task_id=entity.progress_external_task_id,
            task_dir=entity.task_dir,
            input_snapshot=entity.input_snapshot,
            result_snapshot=entity.result_snapshot,
            outputs_index=entity.outputs_index,
            session_id=entity.session_id,
            error_summary=entity.error_summary,
            created_time=entity.created_time,
            updated_time=entity.updated_time,
            completed_time=entity.completed_time,
        )


def _as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, (bytes, str)):
        try:
            obj = json.loads(value)
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}
    return {}


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, (bytes, str)):
        try:
            obj = json.loads(value)
            return obj if isinstance(obj, list) else []
        except Exception:
            return []
    return []
