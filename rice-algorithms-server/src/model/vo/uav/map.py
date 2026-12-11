"""Pydantic schemas for UAV map publish / WMS APIs."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

_RUN_ID_OPENAPI = {
    'type': 'string',
    'pattern': r'^\d+$',
    'example': '18446744073709551617',
    'description': '雪花 ID（JSON 必须用 string）',
}


class UavMapServiceItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    publish_id: str = Field(..., alias='publishId', json_schema_extra=_RUN_ID_OPENAPI)
    run_id: str = Field(..., alias='runId', json_schema_extra=_RUN_ID_OPENAPI)
    primary_output_id: str = Field(..., alias='primaryOutputId', json_schema_extra=_RUN_ID_OPENAPI)
    layer_kind: str = Field('prescription_map', alias='layerKind')
    workspace: str = ''
    layer_name: str = Field('', alias='layerName')
    wms_url: str = Field('', alias='wmsUrl')
    wms_getmap_layers: str = Field('', alias='wmsGetmapLayers')
    legend_snapshot: dict[str, Any] = Field(default_factory=dict, alias='legendSnapshot')
    lat_lon_bbox: list[float] = Field(default_factory=list, alias='latLonBbox')
    other_params: dict[str, Any] = Field(default_factory=dict, alias='otherParams')
    is_published: bool = Field(False, alias='isPublished')
    created_time: datetime | None = Field(None, alias='createdTime')
    updated_time: datetime | None = Field(None, alias='updatedTime')


def row_to_uav_map_service(row: dict[str, Any]) -> UavMapServiceItem:
    geoserver = row.get('geoserver') or {}
    legend = row.get('legend_snapshot') or geoserver.get('legend_snapshot') or {}
    return UavMapServiceItem(
        publishId=str(row['publish_id']),
        runId=str(row['run_id']),
        primaryOutputId=str(row['primary_output_id']),
        layerKind=str(row.get('layer_kind') or 'prescription_map'),
        workspace=str(geoserver.get('workspace') or ''),
        layerName=str(geoserver.get('layer_name') or ''),
        wmsUrl=str(geoserver.get('wms_url') or ''),
        wmsGetmapLayers=str(geoserver.get('wms_getmap_layers') or ''),
        legendSnapshot=legend if isinstance(legend, dict) else {},
        latLonBbox=list(geoserver.get('lat_lon_bbox') or []),
        otherParams=geoserver.get('other_params') or {},
        isPublished=bool(row.get('is_published')),
        createdTime=row.get('created_time'),
        updatedTime=row.get('updated_time'),
    )
