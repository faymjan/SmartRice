from __future__ import annotations

from pathlib import Path

SERVER_ROOT = Path(__file__).resolve().parent.parent

_DEFAULT_SRC_ROOT = (SERVER_ROOT / "src").resolve()

# 版本写死在代码；不进 application.yml
SERVICE_VERSION = "0.2.0"

VENDOR_SPECS: tuple[tuple[str, str, str], ...] = ()
SRC_VENDOR_SPECS: tuple[tuple[str, str], ...] = ()


def resolve_src_root() -> Path:
    path = _DEFAULT_SRC_ROOT
    if not path.is_dir():
        raise RuntimeError(f"src 目录不存在: {path}")
    return path


def __getattr__(name: str):
    """HOST / PORT / LOG_LEVEL 从 ApplicationConfig 读取（须先加载配置）。"""
    from config.application_config import get_application_config

    cfg = get_application_config()
    if name == "HOST":
        return cfg.server.address
    if name == "PORT":
        return int(cfg.server.port)
    if name == "LOG_LEVEL":
        return str(cfg.logging.root_level).upper()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


from bootstrap.flat_modules import (  # noqa: E402
    PRESCRIPTION_FLAT_CONFLICTS,
    RGB_WORKER_FLAT_MODULES,
    VENDOR_FLAT_CONFLICTS,
)
