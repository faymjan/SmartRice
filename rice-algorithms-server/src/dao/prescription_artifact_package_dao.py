"""处方产物包 DAO — public.tb_prescription_artifact_package（遗留只读）。

B3：主路径已改写 busi_prescription_task.zip_package；本模块禁止再 INSERT/UPDATE 旧表。
保留 SELECT 供迁数/核对；写操作一律拒绝。
"""
from __future__ import annotations

from typing import Any, Optional

from config.deps import PgDBConfig
from psycopg2.extras import RealDictCursor

ARTIFACT_TYPE_ZIP = "zip"

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_READY = "ready"
STATUS_FAILED = "failed"

_WRITE_GONE = (
    "旧 tb_prescription_artifact_package 写入已停用；"
    "请使用 dao.busi_prescription_task_zip_dao（zip_package JSONB）。"
)

SELECT_BY_TASK_TYPE_SQL = """
    SELECT *
    FROM public.tb_prescription_artifact_package
    WHERE prescription_task_id = %s
      AND artifact_type = %s
    LIMIT 1
"""

SELECT_BY_RUN_SQL = """
    SELECT *
    FROM public.tb_prescription_artifact_package
    WHERE algorithm_run_id = %s
      AND artifact_type = %s
    ORDER BY updated_time DESC
    LIMIT 1
"""


def _with_dict_cursor(pg: PgDBConfig, fn):
    conn = pg._get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            result = fn(cur)
            conn.commit()
            return result
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        pg.release_conn(conn)


def _raise_write_gone(*_args, **_kwargs):
    raise RuntimeError(_WRITE_GONE)


upsert_pending = _raise_write_gone
mark_running = _raise_write_gone
mark_ready = _raise_write_gone
mark_failed = _raise_write_gone
delete_by_task_and_type = _raise_write_gone


def get_by_task_and_type(
    pg: PgDBConfig,
    *,
    prescription_task_id: int,
    artifact_type: str = ARTIFACT_TYPE_ZIP,
) -> Optional[dict[str, Any]]:
    def _run(cur):
        cur.execute(SELECT_BY_TASK_TYPE_SQL, (int(prescription_task_id), artifact_type))
        row = cur.fetchone()
        return dict(row) if row else None

    return _with_dict_cursor(pg, _run)


def get_by_run_and_type(
    pg: PgDBConfig,
    *,
    algorithm_run_id: int,
    artifact_type: str = ARTIFACT_TYPE_ZIP,
) -> Optional[dict[str, Any]]:
    def _run(cur):
        cur.execute(SELECT_BY_RUN_SQL, (int(algorithm_run_id), artifact_type))
        row = cur.fetchone()
        return dict(row) if row else None

    return _with_dict_cursor(pg, _run)
