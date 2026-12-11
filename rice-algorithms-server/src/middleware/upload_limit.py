"""ASGI middleware: enforce cumulative upload byte limit (chunked-safe)."""
from __future__ import annotations

import json
import os

from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send


class AsgiLimitUploadSize:
    def __init__(self, app: ASGIApp, max_upload_bytes: int | None = None):
        self.app = app
        self.max_upload_bytes = int(max_upload_bytes) if max_upload_bytes is not None else -1

    def _get_limit(self) -> int:
        try:
            if self.max_upload_bytes is not None and self.max_upload_bytes > 0:
                return int(self.max_upload_bytes)
            from config.application_config import get_application_config

            return int(get_application_config().max_upload_bytes)
        except Exception:
            return int(self.max_upload_bytes) if self.max_upload_bytes is not None else -1

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope.get('type') != 'http':
            await self.app(scope, receive, send)
            return

        limit = self._get_limit()
        if limit <= 0:
            await self.app(scope, receive, send)
            return

        total_bytes = 0
        limit_exceeded = False

        async def receive_wrapper() -> dict:
            nonlocal total_bytes, limit_exceeded
            message = await receive()
            if message.get('type') == 'http.request':
                body = message.get('body', b'') or b''
                if not limit_exceeded:
                    total_bytes += len(body)
                    if total_bytes > limit:
                        limit_exceeded = True
                        return {'type': 'http.request', 'body': b'', 'more_body': False}
                else:
                    return {'type': 'http.request', 'body': b'', 'more_body': False}
            return message

        async def send_wrapper(message: dict):
            if limit_exceeded and message.get('type') == 'http.response.start':
                message['status'] = 413
                message['headers'] = [[b'content-type', b'application/json; charset=utf-8']]
            elif limit_exceeded and message.get('type') == 'http.response.body':
                err_body = json.dumps(
                    {
                        'code': 'PAYLOAD_TOO_LARGE',
                        'message': f'上传文件实际传输超限，最大允许 {limit / (1024 * 1024):.0f} MB',
                    },
                    ensure_ascii=False,
                ).encode('utf-8')
                message['body'] = err_body
                message['more_body'] = False
            await send(message)

        await self.app(scope, receive_wrapper, send_wrapper)


def register_upload_limit_middleware(app: FastAPI) -> None:
    from config.application_config import get_application_config

    try:
        default_bytes = int(get_application_config().max_upload_bytes)
    except Exception:
        default_bytes = 1024 * 1024 * 1024
    app.add_middleware(AsgiLimitUploadSize, max_upload_bytes=default_bytes)
