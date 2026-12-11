"""
卫星运行产物 DAO — public.alg_run_output。

当前会话层仍为 async SQLAlchemy（与既有 satellite persistence 一致；
未并入 RGB 同步 get_pg_db）。SQL / 参数组装集中于此，由 service 直连调用。
"""
from __future__ import annotations

import json
from typing import Any

import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession

INSERT_ONE_SQL = """
    INSERT INTO public.alg_run_output (
        output_id, run_id, storage_role,
        file_path_abs, file_path_rel, cog_path_abs,
        mime_type, size_bytes, checksum_sha256,
        is_primary, georeference, file_meta
    ) VALUES (
        :output_id, :run_id, :storage_role,
        :file_path_abs, :file_path_rel, :cog_path_abs,
        :mime_type, :size_bytes, :checksum_sha256,
        :is_primary, CAST(:georeference AS jsonb), CAST(:file_meta AS jsonb)
    )
"""

SELECT_BY_RUN_ID_SQL = """
    SELECT *
    FROM public.alg_run_output
    WHERE run_id = :run_id
    ORDER BY is_primary DESC, created_time ASC
"""


def _json(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)


def get_insert_one_params(*, run_id: int, item: dict[str, Any]) -> dict[str, Any]:
    return {
        "output_id": int(item["output_id"]),
        "run_id": run_id,
        "storage_role": str(item["storage_role"]),
        "file_path_abs": str(item["file_path_abs"]),
        "file_path_rel": item.get("file_path_rel"),
        "cog_path_abs": item.get("cog_path_abs"),
        "mime_type": item.get("mime_type") or "image/tiff",
        "size_bytes": item.get("size_bytes"),
        "checksum_sha256": item.get("checksum_sha256"),
        "is_primary": bool(item.get("is_primary", False)),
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
