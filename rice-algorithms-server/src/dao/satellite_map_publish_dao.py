"""
卫星地图发布 DAO — public.alg_map_publish。

当前会话层仍为 async SQLAlchemy（与既有 satellite persistence 一致；
未并入 RGB 同步 get_pg_db）。SQL / 参数组装集中于此，由 service 直连调用。
"""
from __future__ import annotations

import json
from typing import Any

import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession

SELECT_BY_RUN_AND_OUTPUT_SQL = """
    SELECT *
    FROM public.alg_map_publish
    WHERE run_id = :run_id AND primary_output_id = :primary_output_id
"""

INSERT_PENDING_SQL = """
    INSERT INTO public.alg_map_publish (
        publish_id, run_id, primary_output_id,
        geoserver, publish_state, is_published
    ) VALUES (
        :publish_id, :run_id, :primary_output_id,
        CAST(:geoserver AS jsonb),
        CAST(:publish_state AS jsonb),
        FALSE
    )
"""

MARK_SUCCEEDED_SQL = """
    UPDATE public.alg_map_publish
    SET geoserver = CAST(:geoserver AS jsonb),
        publish_state = CAST(:publish_state AS jsonb),
        is_published = TRUE,
        updated_time = NOW()
    WHERE publish_id = :publish_id
"""

MARK_FAILED_SQL = """
    UPDATE public.alg_map_publish
    SET publish_state = CAST(:publish_state AS jsonb),
        is_published = FALSE,
        updated_time = NOW()
    WHERE publish_id = :publish_id
"""

SELECT_BY_RUN_ID_SQL = """
    SELECT publish_id, run_id, primary_output_id,
           geoserver, publish_state, is_published,
           created_time, updated_time
    FROM public.alg_map_publish
    WHERE run_id = :run_id
    ORDER BY created_time ASC
"""

SELECT_PUBLISHED_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.alg_map_publish
    WHERE run_id = :run_id AND is_published = TRUE
    ORDER BY updated_time DESC NULLS LAST, created_time DESC
    LIMIT 1
"""

DELETE_BY_RUN_ID_SQL = """
    DELETE FROM public.alg_map_publish WHERE run_id = :run_id
"""

COUNT_PUBLISHED_SQL = """
    SELECT COUNT(*) AS total
    FROM public.alg_map_publish
    WHERE is_published = TRUE
"""

SELECT_PUBLISHED_PAGE_SQL = """
    SELECT publish_id, run_id, primary_output_id,
           geoserver, publish_state, is_published,
           created_time, updated_time
    FROM public.alg_map_publish
    WHERE is_published = TRUE
    ORDER BY updated_time DESC
    LIMIT :limit OFFSET :offset
"""


def _json(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


async def get_by_run_and_output(
    session: AsyncSession,
    *,
    run_id: int,
    primary_output_id: int,
) -> dict[str, Any] | None:
    row = (
        await session.execute(
            sqlalchemy.text(SELECT_BY_RUN_AND_OUTPUT_SQL),
            {"run_id": run_id, "primary_output_id": primary_output_id},
        )
    ).mappings().first()
    return dict(row) if row else None


async def insert_pending(
    session: AsyncSession,
    *,
    publish_id: int,
    run_id: int,
    primary_output_id: int,
) -> None:
    await session.execute(
        sqlalchemy.text(INSERT_PENDING_SQL),
        {
            "publish_id": publish_id,
            "run_id": run_id,
            "primary_output_id": primary_output_id,
            "geoserver": _json({}),
            "publish_state": _json({"status": "running", "attempt_count": 1}),
        },
    )


async def mark_succeeded(
    session: AsyncSession,
    *,
    publish_id: int,
    geoserver: dict[str, Any],
    publish_state: dict[str, Any],
) -> None:
    await session.execute(
        sqlalchemy.text(MARK_SUCCEEDED_SQL),
        {
            "publish_id": publish_id,
            "geoserver": _json(geoserver),
            "publish_state": _json(publish_state),
        },
    )


async def mark_failed(
    session: AsyncSession,
    *,
    publish_id: int,
    publish_state: dict[str, Any],
) -> None:
    await session.execute(
        sqlalchemy.text(MARK_FAILED_SQL),
        {
            "publish_id": publish_id,
            "publish_state": _json(publish_state),
        },
    )


async def list_by_run_id(session: AsyncSession, *, run_id: int) -> list[dict[str, Any]]:
    rows = (
        await session.execute(sqlalchemy.text(SELECT_BY_RUN_ID_SQL), {"run_id": run_id})
    ).mappings().all()
    return [dict(r) for r in rows]


async def get_published_by_run_id(
    session: AsyncSession,
    *,
    run_id: int,
) -> dict[str, Any] | None:
    row = (
        await session.execute(
            sqlalchemy.text(SELECT_PUBLISHED_BY_RUN_ID_SQL),
            {"run_id": run_id},
        )
    ).mappings().first()
    return dict(row) if row else None


async def delete_by_run_id(session: AsyncSession, *, run_id: int) -> int:
    result = await session.execute(
        sqlalchemy.text(DELETE_BY_RUN_ID_SQL),
        {"run_id": run_id},
    )
    return int(result.rowcount or 0)


async def list_published(
    session: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    offset = (page - 1) * page_size
    params = {"limit": page_size, "offset": offset}

    count_row = (await session.execute(sqlalchemy.text(COUNT_PUBLISHED_SQL))).one()
    total = int(count_row.total)

    rows = (
        await session.execute(sqlalchemy.text(SELECT_PUBLISHED_PAGE_SQL), params)
    ).mappings().all()
    return [dict(r) for r in rows], total
