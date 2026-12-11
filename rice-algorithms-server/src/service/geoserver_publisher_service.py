"""GeoServer WMS 发布编排（全站唯一业务入口）。

算法域只应::

    from service.geoserver_publisher_service import (
        GeoserverWmsPublisher,
        NAME_PREFIX_SATELLITE,
        NAME_PREFIX_UAV,
        NAME_PREFIX_RGB,
    )

禁止 service 层直接 ``GeoServerClient().publish_* / unpublish*``。
探测 / workspace 启动等基础设施仍可走 ``client.geoserver_client``。
"""
from __future__ import annotations

import os
from typing import Any

from client.geoserver_client import GeoServerClient
from model.geoserver_params import WmsPublishRequest, WmsPublishResult

# 各域 coverage/style 名前缀（全站唯一来源；调用方禁止再写字面量或本地别名）
NAME_PREFIX_SATELLITE = "rx"
NAME_PREFIX_RGB = "rgb_rx"
NAME_PREFIX_UAV = str(os.getenv("UAV_WMS_NAME_PREFIX", "uav_rx")).strip() or "uav_rx"


class GeoserverWmsPublisher:
    """薄门面：统一 publish / unpublish，底层委托 GeoServerClient。"""

    def __init__(self, client: GeoServerClient | None = None) -> None:
        self._client = client or GeoServerClient()

    def publish(self, request: WmsPublishRequest) -> WmsPublishResult:
        payload = self._client.publish_raster(request)
        return WmsPublishResult(
            geoserver=payload.get("geoserver") or {},
            publish_state=payload.get("publish_state") or {},
        )

    def unpublish(self, *, publish_id: str, name_prefix: str = NAME_PREFIX_SATELLITE) -> dict[str, Any]:
        return self._client.unpublish(publish_id=publish_id, name_prefix=name_prefix)

    def unpublish_run(
        self,
        run_id: int | str,
        *,
        name_prefix: str = NAME_PREFIX_SATELLITE,
    ) -> dict[str, Any]:
        """按 run_id 卸载图层；``name_prefix`` 使用本模块 NAME_PREFIX_* 常量。"""
        result = self.unpublish(publish_id=str(run_id), name_prefix=name_prefix)
        return {
            "run_id": str(run_id),
            "publish_id": str(run_id),
            "store_name": result.get("store_name"),
            "style_name": result.get("style_name"),
            "trace": result.get("trace") or [],
        }
