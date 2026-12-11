"""busi_prescription_task.zip_package JSONB 读写（新栈 ZIP 主写）。"""
from __future__ import annotations

import json
from typing import Any, Optional

from config.deps import PgDBConfig
from psycopg2.extras import RealDictCursor

ARTIFACT_TYPE_ZIP = "zip"

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_READY = "ready"
STATUS_FAILED = "failed"

SELECT_ZIP_PACKAGE_SQL = """
    SELECT zip_package
    FROM public.busi_prescription_task
    WHERE id = %s
    LIMIT 1
"""

UPDATE_ZIP_NODE_SQL = """
    UPDATE public.busi_prescription_task
    SET zip_package = jsonb_set(
            COALESCE(zip_package, '{}'::jsonb),
            '{zip}',
            %s::jsonb,
            true
        ),
        update_time = NOW()
    WHERE id = %s
    RETURNING zip_package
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


def _jsonb(value: Any) -> str:
    if value is None:
        return "{}"
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def get_zip_node(pg: PgDBConfig, *, prescription_task_id: int) -> Optional[dict[str, Any]]:
    def _run(cur):
        cur.execute(SELECT_ZIP_PACKAGE_SQL, (int(prescription_task_id),))
        row = cur.fetchone()
        if not row:
            return None
        zp = row.get("zip_package")
        if isinstance(zp, str):
            try:
                zp = json.loads(zp)
            except Exception:
                return None
        if not isinstance(zp, dict):
            return None
        node = zp.get("zip")
        return dict(node) if isinstance(node, dict) else None

    return _with_dict_cursor(pg, _run)


def upsert_zip_node(
    pg: PgDBConfig,
    *,
    prescription_task_id: int,
    node: dict[str, Any],
) -> dict[str, Any]:
    payload = _jsonb(node)

    def _run(cur):
        cur.execute(UPDATE_ZIP_NODE_SQL, (payload, int(prescription_task_id)))
        row = cur.fetchone()
        if not row:
            return {}
        zp = row.get("zip_package")
        if isinstance(zp, str):
            try:
                zp = json.loads(zp)
            except Exception:
                return {}
        if not isinstance(zp, dict):
            return {}
        z = zp.get("zip")
        return dict(z) if isinstance(z, dict) else {}

    return _with_dict_cursor(pg, _run)


def upsert_pending(
    pg: PgDBConfig,
    *,
    prescription_task_id: int,
    algorithm_run_id: int | None,
    bucket: str,
    object_key: str,
    job_id: str | None = None,
) -> dict[str, Any]:
    node = {
        "status": STATUS_PENDING,
        "artifactType": ARTIFACT_TYPE_ZIP,
        "algorithmRunId": str(algorithm_run_id) if algorithm_run_id is not None else None,
        "bucket": bucket or "",
        "objectKey": object_key or "",
        "jobId": job_id,
        "errorMessage": None,
        "sizeBytes": None,
        "etag": None,
        "contentType": None,
        "readyTime": None,
    }
    return upsert_zip_node(pg, prescription_task_id=prescription_task_id, node=node)


def mark_running(
    pg: PgDBConfig,
    *,
    prescription_task_id: int,
    job_id: str | None = None,
) -> Optional[dict[str, Any]]:
    current = get_zip_node(pg, prescription_task_id=prescription_task_id) or {}
    current["status"] = STATUS_RUNNING
    if job_id:
        current["jobId"] = job_id
    current["errorMessage"] = None
    return upsert_zip_node(pg, prescription_task_id=prescription_task_id, node=current)


def mark_ready(
    pg: PgDBConfig,
    *,
    prescription_task_id: int,
    bucket: str,
    object_key: str,
    size_bytes: int | None,
    etag: str | None,
    content_type: str | None,
    job_id: str | None = None,
) -> Optional[dict[str, Any]]:
    from datetime import datetime, timezone

    current = get_zip_node(pg, prescription_task_id=prescription_task_id) or {}
    current.update(
        {
            "status": STATUS_READY,
            "bucket": bucket or "",
            "objectKey": object_key or "",
            "sizeBytes": size_bytes,
            "etag": etag,
            "contentType": content_type,
            "errorMessage": None,
            "readyTime": datetime.now(timezone.utc).isoformat(),
        }
    )
    if job_id:
        current["jobId"] = job_id
    return upsert_zip_node(pg, prescription_task_id=prescription_task_id, node=current)


def mark_failed(
    pg: PgDBConfig,
    *,
    prescription_task_id: int,
    error_message: str,
    job_id: str | None = None,
) -> Optional[dict[str, Any]]:
    current = get_zip_node(pg, prescription_task_id=prescription_task_id) or {}
    current["status"] = STATUS_FAILED
    current["errorMessage"] = (error_message or "")[:1000]
    if job_id:
        current["jobId"] = job_id
    return upsert_zip_node(pg, prescription_task_id=prescription_task_id, node=current)
