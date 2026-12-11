"""Local-runtime governance fixture: deliberately reports a rejected identity."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        payload: dict[str, object]
        mode = sys.argv[2] if len(sys.argv) > 2 else "canonical"
        if mode == "backend" and self.path == "/health/identity":
            source_dirty = len(sys.argv) > 4 and sys.argv[4].lower() == "true"
            payload = {
                "code": 503 if source_dirty else 200,
                "data": {
                    "ok": not source_dirty,
                    "serviceId": "smart-rice-backend",
                    "sourceCommit": sys.argv[3],
                    "sourceWorktreeDirty": source_dirty,
                },
                "msg": "source dirty" if source_dirty else "ok",
            }
        elif mode == "backend" and self.path == "/health/ready":
            payload = {"code": 200, "data": {"ok": True, "status": "READY"}, "msg": "ok"}
        elif self.path == "/api/health":
            payload = {"code": 200, "data": {"ok": True}, "msg": "ok"}
        elif self.path == "/api/version":
            payload = {
                "code": 200,
                "data": {
                    "id": "cultivation_algorithm",
                    "source_repo": "https://github.com/faymjan/rice-algorithms",
                    "source_commit": "0" * 40,
                    "source_worktree_dirty": False,
                    "entrypoint": "cultivation_algorithm/main.py",
                    "process_cwd": os.getcwd(),
                    "process_id": os.getpid(),
                },
                "msg": "ok",
            }
        elif self.path == "/api/manifest":
            payload = {
                "code": 200,
                "data": {
                    "id": "cultivation_algorithm",
                    "algorithm_key": "cultivation",
                    "manifest_contract_sha256": "0" * 64,
                },
                "msg": "ok",
            }
        else:
            payload = {"code": 404, "data": None, "msg": "not found"}
        body = json.dumps(payload).encode("utf-8")
        self.send_response(payload["code"])
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format: str, *args: object) -> None:
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
