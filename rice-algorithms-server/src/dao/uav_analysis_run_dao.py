"""
UAV 分析运行 DAO — public.alg_uav_analysis_run。

会话层为 async SQLAlchemy（与既有 UAV persistence 一致；未并入 RGB 同步 get_pg_db）。
另保留少量同步查询（PgDBConfig）供进度旁路。
"""
from __future__ import annotations

import json
from typing import Any, Optional

import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession

from config.deps import PgDBConfig
from model.enums.uav import UavCallerSystem, UavRunStatus, UavRunType
from model.uav_analysis_run import UavAnalysisRun

_ALLOWED_RUN_TYPES = frozenset(m.code for m in UavRunType)

INSERT_RUNNING_SQL = """
    INSERT INTO public.alg_uav_analysis_run (
        run_id, run_type, status, input_snapshot,
        session_id, progress_external_task_id, task_dir,
        caller_system, alg_job_id
    ) VALUES (
        :run_id, :run_type, :status, CAST(:input_snapshot AS jsonb),
        :session_id, :progress_external_task_id, :task_dir,
        :caller_system, CAST(:alg_job_id AS uuid)
    )
"""

MARK_SUCCEEDED_SQL = """
    UPDATE public.alg_uav_analysis_run
    SET status = :status,
        result_snapshot = CAST(:result_snapshot AS jsonb),
        outputs_index = CAST(:outputs_index AS jsonb),
        ui_hint = CAST(:ui_hint AS jsonb),
        {task_dir_clause}
        updated_time = NOW(),
        completed_time = NOW()
    WHERE run_id = :run_id
"""

MARK_FAILED_SQL = """
    UPDATE public.alg_uav_analysis_run
    SET status = :status,
        error_summary = CAST(:error_summary AS jsonb),
        updated_time = NOW(),
        completed_time = NOW()
    WHERE run_id = :run_id
"""

SELECT_BY_ID_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index, session_id,
           ui_hint, error_summary, alg_job_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_uav_analysis_run
    WHERE run_id = :run_id
"""

SELECT_BY_PROGRESS_TASK_ID_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index, session_id,
           ui_hint, error_summary, alg_job_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_uav_analysis_run
    WHERE progress_external_task_id = :task_id
    ORDER BY created_time DESC
    LIMIT 1
"""

SELECT_BY_TASK_DIR_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index, session_id,
           ui_hint, error_summary, alg_job_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_uav_analysis_run
    WHERE task_dir = :task_dir
    ORDER BY created_time DESC
    LIMIT 1
"""

SELECT_LIST_SQL = """
    SELECT run_id, run_type, status, task_dir, session_id,
           progress_external_task_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_uav_analysis_run
    WHERE {where_sql}
    ORDER BY created_time DESC
    LIMIT :limit OFFSET :offset
"""

COUNT_LIST_SQL = """
    SELECT COUNT(*) AS total
    FROM public.alg_uav_analysis_run
    WHERE {where_sql}
"""

DELETE_BY_ID_SQL = """
    DELETE FROM public.alg_uav_analysis_run WHERE run_id = :run_id
"""

# sync PgDBConfig（%s）
SELECT_BY_TASK_ID_SYNC_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index, session_id,
           ui_hint, error_summary, alg_job_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_uav_analysis_run
    WHERE progress_external_task_id = %s
    ORDER BY created_time DESC
    LIMIT 1
"""

SELECT_BY_ID_SYNC_SQL = """
    SELECT run_id, run_type, status, progress_external_task_id, task_dir,
           input_snapshot, result_snapshot, outputs_index, session_id,
           ui_hint, error_summary, alg_job_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_uav_analysis_run
    WHERE run_id = %s
"""


