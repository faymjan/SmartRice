"""
卫星分析运行 DAO — public.alg_analysis_run。

当前会话层仍为 async SQLAlchemy（与既有 satellite persistence 一致；
未并入 RGB 同步 get_pg_db）。SQL / 参数组装集中于此，由 service 直连调用。
"""
from __future__ import annotations

import json
from typing import Any, Optional

import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession

from model.enums.satellite import SatelliteCallerSystem, SatelliteRunStatus
from model.satellite_analysis_run import SatelliteAnalysisRun

INSERT_RUNNING_SQL = """
    INSERT INTO public.alg_analysis_run (
        run_id, run_type, status, input_snapshot,
        session_id, progress_external_task_id, caller_system
    ) VALUES (
        :run_id, :run_type, :status, CAST(:input_snapshot AS jsonb),
        :session_id, :progress_external_task_id, :caller_system
    )
"""

MARK_SUCCEEDED_SQL = """
    UPDATE public.alg_analysis_run
    SET status = :status,
        result_snapshot = CAST(:result_snapshot AS jsonb),
        candidates = CAST(:candidates AS jsonb),
        outputs_index = CAST(:outputs_index AS jsonb),
        ui_hint = CAST(:ui_hint AS jsonb),
        updated_time = NOW(),
        completed_time = NOW()
    WHERE run_id = :run_id
"""

MARK_FAILED_SQL = """
    UPDATE public.alg_analysis_run
    SET status = :status,
        error_summary = CAST(:error_summary AS jsonb),
        updated_time = NOW(),
        completed_time = NOW()
    WHERE run_id = :run_id
"""

SELECT_BY_ID_SQL = """
    SELECT run_id, run_type, status, session_id,
           progress_external_task_id, caller_system,
           input_snapshot, result_snapshot, candidates, outputs_index,
           ui_hint, error_summary,
           created_time, updated_time, completed_time
    FROM public.alg_analysis_run
    WHERE run_id = :run_id
"""

SELECT_BY_PROGRESS_TASK_ID_SQL = """
    SELECT run_id, run_type, status, session_id,
           progress_external_task_id, caller_system,
           input_snapshot, result_snapshot, candidates, outputs_index,
           ui_hint, error_summary,
           created_time, updated_time, completed_time
    FROM public.alg_analysis_run
    WHERE progress_external_task_id = :task_id
    ORDER BY created_time DESC
    LIMIT 1
"""

SELECT_LIST_SQL = """
    SELECT run_id, run_type, status, session_id,
           progress_external_task_id, caller_system,
           created_time, updated_time, completed_time
    FROM public.alg_analysis_run
    WHERE {where_sql}
    ORDER BY created_time DESC
    LIMIT :limit OFFSET :offset
"""

COUNT_LIST_SQL = """
    SELECT COUNT(*) AS total
    FROM public.alg_analysis_run
    WHERE {where_sql}
"""

DELETE_BY_ID_SQL = """
    DELETE FROM public.alg_analysis_run WHERE run_id = :run_id
"""


def _json(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


def get_insert_running_params(
    *,
    run_id: int,
    run_type: str,
    input_snapshot: dict[str, Any],
    session_id: str | None = None,
    progress_external_task_id: str | None = None,
    caller_system: str = SatelliteCallerSystem.UNIFIED.code,
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "run_type": run_type,
        "status": SatelliteRunStatus.RUNNING.code,
        "input_snapshot": _json(input_snapshot),
        "session_id": session_id,
        "progress_external_task_id": progress_external_task_id,
        "caller_system": caller_system,
    }


async def insert_running(
    session: AsyncSession,
    *,
    run_id: int,
    run_type: str,
    input_snapshot: dict[str, Any],
    session_id: str | None = None,
    progress_external_task_id: str | None = None,
    caller_system: str = SatelliteCallerSystem.UNIFIED.code,
) -> None:
    await session.execute(
        sqlalchemy.text(INSERT_RUNNING_SQL),
        get_insert_running_params(
            run_id=run_id,
            run_type=run_type,
            input_snapshot=input_snapshot,
            session_id=session_id,
            progress_external_task_id=progress_external_task_id,
            caller_system=caller_system,
        ),
    )


async def mark_succeeded(
    session: AsyncSession,
    *,
    run_id: int,
    result_snapshot: dict[str, Any],
    candidates: list[Any],
    outputs_index: list[Any],
    ui_hint: dict[str, Any] | None = None,
) -> None:
    await session.execute(
        sqlalchemy.text(MARK_SUCCEEDED_SQL),
        {
            "run_id": run_id,
            "status": SatelliteRunStatus.SUCCEEDED.code,
            "result_snapshot": _json(result_snapshot),
            "candidates": json.dumps(candidates or [], ensure_ascii=False),
            "outputs_index": json.dumps(outputs_index or [], ensure_ascii=False),
            "ui_hint": _json(ui_hint or {}),
        },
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
            "status": SatelliteRunStatus.FAILED.code,
            "error_summary": _json(error_summary),
        },
    )


async def get_by_id(session: AsyncSession, *, run_id: int) -> Optional[SatelliteAnalysisRun]:
    row = (
        await session.execute(sqlalchemy.text(SELECT_BY_ID_SQL), {"run_id": run_id})
    ).mappings().first()
    return SatelliteAnalysisRun.from_mapping(row) if row else None


async def get_by_progress_external_task_id(
    session: AsyncSession,
    *,
    task_id: str,
) -> Optional[SatelliteAnalysisRun]:
    row = (
        await session.execute(
            sqlalchemy.text(SELECT_BY_PROGRESS_TASK_ID_SQL),
            {"task_id": str(task_id)},
        )
    ).mappings().first()
    return SatelliteAnalysisRun.from_mapping(row) if row else None


def _list_filters(
    *,
    status: str | None,
    session_id: str | None,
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
    created_time_from: Any | None = None,
    created_time_to: Any | None = None,
) -> tuple[list[SatelliteAnalysisRun], int]:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    offset = (page - 1) * page_size
    where_sql, params = _list_filters(
        status=status,
        session_id=session_id,
        created_time_from=created_time_from,
        created_time_to=created_time_to,
    )
    params = {**params, "limit": page_size, "offset": offset}

    count_row = (
        await session.execute(
            sqlalchemy.text(COUNT_LIST_SQL.format(where_sql=where_sql)),
            params,
        )
    ).one()
    total = int(count_row.total)

    rows = (
        await session.execute(
            sqlalchemy.text(SELECT_LIST_SQL.format(where_sql=where_sql)),
            params,
        )
    ).mappings().all()
    return [SatelliteAnalysisRun.from_mapping(r) for r in rows], total


async def delete_by_id(session: AsyncSession, *, run_id: int) -> bool:
    result = await session.execute(sqlalchemy.text(DELETE_BY_ID_SQL), {"run_id": run_id})
    return int(result.rowcount or 0) > 0
