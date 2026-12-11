"""CLI：启动统一 main（卫星路由已由 main include）。"""
from __future__ import annotations

import os
import threading
import webbrowser

from settings import HOST, PORT


def main() -> None:
    import uvicorn

    host = os.environ.get("SMART_HOST", HOST)
    port = int(os.environ.get("SMART_PORT", str(PORT)))

    open_host = host
    if str(open_host).strip() in {"0.0.0.0", "::", ""}:
        open_host = "127.0.0.1"

    log_level = os.environ.get("LOG_LEVEL", "INFO").strip().lower() or "info"
    auto_open_browser = str(os.environ.get("SMART_AUTO_OPEN_BROWSER", "0")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    if auto_open_browser:

        def open_browser():
            import time as _time

            _time.sleep(1.5)
            webbrowser.open(f"http://{open_host}:{port}/")

        threading.Thread(target=open_browser, daemon=True).start()

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=False,
        log_level=log_level,
    )


if __name__ == "__main__":
    main()
