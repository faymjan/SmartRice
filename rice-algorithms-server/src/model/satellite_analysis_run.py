"""卫星分析运行实体 — 对应 public.alg_analysis_run。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from model.enums.satellite import SatelliteCallerSystem, SatelliteRunStatus, SatelliteRunType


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
class SatelliteAnalysisRun:
    """alg_analysis_run 行实体（DAO / 编排层使用）。"""

    run_id: Optional[int] = None
    run_type: str = SatelliteRunType.ASYNC_UPLOAD.code
    status: str = SatelliteRunStatus.RUNNING.code
    progress_external_task_id: Optional[str] = None
    session_id: Optional[str] = None
    caller_system: str = SatelliteCallerSystem.UNIFIED.code
    input_snapshot: dict[str, Any] = field(default_factory=dict)
    result_snapshot: dict[str, Any] = field(default_factory=dict)
    candidates: list[Any] = field(default_factory=list)
    outputs_index: list[Any] = field(default_factory=list)
    ui_hint: dict[str, Any] = field(default_factory=dict)
    error_summary: dict[str, Any] = field(default_factory=dict)
    created_time: Optional[Any] = None
    updated_time: Optional[Any] = None
    completed_time: Optional[Any] = None

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any] | None) -> "SatelliteAnalysisRun":
        if row is None:
            return cls()
        return cls(
            run_id=int(row["run_id"]) if row.get("run_id") is not None else None,
            run_type=str(row.get("run_type") or SatelliteRunType.ASYNC_UPLOAD.code),
            status=str(row.get("status") or SatelliteRunStatus.RUNNING.code),
            progress_external_task_id=(
                str(row["progress_external_task_id"])
                if row.get("progress_external_task_id") is not None
                else None
            ),
            session_id=str(row["session_id"]) if row.get("session_id") is not None else None,
            caller_system=str(row.get("caller_system") or SatelliteCallerSystem.UNIFIED.code),
            input_snapshot=_as_dict(row.get("input_snapshot")),
            result_snapshot=_as_dict(row.get("result_snapshot")),
            candidates=_as_list(row.get("candidates")),
            outputs_index=_as_list(row.get("outputs_index")),
            ui_hint=_as_dict(row.get("ui_hint")),
            error_summary=_as_dict(row.get("error_summary")),
            created_time=row.get("created_time"),
            updated_time=row.get("updated_time"),
            completed_time=row.get("completed_time"),
        )

    def to_row_dict(self) -> dict[str, Any]:
        """转为下游仍消费 dict 行的兼容形态。"""
        return {
            "run_id": self.run_id,
            "run_type": self.run_type,
            "status": self.status,
            "progress_external_task_id": self.progress_external_task_id,
            "session_id": self.session_id,
            "caller_system": self.caller_system,
            "input_snapshot": self.input_snapshot,
            "result_snapshot": self.result_snapshot,
            "candidates": self.candidates,
            "outputs_index": self.outputs_index,
            "ui_hint": self.ui_hint,
            "error_summary": self.error_summary,
            "created_time": self.created_time,
            "updated_time": self.updated_time,
            "completed_time": self.completed_time,
        }


@dataclass
class SatelliteAnalysisRunVO:
    """对外 VO：雪花 run_id 序列化为 str。"""

    run_id: Optional[str] = None
    run_type: Optional[str] = None
    status: Optional[str] = None
    progress_external_task_id: Optional[str] = None
    session_id: Optional[str] = None
    caller_system: Optional[str] = None
    input_snapshot: Optional[dict[str, Any]] = None
    result_snapshot: Optional[dict[str, Any]] = None
    candidates: Optional[list[Any]] = None
    outputs_index: Optional[list[Any]] = None
    ui_hint: Optional[dict[str, Any]] = None
    error_summary: Optional[dict[str, Any]] = None
    created_time: Optional[str] = None
    updated_time: Optional[str] = None
    completed_time: Optional[str] = None

    @classmethod
    def from_entity(cls, entity: SatelliteAnalysisRun | None) -> Optional["SatelliteAnalysisRunVO"]:
        if entity is None:
            return None
        return cls(
            run_id=str(entity.run_id) if entity.run_id is not None else None,
            run_type=entity.run_type,
            status=entity.status,
            progress_external_task_id=entity.progress_external_task_id,
            session_id=entity.session_id,
            caller_system=entity.caller_system,
            input_snapshot=entity.input_snapshot,
            result_snapshot=entity.result_snapshot,
            candidates=entity.candidates,
            outputs_index=entity.outputs_index,
            ui_hint=entity.ui_hint,
            error_summary=entity.error_summary,
            created_time=str(entity.created_time) if entity.created_time is not None else None,
            updated_time=str(entity.updated_time) if entity.updated_time is not None else None,
            completed_time=str(entity.completed_time) if entity.completed_time is not None else None,
        )
