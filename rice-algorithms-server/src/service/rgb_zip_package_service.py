"""RGB ZIP 异步打包上传（默认同进程 daemon 线程）。

分析 SUCCESS 后入队：打 ZIP → MinIO → 写 busi_prescription_task.zip_package JSONB。
默认不依赖独立 RQ worker；后续若要拆分，设 ``USE_RGB_ZIP_RQ=1`` 并启动
``python -m bootstrap.rgb_zip_rq_worker``。
"""
from __future__ import annotations

import os
import threading
from typing import Any

from client.s3_object_client import resolve_rust_fs_settings, upload_file
from common.logging_utils import get_logger
from common.snowflake_id import next_snowflake_id
from config.application_config import get_application_config
from dao import busi_prescription_task_zip_dao as zip_dao
from dao import rgb_analysis_run_dao
from service import rgb_algorithm_service as rgb_svc

logger = get_logger("rgb_zip_package_service")

QUEUE_NAME = "rgb_zip"
ARTIFACT_TYPE_ZIP = zip_dao.ARTIFACT_TYPE_ZIP
OBJECT_KEY_FMT = "prescription/{task_id}/dji.zip"
CONTENT_TYPE_ZIP = "application/zip"


def _redis_url() -> str | None:
    return get_application_config().redis_url() or None


