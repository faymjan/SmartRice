"""RGB 产物登记 — 写入 public.busi_analysis_run.outputs_index（JSONB 数组）。

不再写入旧 run_output 行表（其 FK 指向旧 analysis_run，与 busi 主写冲突）。
对外 API 保持不变，供 rgb_wms_publish_service 调用。
"""
from __future__ import annotations

import json
from typing import Any, Optional

from config.deps import PgDBConfig

SELECT_OUTPUTS_SQL = """
    SELECT outputs_index
    FROM public.busi_analysis_run
    WHERE run_id = %s AND algorithm_type = 'rgb'
"""

UPDATE_OUTPUTS_SQL = """
    UPDATE public.busi_analysis_run
    SET outputs_index = %s::jsonb,
        updated_time = NOW()
    WHERE run_id = %s AND algorithm_type = 'rgb'
"""


def _as_list(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    if isinstance(value, (bytes, str)):
        try:
            obj = json.loads(value)
        except Exception:
            return []
        if isinstance(obj, list):
            return [x for x in obj if isinstance(x, dict)]
    return []


def _load_outputs(pg: PgDBConfig, run_id: int) -> list[dict[str, Any]]:
    row = pg.query_one(SELECT_OUTPUTS_SQL, (int(run_id),))
    if row is None:
        return []
    return _as_list(row[0] if not isinstance(row, dict) else row.get("outputs_index"))


def _save_outputs(pg: PgDBConfig, run_id: int, items: list[dict[str, Any]]) -> None:
    pg.execute(UPDATE_OUTPUTS_SQL, (json.dumps(items, ensure_ascii=False), int(run_id)))


def _normalize_item(run_id: int, item: dict[str, Any]) -> dict[str, Any]:
    out = dict(item)
    out["run_id"] = int(run_id)
    out["output_id"] = int(item["output_id"])
    out["storage_role"] = str(item["storage_role"])
    out["file_path_abs"] = str(item["file_path_abs"])
    out["file_path_rel"] = item.get("file_path_rel")
    out["cog_path_abs"] = item.get("cog_path_abs")
    out["mime_type"] = item.get("mime_type") or "image/tiff"
    out["size_bytes"] = item.get("size_bytes")
    out["checksum_sha256"] = item.get("checksum_sha256")
    out["is_primary"] = bool(item.get("is_primary", False))
    out["wms_eligible"] = bool(item.get("wms_eligible", False))
    out["georeference"] = item.get("georeference") or {}
    out["file_meta"] = item.get("file_meta") or {}
    return out


def insert_one(pg: PgDBConfig, *, run_id: int, item: dict[str, Any]) -> None:
    rid = int(run_id)
    items = _load_outputs(pg, rid)
    normalized = _normalize_item(rid, item)
    role = normalized["storage_role"]
    oid = normalized["output_id"]
    replaced = False
    for i, old in enumerate(items):
        if str(old.get("storage_role")) == role or int(old.get("output_id") or 0) == oid:
            items[i] = normalized
            replaced = True
            break
    if not replaced:
        items.append(normalized)
    _save_outputs(pg, rid, items)


def list_by_run_id(pg: PgDBConfig, *, run_id: int) -> list[dict[str, Any]]:
    items = _load_outputs(pg, int(run_id))
    items.sort(
        key=lambda x: (
            0 if x.get("is_primary") else 1,
            0 if x.get("wms_eligible") else 1,
            str(x.get("storage_role") or ""),
        )
    )
    return items


def get_primary_for_wms(pg: PgDBConfig, *, run_id: int) -> Optional[dict[str, Any]]:
    items = list_by_run_id(pg, run_id=run_id)
    for it in items:
        if it.get("is_primary") and it.get("storage_role") == "prescription_map":
            return it
    for it in items:
        if it.get("storage_role") == "prescription_map":
            return it
    for it in items:
        if it.get("is_primary"):
            return it
    return items[0] if items else None


def get_by_run_and_role(
    pg: PgDBConfig,
    *,
    run_id: int,
    storage_role: str,
) -> Optional[dict[str, Any]]:
    role = str(storage_role)
    for it in _load_outputs(pg, int(run_id)):
        if str(it.get("storage_role")) == role:
            return it
    return None


def delete_by_run_id(pg: PgDBConfig, *, run_id: int) -> int:
    before = _load_outputs(pg, int(run_id))
    _save_outputs(pg, int(run_id), [])
    return len(before)
