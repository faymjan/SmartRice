"""UAV 分析运行实体 — 对应 public.alg_uav_analysis_run。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Optional

from model.enums.uav import UavCallerSystem, UavRunStatus, UavRunType


def _as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8", errors="ignore")
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8", errors="ignore")
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


@dataclass
class UavAnalysisRun:
    run_id: Optional[int] = None
    run_type: str = UavRunType.ASYNC_UPLOAD.code
    status: str = UavRunStatus.RUNNING.code
    progress_external_task_id: Optional[str] = None
    task_dir: Optional[str] = None
    input_snapshot: dict[str, Any] = field(default_factory=dict)
    result_snapshot: dict[str, Any] = field(default_factory=dict)
    outputs_index: list[Any] = field(default_factory=list)
    session_id: Optional[str] = None
    ui_hint: dict[str, Any] = field(default_factory=dict)
    error_summary: dict[str, Any] = field(default_factory=dict)
    alg_job_id: Optional[str] = None
    caller_system: str = UavCallerSystem.UNIFIED.code
    created_time: Optional[str] = None
    updated_time: Optional[str] = None
    completed_time: Optional[str] = None

    @classmethod
    def from_db_row(cls, row) -> "UavAnalysisRun":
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

    @classmethod
    def from_mapping(cls, row: Any) -> "UavAnalysisRun":
        if row is None:
            return cls()
        m = dict(row)
        return cls(
            run_id=int(m["run_id"]) if m.get("run_id") is not None else None,
            run_type=str(m.get("run_type") or UavRunType.ASYNC_UPLOAD.code),
            status=str(m.get("status") or UavRunStatus.RUNNING.code),
            progress_external_task_id=(
                str(m["progress_external_task_id"]) if m.get("progress_external_task_id") is not None else None
            ),
            task_dir=str(m["task_dir"]) if m.get("task_dir") is not None else None,
            input_snapshot=_as_dict(m.get("input_snapshot")),
            result_snapshot=_as_dict(m.get("result_snapshot")),
            outputs_index=_as_list(m.get("outputs_index")),
            session_id=str(m["session_id"]) if m.get("session_id") is not None else None,
            ui_hint=_as_dict(m.get("ui_hint")),
            error_summary=_as_dict(m.get("error_summary")),
            alg_job_id=str(m["alg_job_id"]) if m.get("alg_job_id") is not None else None,
            caller_system=str(m.get("caller_system") or UavCallerSystem.UNIFIED.code),
            created_time=str(m["created_time"]) if m.get("created_time") is not None else None,
            updated_time=str(m["updated_time"]) if m.get("updated_time") is not None else None,
            completed_time=str(m["completed_time"]) if m.get("completed_time") is not None else None,
        )

    def to_row_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "run_type": self.run_type,
            "status": self.status,
            "progress_external_task_id": self.progress_external_task_id,
            "task_dir": self.task_dir,
            "input_snapshot": self.input_snapshot,
            "result_snapshot": self.result_snapshot,
            "outputs_index": self.outputs_index,
            "session_id": self.session_id,
            "ui_hint": self.ui_hint,
            "error_summary": self.error_summary,
            "alg_job_id": self.alg_job_id,
            "caller_system": self.caller_system,
            "created_time": self.created_time,
            "updated_time": self.updated_time,
            "completed_time": self.completed_time,
        }


@dataclass
class UavAnalysisRunVO:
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
    def from_entity(cls, entity: UavAnalysisRun | None) -> Optional["UavAnalysisRunVO"]:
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