def _json(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


def _entity_from_mapping(row: Any) -> Optional[UavAnalysisRun]:
    if row is None:
        return None
    return UavAnalysisRun.from_mapping(row)


async def insert_running(
    session: AsyncSession,
    *,
    run_id: int,
    run_type: str,
    input_snapshot: dict[str, Any],
    session_id: str | None = None,
    progress_external_task_id: str | None = None,
    task_dir: str | None = None,
    caller_system: str = UavCallerSystem.UNIFIED.code,
    alg_job_id: str | None = None,
) -> None:
    if run_type not in _ALLOWED_RUN_TYPES:
        raise ValueError(f"invalid run_type: {run_type}")
    await session.execute(
        sqlalchemy.text(INSERT_RUNNING_SQL),
        {
            "run_id": run_id,
            "run_type": run_type,
            "status": UavRunStatus.RUNNING.code,
            "input_snapshot": _json(input_snapshot),
            "session_id": session_id,
            "progress_external_task_id": progress_external_task_id,
            "task_dir": task_dir,
            "caller_system": caller_system,
            "alg_job_id": alg_job_id,
        },
    )


async def mark_succeeded(
    session: AsyncSession,
    *,
    run_id: int,
    result_snapshot: dict[str, Any],
    outputs_index: list[Any],
    ui_hint: dict[str, Any] | None = None,
    task_dir: str | None = None,
) -> None:
    params: dict[str, Any] = {
        "run_id": run_id,
        "status": UavRunStatus.SUCCEEDED.code,
        "result_snapshot": _json(result_snapshot),
        "outputs_index": json.dumps(outputs_index or [], ensure_ascii=False),
        "ui_hint": _json(ui_hint or {}),
    }
    task_dir_clause = ""
    if task_dir is not None:
        task_dir_clause = "task_dir = :task_dir,"
        params["task_dir"] = task_dir
    await session.execute(
        sqlalchemy.text(MARK_SUCCEEDED_SQL.format(task_dir_clause=task_dir_clause)),
        params,
    )


async def mark_failed(
    session: AsyncSession,
    *,
    run_id: int,
    error_summary: dict[str, Any],
) -> None:
    await session.execute(
        sqlalchemy.text(MARK_FAILED_SQL),
        {
            "run_id": run_id,
            "status": UavRunStatus.FAILED.code,
            "error_summary": _json(error_summary),
        },
    )


async def get_by_id_async(session: AsyncSession, *, run_id: int) -> Optional[UavAnalysisRun]:
    row = (
        await session.execute(sqlalchemy.text(SELECT_BY_ID_SQL), {"run_id": run_id})
    ).mappings().first()
    return _entity_from_mapping(row)


async def get_by_progress_external_task_id(
    session: AsyncSession,
    *,
    task_id: str,
) -> Optional[UavAnalysisRun]:
    row = (
        await session.execute(
            sqlalchemy.text(SELECT_BY_PROGRESS_TASK_ID_SQL),
            {"task_id": str(task_id)},
        )
    ).mappings().first()
    return _entity_from_mapping(row)


async def get_by_task_dir(session: AsyncSession, *, task_dir: str) -> Optional[UavAnalysisRun]:
    row = (
        await session.execute(
            sqlalchemy.text(SELECT_BY_TASK_DIR_SQL),
            {"task_dir": str(task_dir)},
        )
    ).mappings().first()
    return _entity_from_mapping(row)


def _list_filters(
    *,
    status: str | None,
    session_id: str | None,
    run_type: str | None,
    created_time_from: Any | None,
    created_time_to: Any | None,
) -> tuple[str, dict[str, Any]]:
    filters = ["1=1"]
    params: dict[str, Any] = {}
    if status:
        filters.append("status = :status")
        params["status"] = status
    if session_id:
        filters.append("session_id = :session_id")
        params["session_id"] = session_id
    if run_type:
        filters.append("run_type = :run_type")
        params["run_type"] = run_type
    if created_time_from is not None:
        filters.append("created_time >= :created_time_from")
        params["created_time_from"] = created_time_from
    if created_time_to is not None:
        filters.append("created_time <= :created_time_to")
        params["created_time_to"] = created_time_to
    return " AND ".join(filters), params


async def list_runs(
    session: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
    session_id: str | None = None,
    run_type: str | None = None,
    created_time_from: Any | None = None,
    created_time_to: Any | None = None,
) -> tuple[list[UavAnalysisRun], int]:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    offset = (page - 1) * page_size
    where_sql, params = _list_filters(
        status=status,
        session_id=session_id,
        run_type=run_type,
        created_time_from=created_time_from,
        created_time_to=created_time_to,
    )
    params = {**params, "limit": page_size, "offset": offset}
    count_row = (
        await session.execute(sqlalchemy.text(COUNT_LIST_SQL.format(where_sql=where_sql)), params)
    ).one()
    total = int(count_row.total)
    rows = (
        await session.execute(sqlalchemy.text(SELECT_LIST_SQL.format(where_sql=where_sql)), params)
    ).mappings().all()
    return [UavAnalysisRun.from_mapping(r) for r in rows], total


async def delete_by_id(session: AsyncSession, *, run_id: int) -> bool:
    result = await session.execute(sqlalchemy.text(DELETE_BY_ID_SQL), {"run_id": run_id})
    return int(result.rowcount or 0) > 0


def get_by_task_id(pg: PgDBConfig, task_id: str) -> Optional[UavAnalysisRun]:
    row = pg.query_one(SELECT_BY_TASK_ID_SYNC_SQL, (str(task_id),))
    return UavAnalysisRun.from_db_row(row) if row else None


def get_by_id(pg: PgDBConfig, run_id: int) -> Optional[UavAnalysisRun]:
    row = pg.query_one(SELECT_BY_ID_SYNC_SQL, (int(run_id),))
    return UavAnalysisRun.from_db_row(row) if row else None
