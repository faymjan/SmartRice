"""Static UI pages and favicon routes（下载见 download_api）。"""
from __future__ import annotations

import os
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from api.satellite._response import fail
from service.satellite_algorithm_service import (
    resolve_favicon_path,
    resolve_ui_page,
)


def register_pages_routes(app: Any, deps: dict[str, Any]) -> None:
    internal_tag = deps["internal_tag"]
    base_dir = deps["base_dir"]

    @app.get(
        "/.well-known/appspecific/com.chrome.devtools.json",
        tags=[internal_tag],
        summary="DevTools 探测占位接口",
        description="浏览器开发工具探测用占位接口，返回空 JSON 以减少 404 噪音。",
    )
    async def chrome_devtools_well_known():
        return JSONResponse({})

    @app.get(
        "/",
        tags=[internal_tag],
        summary="访问前端首页",
        description="返回系统首页 HTML。",
    )
    async def index(request: Request):
        tpl_path, searched = resolve_ui_page(base_dir, "index.html")
        try:
            if tpl_path and os.path.isfile(tpl_path):
                with open(tpl_path, "r", encoding="utf-8") as f:
                    html = f.read()
                return HTMLResponse(html)
            searched_text = "<br>".join(searched) if searched else "(无)"
            return HTMLResponse(
                f"<h1>系统启动成功</h1><p>未找到首页文件 index.html。<br>已尝试路径:<br>{searched_text}</p>"
            )
        except Exception as e:
            return fail(500, "INTERNAL_ERROR", f"页面加载失败: {e}")

    @app.get(
        "/dual-channel",
        tags=[internal_tag],
        summary="访问双通道页面",
        description="兼容双通道页面入口，当前复用首页页面。",
    )
    async def dual_channel_page(request: Request):
        return await index(request)

    @app.get(
        "/favicon.ico",
        tags=[internal_tag],
        summary="获取站点图标",
        description="返回站点 favicon，避免浏览器请求 404。",
    )
    async def favicon():
        icon_path = resolve_favicon_path(base_dir)
        if icon_path:
            return FileResponse(icon_path)
        raise HTTPException(status_code=404, detail="图标不存在")
