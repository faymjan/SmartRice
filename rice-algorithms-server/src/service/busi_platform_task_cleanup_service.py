"""按 platform_task_id 清理 busi_analysis_run / busi_map_publish + GeoServer（卫星）。

Java busi 删除编排调用；不删共享盘 taskHome（由 Java 负责）。
"""
from __future__ import annotations

from typing import Any

from common.logging_utils import get_logger
from config.deps import get_pg_db
from dao import busi_analysis_run_dao, busi_map_publish_dao
from service.geoserver_publisher_service import GeoserverWmsPublisher, NAME_PREFIX_SATELLITE

logger = get_logger("busi_platform_task_cleanup")


class BusiPlatformTaskCleanupError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def delete_platform_task(
    platform_task_id: str | int,
    *,
    force: bool = False,
    publisher: GeoserverWmsPublisher | None = None,
) -> dict[str, Any]:
    try:
        tid = int(str(platform_task_id).strip())
    except (TypeError, ValueError) as exc:
        raise BusiPlatformTaskCleanupError("PARAM_INVALID", "platform_task_id 非法。") from exc

    try:
        pg = get_pg_db()
    except Exception as exc:
        raise BusiPlatformTaskCleanupError("STORAGE_UNAVAILABLE", "持久化存储未配置或不可用。") from exc

    runs = busi_analysis_run_dao.list_by_platform_task_id(pg, tid)
    if (not force) and any(str(r.get("status") or "").strip().lower() == "running" for r in runs):
        raise BusiPlatformTaskCleanupError("CONFLICT", "运行中的任务不可删除，请等待完成或失败后再试。")

    pub = publisher or GeoserverWmsPublisher()
    deleted_run_ids: list[str] = []
    map_rows_deleted = 0
    geoserver_traces: list[dict[str, Any]] = []

    for row in runs:
        run_id_raw = row.get("run_id")
        try:
            run_id = int(run_id_raw)
        except (TypeError, ValueError):
            logger.warning("[BUSI_CLEANUP] skip invalid run_id platform_task_id=%s raw=%s", tid, run_id_raw)
            continue

        algo = str(row.get("algorithm_type") or "").strip().lower()
        # 当前 busi WMS 卫星主路径用 rx_；其它类型 best-effort 同前缀（RGB 主清理由 Java 调 /runs）
        name_prefix = NAME_PREFIX_SATELLITE
        try:
            gs = pub.unpublish_run(run_id, name_prefix=name_prefix)
            geoserver_traces.append({"runId": str(run_id), "algorithmType": algo, "geoserver": gs})
        except Exception as exc:
            logger.warning(
                "[BUSI_CLEANUP] geoserver unpublish failed platform_task_id=%s run_id=%s: %s",
                tid,
                run_id,
                exc,
            )
            geoserver_traces.append({"runId": str(run_id), "algorithmType": algo, "error": str(exc)})

        try:
            map_rows_deleted += int(busi_map_publish_dao.delete_by_run_id(pg, run_id) or 0)
        except Exception as exc:
            logger.warning(
                "[BUSI_CLEANUP] delete busi_map_publish failed platform_task_id=%s run_id=%s: %s",
                tid,
                run_id,
                exc,
            )

        try:
            if busi_analysis_run_dao.delete_by_id(pg, run_id):
                deleted_run_ids.append(str(run_id))
        except Exception as exc:
            logger.warning(
                "[BUSI_CLEANUP] delete busi_analysis_run failed platform_task_id=%s run_id=%s: %s",
                tid,
                run_id,
                exc,
            )

    return {
        "platformTaskId": str(tid),
        "deletedRunIds": deleted_run_ids,
        "mapPublishRowsDeleted": map_rows_deleted,
        "geoserver": geoserver_traces,
        "runCount": len(runs),
    }
