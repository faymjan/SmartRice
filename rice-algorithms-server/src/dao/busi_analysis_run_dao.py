"""统一算法运行账本 DAO — public.busi_analysis_run（合并表，新栈主写）。"""
from __future__ import annotations

import json
from typing import Any, Optional

from config.deps import PgDBConfig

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

UPDATE_STATUS_SQL = """
    UPDATE public.busi_analysis_run
    SET status = %s,
        task_dir = COALESCE(%s, task_dir),
        result_snapshot = COALESCE(%s::jsonb, result_snapshot),
        outputs_index = COALESCE(%s::jsonb, outputs_index),
        error_summary = COALESCE(%s::jsonb, error_summary),
        updated_time = NOW(),
        completed_time = CASE
            WHEN %s IN ('succeeded', 'failed', 'cancelled') THEN NOW()
            ELSE completed_time
        END
    WHERE run_id = %s
"""

QUERY_BY_ID_SQL = """
    SELECT run_id, algorithm_type, run_type, status, platform_task_id,
           progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, candidates, outputs_index,
           error_summary, extras, caller_system,
           created_time, updated_time, completed_time
    FROM public.busi_analysis_run
    WHERE run_id = %s
"""

LIST_BY_PLATFORM_TASK_ID_SQL = """
    SELECT run_id, algorithm_type, run_type, status, platform_task_id,
           progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, candidates, outputs_index,
           error_summary, extras, caller_system,
           created_time, updated_time, completed_time
    FROM public.busi_analysis_run
    WHERE platform_task_id = %s
    ORDER BY created_time ASC NULLS LAST, run_id ASC
"""

DELETE_BY_ID_SQL = """
    DELETE FROM public.busi_analysis_run
    WHERE run_id = %s
"""

_RUN_COLS = (
    "run_id",
    "algorithm_type",
    "run_type",
    "status",
    "platform_task_id",
    "progress_external_task_id",
    "task_dir",
    "input_snapshot",
    "result_snapshot",
    "candidates",
    "outputs_index",
    "error_summary",
    "extras",
    "caller_system",
    "created_time",
    "updated_time",
    "completed_time",
)


def _row_to_dict(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    if isinstance(row, dict):
        return dict(row)
    return {col: row[i] if i < len(row) else None for i, col in enumerate(_RUN_COLS)}


def _jsonb(value: Any) -> str:
    if value is None:
        return "{}"
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def insert_one(
    pg: PgDBConfig,
    *,
    run_id: int,
    algorithm_type: str,
    run_type: str,
    status: str = "created",
    platform_task_id: int | None = None,
    progress_external_task_id: str | None = None,
    task_dir: str | None = None,
    input_snapshot: Any = None,
    result_snapshot: Any = None,
    candidates: Any = None,
    outputs_index: Any = None,
    error_summary: Any = None,
    extras: Any = None,
    caller_system: str = "smart-rice",
) -> None:
    pg.execute(
        INSERT_ONE_SQL,
        (
            run_id,
            algorithm_type,
            run_type,
            status,
            platform_task_id,
            progress_external_task_id,
            task_dir,
            _jsonb(input_snapshot if input_snapshot is not None else {}),
            _jsonb(result_snapshot if result_snapshot is not None else {}),
            _jsonb(candidates if candidates is not None else []),
            _jsonb(outputs_index if outputs_index is not None else []),
            _jsonb(error_summary if error_summary is not None else {}),
            _jsonb(extras if extras is not None else {}),
            caller_system,
        ),
    )


def update_status(
    pg: PgDBConfig,
    run_id: int,
    *,
    status: str,
    task_dir: str | None = None,
    result_snapshot: Any = None,
    outputs_index: Any = None,
    error_summary: Any = None,
) -> None:
    pg.execute(
        UPDATE_STATUS_SQL,
        (
            status,
            task_dir,
            None if result_snapshot is None else _jsonb(result_snapshot),
            None if outputs_index is None else _jsonb(outputs_index),
            None if error_summary is None else _jsonb(error_summary),
            status,
            run_id,
        ),
    )


def query_by_id(pg: PgDBConfig, run_id: int) -> Optional[dict[str, Any]]:
    return _row_to_dict(pg.query_one(QUERY_BY_ID_SQL, (run_id,)))


def list_by_platform_task_id(pg: PgDBConfig, platform_task_id: int) -> list[dict[str, Any]]:
    rows = pg.query(LIST_BY_PLATFORM_TASK_ID_SQL, (platform_task_id,)) or []
    out: list[dict[str, Any]] = []
    for row in rows:
        mapped = _row_to_dict(row)
        if mapped is not None:
            out.append(mapped)
    return out


def delete_by_id(pg: PgDBConfig, run_id: int) -> int:
    return int(pg.execute(DELETE_BY_ID_SQL, (run_id,)) or 0)
