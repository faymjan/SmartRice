"""GeoServer WMS 发布参数 / 图例模型 / 资源命名（算法无关）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LegendZone:
    id: int
    name: str
    color: str
    label: str = ""


@dataclass(frozen=True)
class LegendStyleSpec:
    """Algorithm-neutral legend description for SLD generation."""

    kind: str
    style_name: str
    zones: tuple[LegendZone, ...] = ()
    thresholds: dict[str, float] | None = None
    nodata: float = -9999.0
    base_product_kg_mu: float | None = None

    def legend_snapshot(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"kind": self.kind, "style_name": self.style_name}
        if self.thresholds:
            payload["thresholds"] = dict(self.thresholds)
        if self.base_product_kg_mu is not None:
            payload["base_product_kg_mu"] = self.base_product_kg_mu
        payload["zones"] = [
            {"id": z.id, "name": z.name, "label": z.label, "color": z.color} for z in self.zones
        ]
        return payload


@dataclass(frozen=True)
class WmsPublishRequest:
    publish_id: str
    file_path: str
    legend: LegendStyleSpec
    name_prefix: str = "layer"
    layer_title: str | None = None


@dataclass
class WmsPublishResult:
    geoserver: dict[str, Any] = field(default_factory=dict)
    publish_state: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WmsResourceNames:
    store_name: str
    layer_name: str
    style_name: str
    layer_qualified: str


def build_wms_names(
    publish_id: str,
    *,
    prefix: str,
    workspace: str,
) -> WmsResourceNames:
    pid = str(publish_id).strip()
    store_name = f"{prefix}_store_{pid}"
    layer_name = f"{prefix}_{pid}"
    style_name = f"{prefix}_style_{pid}"
    return WmsResourceNames(
        store_name=store_name,
        layer_name=layer_name,
        style_name=style_name,
        layer_qualified=f"{workspace}:{layer_name}",
    )
