"""统一地图发布 DAO — public.busi_map_publish（新栈主写）。"""
from __future__ import annotations

import json
from typing import Any

from config.deps import PgDBConfig

INSERT_PENDING_SQL = """
    INSERT INTO public.busi_map_publish (
        publish_id, run_id, layer_kind, output_role,
        geoserver, publish_state, legend_snapshot, is_published
    ) VALUES (
        %s, %s, %s, %s,
        %s::jsonb, %s::jsonb, %s::jsonb, FALSE
    )
"""

MARK_SUCCEEDED_SQL = """
    UPDATE public.busi_map_publish
    SET geoserver = %s::jsonb,
        publish_state = %s::jsonb,
        legend_snapshot = COALESCE(%s::jsonb, legend_snapshot),
        is_published = TRUE,
        updated_time = NOW()
    WHERE publish_id = %s
"""

MARK_FAILED_SQL = """
    UPDATE public.busi_map_publish
    SET publish_state = %s::jsonb,
        is_published = FALSE,
        updated_time = NOW()
    WHERE publish_id = %s
"""

MARK_LIFECYCLE_SQL = """
    UPDATE public.busi_map_publish
    SET publish_state = COALESCE(publish_state, '{}'::jsonb) || %s::jsonb,
        is_published = %s,
        updated_time = NOW()
    WHERE publish_id = %s
"""

SELECT_PUBLISHED_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.busi_map_publish
    WHERE run_id = %s AND is_published = TRUE
    ORDER BY updated_time DESC NULLS LAST, created_time DESC
    LIMIT 1
"""

SELECT_LIST_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.busi_map_publish
    WHERE run_id = %s
    ORDER BY
      CASE WHEN layer_kind = 'prescription_map' THEN 0 ELSE 1 END,
      updated_time DESC NULLS LAST,
      created_time ASC
"""

DELETE_BY_RUN_ID_SQL = """
    DELETE FROM public.busi_map_publish
    WHERE run_id = %s
"""


def _jsonb(value: Any) -> str:
    if value is None:
        return "{}"
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def insert_pending(
    pg: PgDBConfig,
    *,
    publish_id: int,
    run_id: int,
    layer_kind: str = "prescription_map",
    output_role: str | None = None,
    geoserver: Any = None,
    publish_state: Any = None,
    legend_snapshot: Any = None,
) -> None:
    pg.execute(
        INSERT_PENDING_SQL,
        (
            publish_id,
            run_id,
            layer_kind,
            output_role,
            _jsonb(geoserver if geoserver is not None else {}),
            _jsonb(publish_state if publish_state is not None else {}),
            _jsonb(legend_snapshot if legend_snapshot is not None else {}),
        ),
    )


def mark_succeeded(
    pg: PgDBConfig,
    publish_id: int,
    *,
    geoserver: Any,
    publish_state: Any,
    legend_snapshot: Any = None,
) -> None:
    pg.execute(
        MARK_SUCCEEDED_SQL,
        (
            _jsonb(geoserver),
            _jsonb(publish_state),
            None if legend_snapshot is None else _jsonb(legend_snapshot),
            publish_id,
        ),
    )


def mark_failed(pg: PgDBConfig, publish_id: int, *, publish_state: Any) -> None:
    pg.execute(MARK_FAILED_SQL, (_jsonb(publish_state), publish_id))


def mark_lifecycle(
    pg: PgDBConfig,
    publish_id: int,
    *,
    publish_state: Any,
    is_published: bool,
) -> None:
    """Persist map availability without changing the scientific run status."""
    pg.execute(
        MARK_LIFECYCLE_SQL,
        (_jsonb(publish_state), bool(is_published), int(publish_id)),
    )


def query_published_by_run_id(pg: PgDBConfig, run_id: int):
    return pg.query_one(SELECT_PUBLISHED_BY_RUN_ID_SQL, (run_id,))


def list_by_run_id(pg: PgDBConfig, run_id: int):
    rows = pg.query(SELECT_LIST_BY_RUN_ID_SQL, (run_id,))
    if not rows:
        return []
    return list(rows)


def delete_by_run_id(pg: PgDBConfig, run_id: int) -> int:
    return int(pg.execute(DELETE_BY_RUN_ID_SQL, (run_id,)) or 0)
