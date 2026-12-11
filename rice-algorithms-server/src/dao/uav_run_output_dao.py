"""
UAV 运行产物 DAO — public.alg_uav_run_output。

会话层为 async SQLAlchemy（与既有 UAV persistence 一致；
未并入 RGB 同步 get_pg_db）。SQL / 参数组装集中于此，由 service 直连调用。
"""
from __future__ import annotations

import json
from typing import Any

import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession

from model.vo.uav.runs import assert_storage_role

INSERT_ONE_SQL = """
    INSERT INTO public.alg_uav_run_output (
        output_id, run_id, storage_role,
        file_path_abs, file_path_rel, cog_path_abs,
        mime_type, size_bytes, checksum_sha256,
        is_primary, wms_eligible,
        georeference, file_meta
    ) VALUES (
        :output_id, :run_id, :storage_role,
        :file_path_abs, :file_path_rel, :cog_path_abs,
        :mime_type, :size_bytes, :checksum_sha256,
        :is_primary, :wms_eligible,
        CAST(:georeference AS jsonb), CAST(:file_meta AS jsonb)
    )
"""

SELECT_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.alg_uav_run_output
    WHERE run_id = :run_id
    ORDER BY is_primary DESC, wms_eligible DESC, created_time ASC
"""

SELECT_PRIMARY_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.alg_uav_run_output
    WHERE run_id = :run_id AND is_primary = TRUE
    ORDER BY created_time ASC
    LIMIT 1
"""

SELECT_WMS_ELIGIBLE_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.alg_uav_run_output
    WHERE run_id = :run_id AND wms_eligible = TRUE
    ORDER BY is_primary DESC, created_time ASC
"""

DELETE_BY_RUN_ID_SQL = "DELETE FROM public.alg_uav_run_output WHERE run_id = :run_id"


def _json(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


def get_insert_one_params(*, run_id: int, item: dict[str, Any]) -> dict[str, Any]:
    role = str(item["storage_role"])
    assert_storage_role(role)
    return {
        "output_id": int(item["output_id"]),
        "run_id": run_id,
        "storage_role": role,
        "file_path_abs": str(item["file_path_abs"]),
        "file_path_rel": item.get("file_path_rel"),
        "cog_path_abs": item.get("cog_path_abs"),
        "mime_type": item.get("mime_type") or "image/tiff",
        "size_bytes": item.get("size_bytes"),
        "checksum_sha256": item.get("checksum_sha256"),
        "is_primary": bool(item.get("is_primary", False)),
        "wms_eligible": bool(item.get("wms_eligible", False)),
        "georeference": _json(item.get("georeference") or {}),
        "file_meta": _json(item.get("file_meta") or {}),
    }


async def insert_outputs(
    session: AsyncSession,
    *,
    run_id: int,
    outputs: list[dict[str, Any]],
) -> None:
    if not outputs:
        return
    for item in outputs:
        await session.execute(
            sqlalchemy.text(INSERT_ONE_SQL),
            get_insert_one_params(run_id=run_id, item=item),
        )


async def list_by_run_id(session: AsyncSession, *, run_id: int) -> list[dict[str, Any]]:
    rows = (
        await session.execute(sqlalchemy.text(SELECT_BY_RUN_ID_SQL), {"run_id": run_id})
    ).mappings().all()
    return [dict(r) for r in rows]


async def get_primary_by_run_id(session: AsyncSession, *, run_id: int) -> dict[str, Any] | None:
    row = (
        await session.execute(sqlalchemy.text(SELECT_PRIMARY_BY_RUN_ID_SQL), {"run_id": run_id})
    ).mappings().first()
    return dict(row) if row else None


async def list_wms_eligible_by_run_id(
    session: AsyncSession,
    *,
    run_id: int,
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            sqlalchemy.text(SELECT_WMS_ELIGIBLE_BY_RUN_ID_SQL),
            {"run_id": run_id},
        )
    ).mappings().all()
    return [dict(r) for r in rows]


async def delete_by_run_id(session: AsyncSession, *, run_id: int) -> int:
    result = await session.execute(sqlalchemy.text(DELETE_BY_RUN_ID_SQL), {"run_id": run_id})
    return int(result.rowcount or 0)
