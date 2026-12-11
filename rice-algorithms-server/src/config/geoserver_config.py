"""GeoServer 配置：直接取自 ApplicationConfig.spring.geoserver，不再维护平行类型。"""
from __future__ import annotations

from config.application_settings import GeoServerSettings

# 历史调用方别名
GeoServerConfig = GeoServerSettings


def load_geoserver_config() -> GeoServerSettings:
    from config.application_config import get_application_config

    return get_application_config().geoserver
