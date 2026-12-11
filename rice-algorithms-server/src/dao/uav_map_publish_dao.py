"""
UAV 地图发布 DAO — public.alg_uav_map_publish。

会话层为 async SQLAlchemy（与既有 UAV persistence 一致；
未并入 RGB 同步 get_pg_db）。SQL / 参数组装集中于此，由 service 直连调用。
"""
from __future__ import annotations

import json
from typing import Any

import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession

from model.vo.uav.runs import assert_layer_kind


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
            sqlalchemy.text(
                """
                SELECT *
                FROM public.alg_uav_map_publish
                WHERE run_id = :run_id AND primary_output_id = :primary_output_id
                """
            ),
            {"run_id": run_id, "primary_output_id": primary_output_id},
        )
    ).mappings().first()
    return dict(row) if row else None


async def get_by_run_and_layer_kind(
    session: AsyncSession,
    *,
    run_id: int,
    layer_kind: str,
) -> dict[str, Any] | None:
    row = (
        await session.execute(
            sqlalchemy.text(
                """
                SELECT *
                FROM public.alg_uav_map_publish
                WHERE run_id = :run_id AND layer_kind = :layer_kind
                ORDER BY updated_time DESC NULLS LAST, created_time DESC
                LIMIT 1
                """
            ),
            {"run_id": run_id, "layer_kind": layer_kind},
        )
    ).mappings().first()
    return dict(row) if row else None


async def insert_pending(
    session: AsyncSession,
    *,
    publish_id: int,
    run_id: int,
    primary_output_id: int,
    layer_kind: str = "prescription_map",
    legend_snapshot: dict[str, Any] | None = None,
) -> None:
    assert_layer_kind(layer_kind)
    await session.execute(
        sqlalchemy.text(
            """
            INSERT INTO public.alg_uav_map_publish (
                publish_id, run_id, primary_output_id, layer_kind,
                geoserver, publish_state, legend_snapshot, is_published
            ) VALUES (
                :publish_id, :run_id, :primary_output_id, :layer_kind,
                CAST(:geoserver AS jsonb),
                CAST(:publish_state AS jsonb),
                CAST(:legend_snapshot AS jsonb),
                FALSE
            )
            """
        ),
        {
            "publish_id": publish_id,
            "run_id": run_id,
            "primary_output_id": primary_output_id,
            "layer_kind": layer_kind,
            "geoserver": _json({}),
            "publish_state": _json({"status": "running", "attempt_count": 1}),
            "legend_snapshot": _json(legend_snapshot or {}),
        },
    )


async def mark_succeeded(
    session: AsyncSession,
    *,
    publish_id: int,
    geoserver: dict[str, Any],
    publish_state: dict[str, Any],
    legend_snapshot: dict[str, Any] | None = None,
) -> None:
    legend_clause = ""
    params: dict[str, Any] = {
        "publish_id": publish_id,
        "geoserver": _json(geoserver),
        "publish_state": _json(publish_state),
    }
    if legend_snapshot is not None:
        legend_clause = "legend_snapshot = CAST(:legend_snapshot AS jsonb),"
        params["legend_snapshot"] = _json(legend_snapshot)

    await session.execute(
        sqlalchemy.text(
            f"""
            UPDATE public.alg_uav_map_publish
            SET geoserver = CAST(:geoserver AS jsonb),
                publish_state = CAST(:publish_state AS jsonb),
                {legend_clause}
                is_published = TRUE,
                updated_time = NOW()
            WHERE publish_id = :publish_id
            """
        ),
        params,
    )


async def mark_failed(
    session: AsyncSession,
    *,
    publish_id: int,
    publish_state: dict[str, Any],
) -> None:
    await session.execute(
        sqlalchemy.text(
            """
            UPDATE public.alg_uav_map_publish
            SET publish_state = CAST(:publish_state AS jsonb),
                is_published = FALSE,
                updated_time = NOW()
            WHERE publish_id = :publish_id
            """
        ),
        {
            "publish_id": publish_id,
            "publish_state": _json(publish_state),
        },
    )


async def list_by_run_id(session: AsyncSession, *, run_id: int) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            sqlalchemy.text(
                """
                SELECT publish_id, run_id, primary_output_id, layer_kind,
                       geoserver, publish_state, legend_snapshot, is_published,
                       created_time, updated_time
                FROM public.alg_uav_map_publish
                WHERE run_id = :run_id
                ORDER BY created_time ASC
                """
            ),
            {"run_id": run_id},
        )
    ).mappings().all()
    return [dict(r) for r in rows]


async def get_published_by_run_id(
    session: AsyncSession,
    *,
    run_id: int,
    layer_kind: str | None = None,
) -> dict[str, Any] | None:
    filters = ["run_id = :run_id", "is_published = TRUE"]
    params: dict[str, Any] = {"run_id": run_id}
    if layer_kind:
        filters.append("layer_kind = :layer_kind")
        params["layer_kind"] = layer_kind
    where_sql = " AND ".join(filters)
    row = (
        await session.execute(
            sqlalchemy.text(
                f"""
                SELECT *
                FROM public.alg_uav_map_publish
                WHERE {where_sql}
                ORDER BY updated_time DESC NULLS LAST, created_time DESC
                LIMIT 1
                """
            ),
            params,
        )
    ).mappings().first()
    return dict(row) if row else None


async def delete_by_run_id(session: AsyncSession, *, run_id: int) -> int:
    result = await session.execute(
        sqlalchemy.text("DELETE FROM public.alg_uav_map_publish WHERE run_id = :run_id"),
        {"run_id": run_id},
    )
    return int(result.rowcount or 0)


async def list_published(
    session: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
    layer_kind: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    offset = (page - 1) * page_size
    params: dict[str, Any] = {"limit": page_size, "offset": offset}

    filters = ["is_published = TRUE"]
    if layer_kind:
        filters.append("layer_kind = :layer_kind")
        params["layer_kind"] = layer_kind
    where_sql = " AND ".join(filters)

    count_row = (
        await session.execute(
            sqlalchemy.text(
                f"""
                SELECT COUNT(*) AS total
                FROM public.alg_uav_map_publish
                WHERE {where_sql}
                """
            ),
            params,
        )
    ).one()
    total = int(count_row.total)

    rows = (
        await session.execute(
            sqlalchemy.text(
                f"""
                SELECT publish_id, run_id, primary_output_id, layer_kind,
                       geoserver, publish_state, legend_snapshot, is_published,
                       created_time, updated_time
                FROM public.alg_uav_map_publish
                WHERE {where_sql}
                ORDER BY updated_time DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )
    ).mappings().all()
    return [dict(r) for r in rows], total