def _use_rgb_zip_rq() -> bool:
    """Opt-in：走 Redis RQ（需另启 rgb_zip worker）。默认关闭。"""
    return str(os.environ.get("USE_RGB_ZIP_RQ", "0")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _require_redis_queue() -> bool:
    return str(os.environ.get("REQUIRE_REDIS_QUEUE", "0")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _object_key_for_task(prescription_task_id: int | str) -> str:
    return OBJECT_KEY_FMT.format(task_id=str(prescription_task_id).strip())


def _parse_task_id(raw: Any) -> int | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _start_inprocess_thread(
    *,
    prescription_task_id: int,
    run_id: int,
    job_id: str,
    trigger: str,
    output_dir: str | None = None,
) -> None:
    threading.Thread(
        target=run_zip_package_job,
        kwargs={
            "prescription_task_id": prescription_task_id,
            "run_id": run_id,
            "job_id": job_id,
            "trigger": trigger,
            "output_dir": output_dir,
        },
        daemon=True,
        name=f"rgb-zip-{job_id}",
    ).start()


def get_zip_package_status(*, prescription_task_id: str | int) -> dict[str, Any]:
    tid = _parse_task_id(prescription_task_id)
    if tid is None:
        raise ValueError("prescription_task_id 非法")
    pg = rgb_svc._require_pg()
    node = zip_dao.get_zip_node(pg, prescription_task_id=tid)
    if not node:
        return {
            "prescriptionTaskId": str(tid),
            "artifactType": ARTIFACT_TYPE_ZIP,
            "status": "missing",
            "found": False,
        }
    return _node_to_public(tid, node)


def _node_to_public(tid: int, node: dict[str, Any]) -> dict[str, Any]:
    run_id = node.get("algorithmRunId") or node.get("algorithm_run_id")
    return {
        "found": True,
        "prescriptionTaskId": str(tid),
        "algorithmRunId": str(run_id) if run_id is not None else None,
        "artifactType": node.get("artifactType") or ARTIFACT_TYPE_ZIP,
        "bucket": node.get("bucket") or "",
        "objectKey": node.get("objectKey") or node.get("object_key") or "",
        "status": node.get("status") or zip_dao.STATUS_PENDING,
        "sizeBytes": node.get("sizeBytes") if node.get("sizeBytes") is not None else node.get("size_bytes"),
        "etag": node.get("etag"),
        "contentType": node.get("contentType") or node.get("content_type"),
        "jobId": node.get("jobId") or node.get("job_id"),
        "errorMessage": node.get("errorMessage") or node.get("error_message"),
        "readyTime": node.get("readyTime") or node.get("ready_time"),
    }


def enqueue_zip_package(
    *,
    prescription_task_id: str | int,
    run_id: str | int,
    trigger: str = "auto",
    output_dir: str | None = None,
) -> dict[str, Any]:
    """UPSERT pending，并在同进程异步执行打包（默认）。

    ``output_dir``：可选绝对产物目录（卫星消息化传入；RGB 可省略，由 run 账本解析）。
    """
    tid = _parse_task_id(prescription_task_id)
    rid = _parse_task_id(run_id)
    if tid is None:
        raise ValueError("prescription_task_id 非法")
    if rid is None:
        raise ValueError("run_id 非法")

    cfg = resolve_rust_fs_settings()
    bucket = (cfg.bucket_name or "").strip()
    object_key = _object_key_for_task(tid)
    job_id = f"rgb-zip-{tid}-{rid}-{trigger}-{next_snowflake_id()}"

    pg = rgb_svc._require_pg()
    zip_dao.upsert_pending(
        pg,
        prescription_task_id=tid,
        algorithm_run_id=rid,
        bucket=bucket,
        object_key=object_key,
        job_id=job_id,
    )

    dispatch_mode = _dispatch_zip_job(
        prescription_task_id=tid,
        run_id=rid,
        job_id=job_id,
        trigger=trigger,
        output_dir=output_dir,
    )
    return {
        "prescriptionTaskId": str(tid),
        "algorithmRunId": str(rid),
        "jobId": job_id,
        "objectKey": object_key,
        "status": zip_dao.STATUS_PENDING,
        "dispatch": dispatch_mode,
        "trigger": trigger,
    }


def regenerate_zip_package(
    *,
    prescription_task_id: str | int | None = None,
    run_id: str | int | None = None,
) -> dict[str, Any]:
    """运维重建：按 task 或 run 定位后重新入队。"""
    tid = _parse_task_id(prescription_task_id)
    rid = _parse_task_id(run_id)
    pg = rgb_svc._require_pg()

    if tid is None and rid is not None:
        entity = rgb_analysis_run_dao.query_by_id(pg, rid)
        if entity is None:
            raise LookupError(f"run 不存在: {rid}")
        ptid = getattr(entity, "platform_task_id", None)
        tid = _parse_task_id(ptid)
        if tid is None:
            snap = entity.input_snapshot if isinstance(entity.input_snapshot, dict) else {}
            params = snap.get("params") if isinstance(snap.get("params"), dict) else {}
            tid = _parse_task_id(
                params.get("prescription_task_id")
                or snap.get("prescription_task_id")
            )
            if tid is None:
                raise LookupError("无法从 run 解析 prescription_task_id")

    if tid is None:
        raise ValueError("请提供 prescription_task_id 或 run_id")

    if rid is None:
        node = zip_dao.get_zip_node(pg, prescription_task_id=tid)
        if node:
            rid = _parse_task_id(node.get("algorithmRunId") or node.get("algorithm_run_id"))
        if rid is None:
            raise LookupError("缺少 algorithm_run_id，无法重建")

    output_dir: str | None = None
    try:
        from dao import busi_analysis_run_dao as busi_run_dao

        busi_row = busi_run_dao.query_by_id(pg, rid)
        if isinstance(busi_row, dict):
            snap = busi_row.get("result_snapshot") or {}
            if isinstance(snap, dict):
                output_dir = str(snap.get("output_dir") or "").strip() or None
            if not output_dir:
                inp = busi_row.get("input_snapshot") or {}
                if isinstance(inp, dict):
                    output_dir = str(inp.get("output_dir") or inp.get("output_root") or "").strip() or None
    except Exception as exc:
        logger.debug("regenerate_zip: busi output_dir lookup skipped: %s", exc)

    return enqueue_zip_package(
        prescription_task_id=tid,
        run_id=rid,
        trigger="manual_regen",
        output_dir=output_dir,
    )


def _dispatch_zip_job(
    *,
    prescription_task_id: int,
    run_id: int,
    job_id: str,
    trigger: str,
    output_dir: str | None = None,
) -> str:
    """默认同进程线程；仅当 USE_RGB_ZIP_RQ=1 时走独立队列。"""
    if not _use_rgb_zip_rq():
        logger.info("rgb_zip %s dispatch=inprocess (default)", job_id)
        _start_inprocess_thread(
            prescription_task_id=prescription_task_id,
            run_id=run_id,
            job_id=job_id,
            trigger=trigger,
            output_dir=output_dir,
        )
        return "inprocess"

    url = _redis_url()
    if url:
        try:
            from redis import Redis
            from rq import Queue

            conn = Redis.from_url(
                url,
                socket_connect_timeout=3,
                socket_timeout=5,
                decode_responses=False,
            )
            conn.ping()
            q = Queue(name=QUEUE_NAME, connection=conn)
            timeout = min(
                max(
                    int(os.environ.get("RQ_JOB_TIMEOUT", os.environ.get("RQ_DEFAULT_TIMEOUT", "3600"))),
                    60,
                ),
                24 * 60 * 60,
            )
            q.enqueue(
                run_zip_package_job,
                kwargs={
                    "prescription_task_id": prescription_task_id,
                    "run_id": run_id,
                    "job_id": job_id,
                    "trigger": trigger,
                    "output_dir": output_dir,
                },
                job_id=job_id,
                job_timeout=timeout,
                result_ttl=86400,
                failure_ttl=86400,
            )
            logger.info("rgb_zip %s enqueued via RQ queue=%s", job_id, QUEUE_NAME)
            return "rq"
        except Exception as exc:
            if _require_redis_queue():
                raise RuntimeError(f"[REDIS_REQUIRED] rgb_zip enqueue failed: {exc}") from exc
            logger.warning(
                "rgb_zip %s RQ enqueue failed (%s); fallback in-process",
                job_id,
                exc,
            )

    if _require_redis_queue():
        raise RuntimeError("[REDIS_REQUIRED] Redis 未配置或不可用，无法入队 rgb_zip")

    logger.warning("rgb_zip %s RQ unavailable; fallback in-process", job_id)
    _start_inprocess_thread(
        prescription_task_id=prescription_task_id,
        run_id=run_id,
        job_id=job_id,
        trigger=trigger,
        output_dir=output_dir,
    )
    return "inprocess_fallback"


def run_zip_package_job(
    *,
    prescription_task_id: int | str,
    run_id: int | str,
    job_id: str | None = None,
    trigger: str = "auto",
    output_dir: str | None = None,
) -> dict[str, Any]:
    """打包入口（同进程线程或 RQ worker 均可调用）：打包 → 上传 → 落 busi zip_package。"""
    tid = _parse_task_id(prescription_task_id)
    rid = _parse_task_id(run_id)
    if tid is None or rid is None:
        raise ValueError("prescription_task_id / run_id 非法")

    jid = (job_id or f"rgb-zip-{tid}-{rid}").strip()
    pg = rgb_svc._require_pg()
    zip_dao.mark_running(pg, prescription_task_id=tid, job_id=jid)

    try:
        explicit = str(output_dir or "").strip()
        if explicit:
            out_dir = explicit
        else:
            entity = rgb_analysis_run_dao.query_by_id(pg, rid)
            if entity is None:
                raise LookupError(f"run 不存在: {rid}")
            out_dir = rgb_svc._absolute_output_dir_from_run_entity(entity)
        zip_path = rgb_svc.resolve_download_zip_path(out_dir)
        object_key = _object_key_for_task(tid)
        uploaded = upload_file(
            local_path=str(zip_path),
            object_key=object_key,
            content_type=CONTENT_TYPE_ZIP,
        )
        node = zip_dao.mark_ready(
            pg,
            prescription_task_id=tid,
            bucket=str(uploaded.get("bucket") or ""),
            object_key=str(uploaded.get("object_key") or object_key),
            size_bytes=uploaded.get("size_bytes"),
            etag=uploaded.get("etag"),
            content_type=str(uploaded.get("content_type") or CONTENT_TYPE_ZIP),
            job_id=jid,
        )
        logger.info(
            "rgb_zip ready task=%s run=%s key=%s trigger=%s",
            tid,
            rid,
            object_key,
            trigger,
        )
        return _node_to_public(tid, node or {})
    except Exception as exc:
        logger.exception("rgb_zip failed task=%s run=%s: %s", tid, rid, exc)
        zip_dao.mark_failed(
            pg,
            prescription_task_id=tid,
            error_message=str(exc),
            job_id=jid,
        )
        raise
