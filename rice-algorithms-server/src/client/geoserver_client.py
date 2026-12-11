"""GeoServer REST client: workspace bootstrap, GeoTIFF upload, SLD styles.

SLD XML 生成（原 sld_builder）合入本模块。
"""
from __future__ import annotations

import html
import logging
import os
from typing import Any, Iterable
from urllib.parse import quote

import httpx

from config.geoserver_config import GeoServerConfig, load_geoserver_config
from model.geoserver_params import (
    LegendStyleSpec,
    LegendZone,
    WmsPublishRequest,
    WmsResourceNames,
    build_wms_names,
)

logger = logging.getLogger(__name__)

_startup_probe_cache: dict[str, Any] | None = None


# ---- SLD builder (merged) ----

def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = str(hex_color or '').strip().lstrip('#')
    if len(value) == 3:
        value = ''.join(ch * 2 for ch in value)
    if len(value) != 6:
        return 149, 165, 166
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _color_attr(hex_color: str, *, opacity: float | None = None) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    if opacity is None:
        return f'#{r:02x}{g:02x}{b:02x}'
    alpha = max(0.0, min(1.0, float(opacity)))
    return f'#{r:02x}{g:02x}{b:02x}{int(round(alpha * 255)):02x}'


def _find_zone_by_name(zones: Iterable[LegendZone], name: str) -> LegendZone | None:
    for zone in zones:
        if zone.name == name:
            return zone
    return None


def build_raster_sld(*, legend: LegendStyleSpec, layer_name: str) -> str:
    kind = str(legend.kind or '').strip().lower()
    if kind == 'zone_id':
        entries = _build_values_entries(legend)
        color_map_type = 'values'
    elif kind in {'continuous_ramp', 'ramp'}:
        entries = _build_ramp_entries(legend)
        color_map_type = 'ramp'
    else:
        entries = _build_interval_entries(legend)
        color_map_type = 'intervals'

    title = html.escape(legend.style_name)
    layer = html.escape(layer_name)
    entries_xml = '\n'.join(entries)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc"
  xmlns:xlink="http://www.w3.org/1999/xlink"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:schemaLocation="http://www.opengis.net/sld http://schemas.opengis.net/sld/1.0.0/StyledLayerDescriptor.xsd">
  <NamedLayer>
    <Name>{layer}</Name>
    <UserStyle>
      <Title>{title}</Title>
      <FeatureTypeStyle>
        <Rule>
          <RasterSymbolizer>
            <Opacity>1.0</Opacity>
            <ColorMap type="{color_map_type}">
{entries_xml}
            </ColorMap>
          </RasterSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
