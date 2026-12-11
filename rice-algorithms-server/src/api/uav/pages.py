"""Static UI pages, favicon, style.css, legacy /resources/* and /download/* routes."""
from __future__ import annotations

from api.uav.response import fail, ok

import os
from typing import Any, Callable

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

from config.uav_config import BASE_DIR, INDEX_HTML_PATH, OUTPUT_BASE
from service import uav_algorithm_service as uav_svc


def _is_under_base(abs_path: str, base: str) -> bool:
    ap = os.path.realpath(os.path.abspath(abs_path))
    bb = os.path.realpath(os.path.abspath(base))
    try:
        return os.path.commonpath([ap, bb]) == bb
    except ValueError:
        return False


def register_pages_routes(app: Any, deps: dict[str, Any] | None = None) -> None:
    d = deps or {}
    base_dir_getter: Callable[[], str] = d.get(
        'base_dir_getter',
        lambda: str(d.get('base_dir') or BASE_DIR),
    )
    index_html_getter: Callable[[], str] = d.get(
        'index_html_path_getter',
        lambda: str(d.get('index_html_path') or INDEX_HTML_PATH),
    )
    output_base_getter: Callable[[], str] = d.get(
        'output_base_getter',
        lambda: str(d.get('output_base') or OUTPUT_BASE),
    )
    @app.get('/')
    async def index(request: Request):
        tpl_path = index_html_getter()
        try:
            if os.path.isfile(tpl_path):
                with open(tpl_path, 'r', encoding='utf-8') as f:
                    html = f.read()
                return HTMLResponse(html)
            return HTMLResponse(
                f'<h1>系统启动成功</h1><p>请在资源目录下创建 assets/pages/index.html。'
                f'<br>当前查找路径: {tpl_path}</p>'
            )
        except Exception as exc:
            return fail(500, 'INTERNAL_ERROR', f'页面加载失败: {exc}')

    @app.get('/resources/icon/rice.png')
    async def legacy_icon_compat():
        """Legacy /resources/icon/rice.png compat (B4)."""
        icon_path = uav_svc.resolve_uav_icon_path(base_dir_getter())
        if not icon_path:
            raise HTTPException(status_code=404, detail='图标不存在')
        return FileResponse(icon_path, media_type='image/png')

    @app.get('/resources/{resource_path:path}')
    async def resources_compat(resource_path: str):
        """Legacy /resources/{path} compat for demo assets (icon, input samples, outputs)."""
        resources_dir = base_dir_getter()
        resources_base = os.path.realpath(os.path.abspath(resources_dir))
        resolved = uav_svc.resolve_uav_resource_path(resources_dir, resource_path)
        if not resolved:
            raise HTTPException(status_code=404, detail='资源不存在')
        if not _is_under_base(resolved, resources_base):
            raise HTTPException(status_code=403, detail='资源路径不合法')
        return FileResponse(resolved)

    @app.get('/download/{rel_path:path}')
    async def download(rel_path: str):
        if not rel_path:
            raise HTTPException(status_code=404, detail='请求路径为空')
        if any(x in rel_path for x in (':', '\\')):
            raise HTTPException(status_code=403, detail='请求路径非法')

        base = os.path.realpath(output_base_getter())
        target = os.path.realpath(os.path.join(base, rel_path))

        if not target.startswith(base + os.sep) and target != base:
            raise HTTPException(status_code=403, detail='请求路径越界')

        if not os.path.isfile(target):
            raise HTTPException(status_code=404, detail='文件不存在')

        return FileResponse(target)

    @app.get('/style.css')
    async def style_css_compat():
        """Legacy /style.css compat (B4)."""
        css_path = uav_svc.resolve_uav_style_css_path(base_dir_getter())
        if not css_path:
            raise HTTPException(status_code=404, detail='样式不存在')
        return FileResponse(css_path, media_type='text/css')

    @app.get('/favicon.ico')
    async def favicon():
        """Serve favicon to avoid noisy 404s from browsers."""
        ico = uav_svc.resolve_uav_favicon_path(base_dir_getter())
        if ico:
            return FileResponse(ico, media_type='image/png')
        raise HTTPException(status_code=404, detail='图标不存在')
