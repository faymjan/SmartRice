"""
RGB 分析运行 DAO — 主写 public.busi_analysis_run（algorithm_type=rgb）。

旧表 alg_rgb_analysis_run 过渡期保留只读/手工迁数；新写入走 busi_*。
调用方须保证 PostgreSQL 可用；写入/更新失败应向上抛出。
"""
from __future__ import annotations

import json
from typing import Any, Optional

from config.deps import PgDBConfig
from model.enums.rgb import RgbRunStatus
from model.rgb_analysis_run import RgbAnalysisRun

_TERMINAL_STATUS_SQL = ", ".join(
    f"'{c}'" for c in sorted(RgbRunStatus.terminal_codes())
)

ALGORITHM_TYPE_RGB = "rgb"

INSERT_ONE_SQL = """
    INSERT INTO public.busi_analysis_run (
        run_id, algorithm_type, run_type, status, platform_task_id,
        progress_external_task_id, task_dir,
        input_snapshot, result_snapshot, candidates, outputs_index,
        error_summary, extras, caller_system
    ) VALUES (
        %s, %s, %s, %s, %s,
        %s, %s,
        %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb,
        %s::jsonb, %s::jsonb, %s
    )
"""

UPDATE_STATUS_SQL = f"""
    UPDATE public.busi_analysis_run
    SET status = %s,
        task_dir = COALESCE(%s, task_dir),
        result_snapshot = COALESCE(%s::jsonb, result_snapshot),
        outputs_index = COALESCE(%s::jsonb, outputs_index),
        error_summary = COALESCE(%s::jsonb, error_summary),
        updated_time = NOW(),
        completed_time = CASE
            WHEN %s IN ({_TERMINAL_STATUS_SQL}) THEN NOW()
            ELSE completed_time
        END
    WHERE run_id = %s AND algorithm_type = '{ALGORITHM_TYPE_RGB}'
"""

SELECT_BY_TASK_ID_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index,
           extras, error_summary, caller_system,
           created_time, updated_time, completed_time, platform_task_id
    FROM public.busi_analysis_run
    WHERE algorithm_type = %s
      AND (
            progress_external_task_id = %s
         OR task_dir = %s
         OR CAST(platform_task_id AS text) = %s
      )
    ORDER BY created_time DESC
    LIMIT 1
"""

SELECT_BY_ID_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index,
           extras, error_summary, caller_system,
           created_time, updated_time, completed_time, platform_task_id
    FROM public.busi_analysis_run
    WHERE run_id = %s AND algorithm_type = %s
"""

DELETE_BY_ID_SQL = """
    DELETE FROM public.busi_analysis_run
    WHERE run_id = %s AND algorithm_type = %s
"""


def _json_param(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


def _platform_task_id(entity: RgbAnalysisRun) -> int | None:
    raw = entity.task_dir or entity.progress_external_task_id
    if raw is None:
        return None
    text = str(raw).strip()
    if text.isdigit():
        return int(text)
    return None


def _extras(entity: RgbAnalysisRun) -> dict[str, Any]:
    return {
        "session_id": entity.session_id,
        "ui_hint": entity.ui_hint or {},
        "alg_job_id": entity.alg_job_id,
    }


def get_insert_one_params(entity: RgbAnalysisRun) -> tuple:
    return (
        entity.run_id,
        ALGORITHM_TYPE_RGB,
        entity.run_type,
        entity.status,
        _platform_task_id(entity),
        entity.progress_external_task_id,
        entity.task_dir,
        _json_param(entity.input_snapshot),
        _json_param(entity.result_snapshot),
        _json_param([]),
        _json_param(entity.outputs_index if isinstance(entity.outputs_index, list) else []),
        _json_param(entity.error_summary),
        _json_param(_extras(entity)),
        entity.caller_system,
    )


def insert_one(pg: PgDBConfig, entity: RgbAnalysisRun) -> int:
    return pg.execute(INSERT_ONE_SQL, get_insert_one_params(entity))


def update_status(
    pg: PgDBConfig,
    *,
    run_id: int,
    status: str,
    task_dir: str | None = None,
    result_snapshot: dict | None = None,
    outputs_index: list | None = None,
    error_summary: dict | None = None,
) -> int:
    return pg.execute(
        UPDATE_STATUS_SQL,
        (
            status,
            task_dir,
            _json_param(result_snapshot) if result_snapshot is not None else None,
            _json_param(outputs_index) if outputs_index is not None else None,
            _json_param(error_summary) if error_summary is not None else None,
            status,
            run_id,
        ),
    )


def _row_to_entity(row) -> RgbAnalysisRun:
    extras = row[8] if not isinstance(row[8], dict) else row[8]
    if isinstance(extras, (bytes, str)):
        try:
            extras = json.loads(extras)
        except Exception:
            extras = {}
    if not isinstance(extras, dict):
        extras = {}
    return RgbAnalysisRun(
        run_id=row[0],
        run_type=row[1],
        status=row[2],
        progress_external_task_id=row[3],
        task_dir=row[4],
        input_snapshot=row[5] if isinstance(row[5], dict) else {},
        result_snapshot=row[6] if isinstance(row[6], dict) else {},
        outputs_index=row[7] if isinstance(row[7], list) else [],
        session_id=extras.get("session_id"),
        ui_hint=extras.get("ui_hint") if isinstance(extras.get("ui_hint"), dict) else {},
        error_summary=row[9] if isinstance(row[9], dict) else {},
        alg_job_id=str(extras["alg_job_id"]) if extras.get("alg_job_id") is not None else None,
        caller_system=row[10] or "smart-rice",
        created_time=str(row[11]) if row[11] is not None else None,
        updated_time=str(row[12]) if row[12] is not None else None,
        completed_time=str(row[13]) if row[13] is not None else None,
    )


def query_by_task_id(pg: PgDBConfig, task_id: str) -> Optional[RgbAnalysisRun]:
    tid = str(task_id)
    row = pg.query_one(SELECT_BY_TASK_ID_SQL, (ALGORITHM_TYPE_RGB, tid, tid, tid))
    if row is None:
        return None
    return _row_to_entity(row)


def query_by_id(pg: PgDBConfig, run_id: int) -> Optional[RgbAnalysisRun]:
    row = pg.query_one(SELECT_BY_ID_SQL, (run_id, ALGORITHM_TYPE_RGB))
    if row is None:
        return None
    return _row_to_entity(row)


def delete_by_id(pg: PgDBConfig, run_id: int) -> int:
    return pg.execute(DELETE_BY_ID_SQL, (run_id, ALGORITHM_TYPE_RGB))