"""


def _format_quantity(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return str(value)


def _build_interval_entries(legend: LegendStyleSpec) -> list[str]:
    thresholds = legend.thresholds or {}
    if legend.zones and all(f'zone_{i}_max' in thresholds for i in range(len(legend.zones) - 1)) and len(legend.zones) > 1:
        entries = [f'              <ColorMapEntry color="#000000" quantity="{_format_quantity(legend.nodata)}" opacity="0"/>',
                   '              <ColorMapEntry color="#000000" quantity="0" opacity="0"/>']
        for i, zone in enumerate(legend.zones):
            upper = thresholds.get(f'zone_{i}_max', 99999.0)
            entries.append(f'              <ColorMapEntry color="{_color_attr(zone.color)}" quantity="{_format_quantity(upper)}"/>')
        return entries
    low_max = float(thresholds.get('low_max', 9.5))
    normal_max = float(thresholds.get('normal_max', 14.5))
    zones = list(legend.zones)
    low_zone = _find_zone_by_name(zones, 'low') or (zones[0] if zones else None)
    normal_zone = _find_zone_by_name(zones, 'normal') or (zones[1] if len(zones) > 1 else low_zone)
    high_zone = _find_zone_by_name(zones, 'high') or (zones[-1] if zones else None)

    low_color = _color_attr(low_zone.color if low_zone else '#2ecc71')
    normal_color = _color_attr(normal_zone.color if normal_zone else '#f1c40f')
    high_color = _color_attr(high_zone.color if high_zone else '#e74c3c')
    transparent = _color_attr('#000000', opacity=0.0)
    nodata = float(legend.nodata)
    nodata_text = _format_quantity(nodata)

    return [
        f'              <ColorMapEntry color="{transparent}" quantity="{nodata_text}" opacity="0"/>',
        '              <ColorMapEntry color="#00000000" quantity="0" opacity="0"/>',
        f'              <ColorMapEntry color="{low_color}" quantity="{_format_quantity(low_max)}"/>',
        f'              <ColorMapEntry color="{normal_color}" quantity="{_format_quantity(normal_max)}"/>',
        f'              <ColorMapEntry color="{high_color}" quantity="99999"/>',
    ]


def _build_values_entries(legend: LegendStyleSpec) -> list[str]:
    entries: list[str] = []
    transparent = _color_attr('#000000', opacity=0.0)
    nodata = float(legend.nodata)
    nodata_text = _format_quantity(nodata)
    entries.append(f'              <ColorMapEntry color="{transparent}" quantity="{nodata_text}" opacity="0"/>')
    zone_ids = {int(zone.id) for zone in legend.zones}
    # 仅当 0 不是有效分区时，才把 0 当成田外透明（聚类标签常从 0 起）
    if 0 not in zone_ids:
        entries.append('              <ColorMapEntry color="#00000000" quantity="0" opacity="0"/>')
    for zone in legend.zones:
        color = _color_attr(zone.color)
        entries.append(f'              <ColorMapEntry color="{color}" quantity="{int(zone.id)}"/>')
    return entries


def _build_ramp_entries(legend: LegendStyleSpec) -> list[str]:
    """连续色带：zones 为色标样点，quantity 由 thresholds.vmin/vmax 均分。"""
    thresholds = legend.thresholds or {}
    vmin = float(thresholds.get('vmin', 0.0))
    vmax = float(thresholds.get('vmax', 1.0))
    if not (vmax > vmin):
        vmax = vmin + 1.0
    zones = list(legend.zones)
    if not zones:
        zones = [
            LegendZone(id=1, name='low', color='#ffffcc', label='低'),
            LegendZone(id=2, name='high', color='#006837', label='高'),
        ]
    transparent = _color_attr('#000000', opacity=0.0)
    nodata = float(legend.nodata)
    nodata_text = _format_quantity(nodata)
    entries = [
        f'              <ColorMapEntry color="{transparent}" quantity="{nodata_text}" opacity="0"/>',
        '              <ColorMapEntry color="#00000000" quantity="0" opacity="0"/>',
    ]
    n = len(zones)
    for idx, zone in enumerate(zones):
        t = idx / (n - 1) if n > 1 else 0.0
        quantity = vmin + (vmax - vmin) * t
        color = _color_attr(zone.color)
        label = html.escape(str(zone.label or zone.name or ''))
        entries.append(
            f'              <ColorMapEntry color="{color}" quantity="{_format_quantity(quantity)}"'
            f' label="{label}"/>'
        )
    return entries



class GeoServerError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, detail: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class GeoServerClient:
    def __init__(self, config: GeoServerConfig | None = None) -> None:
        self._config = config or load_geoserver_config()

    @property
    def config(self) -> GeoServerConfig:
        return self._config

    def _client(self) -> httpx.Client:
        return httpx.Client(
            auth=(self._config.user, self._config.password),
            timeout=self._config.timeout_sec,
            headers={'Accept': 'application/json', 'Content-Type': 'application/json'},
        )

    def probe(self) -> dict[str, Any]:
        if not self._config.enabled:
            return {'enabled': False, 'reachable': False, 'workspace_ready': False}

        result: dict[str, Any] = {
            'enabled': True,
            'base_url': self._config.base_url,
            'workspace': self._config.workspace,
            'reachable': False,
            'workspace_ready': False,
        }
        try:
            with self._client() as client:
                resp = client.get(f'{self._config.rest_base}/about/version.json')
                result['reachable'] = resp.status_code == 200
                if resp.status_code != 200:
                    result['error'] = f'about/version HTTP {resp.status_code}'
                    return result
                result['workspace_ready'] = self._workspace_exists(client)
        except Exception as exc:
            result['error'] = str(exc)
        return result

    def ensure_workspace(self) -> dict[str, Any]:
        if not self._config.enabled:
            return {'enabled': False, 'created': False, 'workspace': self._config.workspace}

        with self._client() as client:
            if self._workspace_exists(client):
                return {
                    'enabled': True,
                    'created': False,
                    'workspace': self._config.workspace,
                    'message': 'workspace already exists',
                }
            created = self._create_workspace(client)
            return {
                'enabled': True,
                'created': created,
                'workspace': self._config.workspace,
                'message': 'workspace created' if created else 'workspace create failed',
            }

    def publish_raster(self, request: WmsPublishRequest) -> dict[str, Any]:
        """Upload GeoTIFF, publish style, bind defaultStyle."""
        if not os.path.isfile(request.file_path):
            raise GeoServerError(f'GeoTIFF not found: {request.file_path}')

        names = build_wms_names(
            request.publish_id,
            prefix=request.name_prefix,
            workspace=self._config.workspace,
        )
        trace: list[dict[str, Any]] = []
        lat_lon_bbox: list[float] | None = None

        with self._client() as client:
            self.ensure_workspace()
            if self._published_resource_ready(client, names=names, trace=trace):
                lat_lon_bbox = self._get_coverage_lat_lon_bbox(
                    client,
                    layer_name=names.layer_name,
                    trace=trace,
                )
                self._ensure_layer_enabled(client, layer_name=names.layer_name, trace=trace)
                # The raster is immutable for a publish_id, while style is a
                # separately repairable resource. Refresh/bind it without
                # deleting the complete coverage store.
                sld_body = build_raster_sld(legend=request.legend, layer_name=names.layer_name)
                self._upload_style(client, style_name=names.style_name, sld_body=sld_body, trace=trace)
                self._set_layer_default_style(
                    client,
                    layer_qualified=names.layer_qualified,
                    style_name=names.style_name,
                    trace=trace,
                )
                trace.append({'action': 'reuse_complete_publish', 'status_code': 200, 'layer': names.layer_qualified})
            else:
                self._delete_coverage_store(client, names.store_name, trace=trace)
                self._delete_style(client, names.style_name, trace=trace, best_effort=True)
                try:
                    self._upload_geotiff_file(
                        client,
                        store_name=names.store_name,
                        layer_name=names.layer_name,
                        file_path=request.file_path,
                        trace=trace,
                    )
                    resolved_layer = self._resolve_layer_name_from_store(
                        client,
                        store_name=names.store_name,
                        expected_layer=names.layer_name,
                        trace=trace,
                    )
                    resolved_layer = self._align_coverage_name(
                        client,
                        store_name=names.store_name,
                        expected_layer=names.layer_name,
                        actual_layer=resolved_layer,
                        trace=trace,
                    )
                    lat_lon_bbox = self._get_coverage_lat_lon_bbox(
                        client,
                        layer_name=resolved_layer,
                        trace=trace,
                    )
                    names = WmsResourceNames(
                        store_name=names.store_name,
                        layer_name=resolved_layer,
                        style_name=names.style_name,
                        layer_qualified=f'{self._config.workspace}:{resolved_layer}',
                    )
                    self._ensure_layer_enabled(client, layer_name=resolved_layer, trace=trace)
                    sld_body = build_raster_sld(legend=request.legend, layer_name=resolved_layer)
                    self._upload_style(client, style_name=names.style_name, sld_body=sld_body, trace=trace)
                    self._set_layer_default_style(
                        client,
                        layer_qualified=names.layer_qualified,
                        style_name=names.style_name,
                        trace=trace,
                    )
                except Exception:
                    # A partial publish must never be advertised as reusable on
                    # the next attempt. Complete previous publishes are never
                    # deleted because they return through the branch above.
                    self._delete_coverage_store(client, names.store_name, trace=trace, best_effort=True)
                    self._delete_style(client, names.style_name, trace=trace, best_effort=True)
                    raise

        return self._build_publish_payload(
            names=names,
            legend=request.legend,
            trace=trace,
            lat_lon_bbox=lat_lon_bbox,
        )

    def unpublish(self, *, publish_id: str, name_prefix: str = 'layer') -> dict[str, Any]:
        """Remove coverage store and style for a publish id (best-effort style delete)."""
        names = build_wms_names(
            publish_id,
            prefix=name_prefix,
            workspace=self._config.workspace,
        )
        trace: list[dict[str, Any]] = []
        with self._client() as client:
            self._delete_coverage_store(client, names.store_name, trace=trace, best_effort=True)
            self._delete_style(client, names.style_name, trace=trace, best_effort=True)
        return {
            'publish_id': str(publish_id),
            'store_name': names.store_name,
            'style_name': names.style_name,
            'trace': trace,
        }

    def publish_geotiff(self, *, run_id: int | str, file_path: str) -> dict[str, Any]:
        """兼容旧调用；业务层请用 ``GeoserverWmsPublisher.publish``。"""
        from service.geoserver_publisher_service import NAME_PREFIX_SATELLITE

        legend = LegendStyleSpec(
            kind='dose_threshold',
            style_name=f'rx_style_{run_id}',
            thresholds={'low_max': 9.5, 'normal_max': 14.5},
            zones=(
                LegendZone(id=1, name='low', color='#2ecc71', label='较好区'),
                LegendZone(id=2, name='normal', color='#f1c40f', label='适中区'),
                LegendZone(id=3, name='high', color='#e74c3c', label='偏弱区'),
            ),
        )
        return self.publish_raster(
            WmsPublishRequest(
                publish_id=str(run_id),
                file_path=file_path,
                legend=legend,
                name_prefix=NAME_PREFIX_SATELLITE,
                layer_title=f'Satellite RX rx_{run_id}',
            )
        )

    def unpublish_run(self, run_id: int | str) -> dict[str, Any]:
        """兼容旧调用；业务层请用 ``GeoserverWmsPublisher.unpublish_run(..., name_prefix=NAME_PREFIX_SATELLITE)``。"""
        from service.geoserver_publisher_service import NAME_PREFIX_SATELLITE

        result = self.unpublish(publish_id=str(run_id), name_prefix=NAME_PREFIX_SATELLITE)
        return {'run_id': str(run_id), 'store_name': result['store_name'], 'trace': result['trace']}

    def _build_publish_payload(
        self,
        *,
        names: WmsResourceNames,
        legend: LegendStyleSpec,
        trace: list[dict[str, Any]],
        lat_lon_bbox: list[float] | None = None,
    ) -> dict[str, Any]:
        wms_layers = names.layer_qualified
        geoserver_payload = {
            'workspace': self._config.workspace,
            'layer_name': names.layer_name,
            'coverage_store': names.store_name,
            'style_name': names.style_name,
            'style_kind': legend.kind,
            'legend_snapshot': legend.legend_snapshot(),
            'wms_url': self._config.wms_base_url,
            'wms_getmap_layers': wms_layers,
            'other_params': {
                'SERVICE': 'WMS',
                'VERSION': self._config.wms_version,
                'FORMAT': 'image/png',
                'TRANSPARENT': True,
                'LAYERS': wms_layers,
            },
        }
        if lat_lon_bbox and len(lat_lon_bbox) == 4:
            geoserver_payload['lat_lon_bbox'] = lat_lon_bbox
        return {
            'geoserver': geoserver_payload,
            'publish_state': {
                'status': 'succeeded',
                'attempt_count': 1,
                'last_error': None,
                'rest_trace': trace,
            },
        }

    def _workspace_exists(self, client: httpx.Client) -> bool:
        ws = quote(self._config.workspace, safe='')
        resp = client.get(f'{self._config.rest_base}/workspaces/{ws}.json')
        return resp.status_code == 200

    def _published_resource_ready(
        self,
        client: httpx.Client,
        *,
        names: WmsResourceNames,
        trace: list[dict[str, Any]],
    ) -> bool:
        ws = quote(self._config.workspace, safe='')
        store = quote(names.store_name, safe='')
        layer = quote(names.layer_qualified, safe='')
        checks = (
            ('existing_store', f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}.json'),
            ('existing_layer', f'{self._config.rest_base}/layers/{layer}.json'),
        )
        statuses: list[int] = []
        for action, url in checks:
            response = client.get(url)
            statuses.append(response.status_code)
            trace.append({'action': action, 'status_code': response.status_code})
        return all(status == 200 for status in statuses)

    def _create_workspace(self, client: httpx.Client) -> bool:
        resp = client.post(
            f'{self._config.rest_base}/workspaces',
            json={'workspace': {'name': self._config.workspace}},
        )
        if resp.status_code in {200, 201}:
            logger.info('GeoServer workspace created: %s', self._config.workspace)
            return True
        if resp.status_code == 409:
            return True
        raise GeoServerError(
            f'create workspace failed HTTP {resp.status_code}',
            status_code=resp.status_code,
            detail=resp.text[:500],
        )

    def _delete_coverage_store(
        self,
        client: httpx.Client,
        store_name: str,
        *,
        trace: list[dict[str, Any]],
        best_effort: bool = False,
    ) -> None:
        ws = quote(self._config.workspace, safe='')
        store = quote(store_name, safe='')
        url = f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}?recurse=true'
        resp = client.delete(url)
        trace.append({'action': 'delete_coverage_store', 'status_code': resp.status_code, 'store': store_name})
        if resp.status_code in {200, 204, 404}:
            return
        if best_effort:
            logger.warning('[GEOSERVER] delete coverage store failed store=%s status=%s', store_name, resp.status_code)
            return
        raise GeoServerError(
            f'delete coverage store failed HTTP {resp.status_code}',
            status_code=resp.status_code,
            detail=resp.text[:500],
        )

    def _delete_style(
        self,
        client: httpx.Client,
        style_name: str,
        *,
        trace: list[dict[str, Any]],
        best_effort: bool = True,
    ) -> None:
        ws = quote(self._config.workspace, safe='')
        style = quote(style_name, safe='')
        url = f'{self._config.rest_base}/workspaces/{ws}/styles/{style}?purge=true'
        resp = client.delete(url)
        trace.append({'action': 'delete_style', 'status_code': resp.status_code, 'style': style_name})
        if resp.status_code in {200, 204, 404}:
            return
        if best_effort:
            logger.warning('[GEOSERVER] delete style failed style=%s status=%s', style_name, resp.status_code)
            return
        raise GeoServerError(
            f'delete style failed HTTP {resp.status_code}',
            status_code=resp.status_code,
            detail=resp.text[:500],
        )

    def _upload_geotiff_file(
        self,
        client: httpx.Client,
        *,
        store_name: str,
        layer_name: str,
        file_path: str,
        trace: list[dict[str, Any]],
    ) -> None:
        ws = quote(self._config.workspace, safe='')
        store = quote(store_name, safe='')
        url = f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}/file.geotiff'
        with open(file_path, 'rb') as handle:
            resp = client.put(
                url,
                params={
                    'coverage': layer_name,
                    'configure': 'all',
                    'recalculate': 'nativebbox,latlonbbox',
                },
                content=handle.read(),
                headers={'Content-Type': 'image/tiff', 'Accept': 'application/json'},
            )
        trace.append(
            {
                'action': 'upload_file_geotiff',
                'status_code': resp.status_code,
                'store': store_name,
                'layer': layer_name,
                'file_path': file_path,
            }
        )
        if resp.status_code not in {200, 201}:
            logger.error(
                '[GEOSERVER] file.geotiff upload failed store=%s layer=%s status=%s body=%s',
                store_name,
                layer_name,
                resp.status_code,
                resp.text[:1000],
            )
            raise GeoServerError(
                f'upload file.geotiff failed HTTP {resp.status_code}',
                status_code=resp.status_code,
                detail=resp.text[:2000],
            )

    def _resolve_layer_name_from_store(
        self,
        client: httpx.Client,
        *,
        store_name: str,
        expected_layer: str,
        trace: list[dict[str, Any]],
    ) -> str:
        ws = quote(self._config.workspace, safe='')
        store = quote(store_name, safe='')
        url = f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}/coverages.json'
        resp = client.get(url)
        trace.append({'action': 'list_coverages', 'status_code': resp.status_code, 'store': store_name})
        if resp.status_code != 200:
            return expected_layer
        try:
            payload = resp.json().get('coverages') or {}
            coverages = payload.get('coverage') or []
            if isinstance(coverages, dict):
                coverages = [coverages]
            names = [str(item.get('name') or '').strip() for item in coverages if item.get('name')]
            if expected_layer in names:
                return expected_layer
            if names:
                resolved = names[0]
                if resolved != expected_layer:
                    logger.info(
                        '[GEOSERVER] resolved layer name store=%s expected=%s actual=%s',
                        store_name,
                        expected_layer,
                        resolved,
                    )
                return resolved
        except Exception as exc:
            logger.warning('[GEOSERVER] list coverages parse failed store=%s: %s', store_name, exc)
        return expected_layer

    def _align_coverage_name(
        self,
        client: httpx.Client,
        *,
        store_name: str,
        expected_layer: str,
        actual_layer: str,
        trace: list[dict[str, Any]],
    ) -> str:
        if actual_layer == expected_layer:
            return expected_layer

        ws = quote(self._config.workspace, safe='')
        store = quote(store_name, safe='')
        wrong = quote(actual_layer, safe='')
        native_name = actual_layer

        get_url = f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}/coverages/{wrong}.json'
        get_resp = client.get(get_url)
        trace.append(
            {
                'action': 'get_wrong_coverage',
                'status_code': get_resp.status_code,
                'store': store_name,
                'coverage': actual_layer,
            }
        )
        if get_resp.status_code == 200:
            try:
                cov = get_resp.json().get('coverage') or {}
                native_name = str(cov.get('nativeName') or actual_layer).strip() or actual_layer
            except Exception as exc:
                logger.warning('[GEOSERVER] parse wrong coverage failed: %s', exc)

        wrong_layer = quote(f'{self._config.workspace}:{actual_layer}', safe='')
        layer_del_url = f'{self._config.rest_base}/layers/{wrong_layer}'
        layer_del = client.delete(layer_del_url)
        trace.append(
            {
                'action': 'delete_stale_layer',
                'status_code': layer_del.status_code,
                'layer': actual_layer,
            }
        )
        if layer_del.status_code not in {200, 204, 404}:
            logger.warning(
                '[GEOSERVER] delete stale layer failed layer=%s status=%s',
                actual_layer,
                layer_del.status_code,
            )

        del_cov_url = f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}/coverages/{wrong}'
        del_resp = client.delete(del_cov_url)
        trace.append(
            {
                'action': 'delete_wrong_coverage',
                'status_code': del_resp.status_code,
                'store': store_name,
                'coverage': actual_layer,
            }
        )
        if del_resp.status_code not in {200, 204, 404}:
            raise GeoServerError(
                f'delete wrong coverage failed HTTP {del_resp.status_code}',
                status_code=del_resp.status_code,
                detail=del_resp.text[:2000],
            )

        post_url = f'{self._config.rest_base}/workspaces/{ws}/coveragestores/{store}/coverages'
        post_body = {
            'coverage': {
                'name': expected_layer,
                'nativeName': native_name,
                'title': expected_layer,
                'enabled': True,
            }
        }
        post_resp = client.post(
            post_url,
            json=post_body,
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
        )
        trace.append(
            {
                'action': 'create_coverage_with_name',
                'status_code': post_resp.status_code,
                'store': store_name,
                'coverage': expected_layer,
            }
        )
        if post_resp.status_code not in {200, 201}:
            raise GeoServerError(
                f'create coverage with expected name failed HTTP {post_resp.status_code}',
                status_code=post_resp.status_code,
                detail=post_resp.text[:2000],
            )

        logger.info(
            '[GEOSERVER] aligned coverage name store=%s %s -> %s',
            store_name,
            actual_layer,
            expected_layer,
        )
        return expected_layer

    def _get_coverage_lat_lon_bbox(
        self,
        client: httpx.Client,
        *,
        layer_name: str,
        trace: list[dict[str, Any]],
    ) -> list[float] | None:
        ws = quote(self._config.workspace, safe='')
        cov = quote(layer_name, safe='')
        url = f'{self._config.rest_base}/workspaces/{ws}/coverages/{cov}.json'
        resp = client.get(url)
        trace.append({'action': 'get_coverage_bbox', 'status_code': resp.status_code, 'coverage': layer_name})
        if resp.status_code != 200:
            return None
        try:
            coverage = resp.json().get('coverage') or {}
            bbox = coverage.get('latLonBoundingBox') or coverage.get('nativeBoundingBox') or {}
            minx = float(bbox.get('minx'))
            miny = float(bbox.get('miny'))
            maxx = float(bbox.get('maxx'))
            maxy = float(bbox.get('maxy'))
            return [minx, miny, maxx, maxy]
        except (TypeError, ValueError) as exc:
            logger.warning('[GEOSERVER] parse coverage bbox failed layer=%s: %s', layer_name, exc)
            return None

    def _upload_style(
        self,
        client: httpx.Client,
        *,
        style_name: str,
        sld_body: str,
        trace: list[dict[str, Any]],
    ) -> None:
        ws = quote(self._config.workspace, safe='')
        style = quote(style_name, safe='')
        headers = {'Content-Type': 'application/vnd.ogc.sld+xml', 'Accept': 'application/json'}
        body = sld_body.encode('utf-8')

        create_url = f'{self._config.rest_base}/workspaces/{ws}/styles'
        create_resp = client.post(create_url, params={'name': style_name}, content=body, headers=headers)
        trace.append(
            {
                'action': 'create_style',
                'status_code': create_resp.status_code,
                'style': style_name,
            }
        )
        if create_resp.status_code in {200, 201}:
            return
        if create_resp.status_code not in {409, 403}:
            # Some GeoServer versions return 403 when name already exists globally.
            raise GeoServerError(
                f'create style failed HTTP {create_resp.status_code}',
                status_code=create_resp.status_code,
                detail=create_resp.text[:2000],
            )

        update_url = f'{self._config.rest_base}/workspaces/{ws}/styles/{style}'
        update_resp = client.put(update_url, content=body, headers=headers)
        trace.append(
            {
                'action': 'update_style',
                'status_code': update_resp.status_code,
                'style': style_name,
            }
        )
        if update_resp.status_code not in {200, 201}:
            raise GeoServerError(
                f'update style failed HTTP {update_resp.status_code}',
                status_code=update_resp.status_code,
                detail=update_resp.text[:2000],
            )

    def _set_layer_default_style(
        self,
        client: httpx.Client,
        *,
        layer_qualified: str,
        style_name: str,
        trace: list[dict[str, Any]],
    ) -> None:
        layer = quote(layer_qualified, safe='')
        url = f'{self._config.rest_base}/layers/{layer}'
        payload = {
            'layer': {
                'defaultStyle': {
                    'name': style_name,
                    'workspace': self._config.workspace,
                }
            }
        }
        resp = client.put(
            url,
            json=payload,
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
        )
        trace.append(
            {
                'action': 'set_default_style',
                'status_code': resp.status_code,
                'layer': layer_qualified,
                'style': style_name,
            }
        )
        if resp.status_code in {200, 201}:
            return
        if resp.status_code == 404:
            layer_name = layer_qualified.split(':', 1)[-1]
            ws = quote(self._config.workspace, safe='')
            cov = quote(layer_name, safe='')
            cov_url = f'{self._config.rest_base}/workspaces/{ws}/coverages/{cov}'
            cov_resp = client.put(
                cov_url,
                json={'coverage': payload['layer']},
                headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
            )
            trace.append(
                {
                    'action': 'set_default_style_on_coverage',
                    'status_code': cov_resp.status_code,
                    'layer': layer_qualified,
                    'style': style_name,
                }
            )
            if cov_resp.status_code in {200, 201}:
                return
            raise GeoServerError(
                f'set default style on coverage failed HTTP {cov_resp.status_code}',
                status_code=cov_resp.status_code,
                detail=cov_resp.text[:2000],
            )
        raise GeoServerError(
            f'set default style failed HTTP {resp.status_code}',
            status_code=resp.status_code,
            detail=resp.text[:2000],
        )

    def _ensure_layer_enabled(
        self,
        client: httpx.Client,
        *,
        layer_name: str,
        trace: list[dict[str, Any]],
    ) -> None:
        layer_full = f'{self._config.workspace}:{layer_name}'
        layer = quote(layer_full, safe='')
        url = f'{self._config.rest_base}/layers/{layer}'
        resp = client.get(url)
        trace.append({'action': 'get_layer', 'status_code': resp.status_code, 'layer': layer_full})
        if resp.status_code != 200:
            return
        try:
            info = resp.json().get('layer') or {}
        except Exception:
            info = {}
        if info.get('enabled', True) and info.get('advertised', True):
            return
        put_resp = client.put(
            url,
            json={'layer': {'enabled': True, 'advertised': True}},
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
        )
        trace.append({'action': 'enable_layer', 'status_code': put_resp.status_code, 'layer': layer_full})


async def ensure_geoserver_workspace_on_startup(app_logger: logging.Logger | None = None) -> dict[str, Any]:
    """Startup hook: verify GeoServer and ensure workspace exists."""
    global _startup_probe_cache

    log = app_logger or logger
    config = load_geoserver_config()
    if not config.enabled:
        result = {'enabled': False, 'workspace_ready': False}
        _startup_probe_cache = result
        log.info('[GEOSERVER] disabled — skip workspace bootstrap')
        return result

    client = GeoServerClient(config)
    try:
        ensure_result = client.ensure_workspace()
        probe = client.probe()
        result = {**probe, **ensure_result}
        _startup_probe_cache = result
        if probe.get('workspace_ready'):
            log.info(
                '[GEOSERVER] workspace ready: %s (created=%s)',
                config.workspace,
                ensure_result.get('created'),
            )
        else:
            log.warning('[GEOSERVER] workspace not ready: %s', result)
        return result
    except Exception as exc:
        result = {
            'enabled': True,
            'reachable': False,
            'workspace_ready': False,
            'workspace': config.workspace,
            'error': str(exc),
        }
        _startup_probe_cache = result
        log.warning('[GEOSERVER] startup bootstrap failed: %s', exc)
        return result


def get_geoserver_probe_cache() -> dict[str, Any]:
    if _startup_probe_cache is None:
        return GeoServerClient().probe()
    return dict(_startup_probe_cache)
