"""进程配置加载入口：委托 config.application_config。"""
from __future__ import annotations

from pathlib import Path

from config.application_config import (
    ApplicationConfig,
    ensure_application_config_loaded as _ensure_config,
    get_application_config,
)


def ensure_application_config_loaded(server_root: Path | None = None) -> Path | None:
    """加载 YAML → ApplicationConfig（幂等）；返回配置文件路径。"""
    return _ensure_config(server_root).config_path


def load_application_config(server_root: Path | None = None) -> Path | None:
    """与 ensure_application_config_loaded 相同（worker / CLI 入口）。"""
    return ensure_application_config_loaded(server_root)


__all__ = [
    "ApplicationConfig",
    "ensure_application_config_loaded",
    "get_application_config",
    "load_application_config",
]
