"""RGB 地图发布 DAO — 主写 public.busi_map_publish（同步 psycopg2）。

兼容旧调用：primary_output_id 以字符串写入 output_role，查询时回填 primary_output_id。
"""
from __future__ import annotations

import json
from typing import Any

from config.deps import PgDBConfig
from psycopg2.extras import RealDictCursor

SELECT_BY_RUN_AND_OUTPUT_SQL = """
    SELECT publish_id, run_id, layer_kind,
           CASE WHEN output_role ~ '^[0-9]+$' THEN output_role::bigint ELSE NULL END AS primary_output_id,
           output_role, geoserver, publish_state, legend_snapshot, is_published,
           created_time, updated_time
    FROM public.busi_map_publish
    WHERE run_id = %s AND output_role = %s
"""

SELECT_PUBLISHED_BY_RUN_ID_SQL = """
    SELECT publish_id, run_id, layer_kind,
           CASE WHEN output_role ~ '^[0-9]+$' THEN output_role::bigint ELSE NULL END AS primary_output_id,
           output_role, geoserver, publish_state, legend_snapshot, is_published,
           created_time, updated_time
    FROM public.busi_map_publish
    WHERE run_id = %s AND is_published = TRUE
    ORDER BY updated_time DESC NULLS LAST, created_time DESC
    LIMIT 1
"""

SELECT_LIST_BY_RUN_ID_SQL = """
    SELECT publish_id, run_id, layer_kind,
           CASE WHEN output_role ~ '^[0-9]+$' THEN output_role::bigint ELSE NULL END AS primary_output_id,
           output_role, geoserver, publish_state, legend_snapshot, is_published,
           created_time, updated_time
    FROM public.busi_map_publish
    WHERE run_id = %s
    ORDER BY
      CASE WHEN layer_kind = 'prescription_map' THEN 0 ELSE 1 END,
      updated_time DESC NULLS LAST,
      created_time ASC
"""

SELECT_PUBLISHED_LIST_BY_RUN_ID_SQL = """
    SELECT publish_id, run_id, layer_kind,
           CASE WHEN output_role ~ '^[0-9]+$' THEN output_role::bigint ELSE NULL END AS primary_output_id,
           output_role, geoserver, publish_state, legend_snapshot, is_published,
           created_time, updated_time
    FROM public.busi_map_publish
    WHERE run_id = %s AND is_published = TRUE
    ORDER BY
      CASE WHEN layer_kind = 'prescription_map' THEN 0 ELSE 1 END,
      updated_time DESC NULLS LAST,
      created_time ASC
"""

SELECT_BY_RUN_AND_LAYER_KIND_SQL = """
    SELECT publish_id, run_id, layer_kind,
           CASE WHEN output_role ~ '^[0-9]+$' THEN output_role::bigint ELSE NULL END AS primary_output_id,
           output_role, geoserver, publish_state, legend_snapshot, is_published,
           created_time, updated_time
    FROM public.busi_map_publish
    WHERE run_id = %s AND layer_kind = %s
    ORDER BY updated_time DESC NULLS LAST, created_time DESC
    LIMIT 1
"""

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

DELETE_BY_RUN_ID_SQL = """
    DELETE FROM public.busi_map_publish WHERE run_id = %s
"""


def _json(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


def _with_dict_cursor(pg: PgDBConfig, fn):
    broken = False
    conn = pg._get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            return fn(conn, cur)
    except Exception as exc:
        from config.pg_config import is_pg_disconnect_error

        broken = is_pg_disconnect_error(exc)
        raise
    finally:
        pg.release_conn(conn, close=broken)


def get_by_run_and_output(
    pg: PgDBConfig,
    *,
    run_id: int,
    primary_output_id: int,
) -> dict[str, Any] | None:
    def _run(_conn, cur):
        cur.execute(SELECT_BY_RUN_AND_OUTPUT_SQL, (int(run_id), str(int(primary_output_id))))
        row = cur.fetchone()
        return dict(row) if row else None

    return _with_dict_cursor(pg, _run)


def get_published_by_run_id(pg: PgDBConfig, *, run_id: int) -> dict[str, Any] | None:
    def _run(_conn, cur):
        cur.execute(SELECT_PUBLISHED_BY_RUN_ID_SQL, (int(run_id),))
        row = cur.fetchone()
        return dict(row) if row else None

    return _with_dict_cursor(pg, _run)


def list_by_run_id(pg: PgDBConfig, *, run_id: int) -> list[dict[str, Any]]:
    def _run(_conn, cur):
        cur.execute(SELECT_LIST_BY_RUN_ID_SQL, (int(run_id),))
        return [dict(r) for r in cur.fetchall()]

    return _with_dict_cursor(pg, _run)


def list_published_by_run_id(pg: PgDBConfig, *, run_id: int) -> list[dict[str, Any]]:
    def _run(_conn, cur):
        cur.execute(SELECT_PUBLISHED_LIST_BY_RUN_ID_SQL, (int(run_id),))
        return [dict(r) for r in cur.fetchall()]

    return _with_dict_cursor(pg, _run)


def get_by_run_and_layer_kind(
    pg: PgDBConfig,
    *,
    run_id: int,
    layer_kind: str,
) -> dict[str, Any] | None:
    def _run(_conn, cur):
        cur.execute(SELECT_BY_RUN_AND_LAYER_KIND_SQL, (int(run_id), str(layer_kind)))
        row = cur.fetchone()
        return dict(row) if row else None

    return _with_dict_cursor(pg, _run)


def insert_pending(
    pg: PgDBConfig,
    *,
    publish_id: int,
    run_id: int,
    primary_output_id: int,
    layer_kind: str = "prescription_map",
    legend_snapshot: dict[str, Any] | None = None,
) -> None:
    def _run(conn, cur):
        cur.execute(
            INSERT_PENDING_SQL,
            (
                int(publish_id),
                int(run_id),
                layer_kind or "prescription_map",
                str(int(primary_output_id)),
                _json({}),
                _json({"status": "pending", "attempt_count": 0}),
                _json(legend_snapshot or {}),
            ),
        )
        conn.commit()

    _with_dict_cursor(pg, _run)


def mark_succeeded(
    pg: PgDBConfig,
    *,
    publish_id: int,
    geoserver: dict[str, Any],
    publish_state: dict[str, Any],
    legend_snapshot: dict[str, Any] | None = None,
) -> None:
    def _run(conn, cur):
        cur.execute(
            MARK_SUCCEEDED_SQL,
            (
                _json(geoserver),
                _json(publish_state),
                _json(legend_snapshot) if legend_snapshot is not None else None,
                int(publish_id),
            ),
        )
        conn.commit()

    _with_dict_cursor(pg, _run)


def mark_failed(
    pg: PgDBConfig,
    *,
    publish_id: int,
    publish_state: dict[str, Any],
) -> None:
    def _run(conn, cur):
        cur.execute(MARK_FAILED_SQL, (_json(publish_state), int(publish_id)))
        conn.commit()

    _with_dict_cursor(pg, _run)


def delete_by_run_id(pg: PgDBConfig, *, run_id: int) -> int:
    def _run(conn, cur):
        cur.execute(DELETE_BY_RUN_ID_SQL, (int(run_id),))
        conn.commit()
        return int(cur.rowcount or 0)

    return _with_dict_cursor(pg, _run)
