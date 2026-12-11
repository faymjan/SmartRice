"""卫星处方相关 HTTP 路由（只读下载；真算仅消息化 busi）。"""
from __future__ import annotations

import logging
import os
from typing import Any

from fastapi import HTTPException
from fastapi.responses import FileResponse

from config.satellite_config import get_tmp_root
from service.satellite_tags import INTERNAL_TAG

__all__ = ["register_rx_routes"]

_logger = logging.getLogger(__name__)


def register_rx_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    """注册处方只读下载；不再注册 gen-rx 触发路由。"""
    deps = deps or {}
    internal_tag = str(deps.get("internal_tag") or INTERNAL_TAG)

    @app.get(
        "/api/rx-download/{filename}",
        tags=[internal_tag],
        summary="按文件名下载临时结果",
        description="按临时目录文件名下载结果。",
    )
    async def api_rx_download(filename: str):
        tmp_root_str = str(get_tmp_root())
        safe_name = os.path.basename(str(filename or "").strip())
        if not safe_name or safe_name != filename or any(x in safe_name for x in ("..", "/", "\\", ":")):
            raise HTTPException(status_code=400, detail="invalid filename")
        target = os.path.realpath(os.path.join(tmp_root_str, safe_name))
        base = os.path.realpath(tmp_root_str)
        if not target.startswith(base + os.sep):
            raise HTTPException(status_code=403, detail="path traversal blocked")
        if not os.path.isfile(target):
            raise HTTPException(status_code=404, detail="file not found")
        return FileResponse(target, filename=safe_name)
