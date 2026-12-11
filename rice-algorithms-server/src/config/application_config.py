"""
统一应用配置入口（组合根 ApplicationConfig 的进程单例）。

用法::

    from config.application_config import (
        ensure_application_config_loaded,
        get_application_config,
    )

    ensure_application_config_loaded()   # 进程入口尽早调用
    cfg = get_application_config()
    cfg.server.port
    cfg.spring.datasource.host
    cfg.redis_url()                      # 便捷派生
    cfg.cultivation.weather_provider     # 业务域
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from config.application_loader import load_application_config_from_disk
from config.application_settings import ApplicationConfig

_config: Optional[ApplicationConfig] = None


def ensure_application_config_loaded(
    server_root: Path | None = None,
) -> ApplicationConfig:
    """加载（或返回已加载的）ApplicationConfig；进程入口应尽早调用。"""
    global _config
    if _config is not None:
        return _config
    _config = load_application_config_from_disk(server_root)
    return _config


def get_application_config() -> ApplicationConfig:
    """获取组合根配置；尚未加载时自动从默认路径加载。"""
    global _config
    if _config is None:
        return ensure_application_config_loaded()
    return _config


def reset_application_config_for_tests() -> None:
    """仅测试：清空单例。"""
    global _config
    _config = None


def bind_application_config_for_tests(config: ApplicationConfig) -> ApplicationConfig:
    """仅测试：注入自定义 ApplicationConfig。"""
    global _config
    _config = config
    return _config


# 短别名已移除：统一使用 get_application_config


__all__ = [
    "ApplicationConfig",
    "bind_application_config_for_tests",
    "ensure_application_config_loaded",
    "get_application_config",
    "reset_application_config_for_tests",
]
