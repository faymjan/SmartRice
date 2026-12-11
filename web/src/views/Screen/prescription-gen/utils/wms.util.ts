/** 将算法返回的 GeoServer WMS 绝对地址转为前端可代理访问的路径 */

export type PrescriptionMapServiceItem = {
  layerKind: string
  title: string
  wmsUrl: string
  wmsGetmapLayers: string
  latLonBbox?: number[]
  /** Published primary raster's valid-pixel footprint; never Field/Farm/AOI. */
  validLatLonBbox?: number[]
  validExtentStatus?: string
  legendSnapshot?: Record<string, unknown> | null
  defaultVisible?: boolean
  publishId?: string
  runId?: string
}

export function resolvePrescriptionWmsUrl(rawUrl: string): string {
  const trimmed = String(rawUrl || '').trim()
  if (!trimmed) return trimmed

  const proxyBase = String(import.meta.env.VITE_GEOSERVER_API || '/geoserver').replace(/\/$/, '')

  try {
    const parsed = new URL(trimmed, window.location.origin)
    const marker = '/geoserver/'
    const idx = parsed.pathname.indexOf(marker)
    if (idx >= 0) {
      const suffix = parsed.pathname.slice(idx + marker.length - 1)
      return `${proxyBase}${suffix}${parsed.search}`
    }
  } catch {
    /* keep raw */
  }

  return trimmed
}

export function extractWmsLayerName(manifest?: Record<string, unknown> | null): string {
  if (!manifest) return ''
  const services = extractMapServices(manifest)
  const primary =
    services.find((s) => s.layerKind === 'prescription_map') || services[0] || null
  if (primary?.wmsGetmapLayers) return primary.wmsGetmapLayers
  const mapService = manifest.mapService as Record<string, unknown> | undefined
  const fromService =
    mapService?.wmsGetmapLayers ?? mapService?.wms_getmap_layers ?? mapService?.layerName
  if (typeof fromService === 'string' && fromService.trim()) return fromService.trim()
  return ''
}

export function extractMapServices(
  manifest?: Record<string, unknown> | null
): PrescriptionMapServiceItem[] {
  if (!manifest) return []
  const raw = (manifest.mapServices ?? manifest.map_services) as unknown
  const list: Record<string, unknown>[] = []
  if (Array.isArray(raw)) {
    raw.forEach((item) => {
      if (item && typeof item === 'object' && !Array.isArray(item)) {
        list.push(item as Record<string, unknown>)
      }
    })
  }
  if (!list.length) {
    const single = manifest.mapService as Record<string, unknown> | undefined
    if (single && typeof single === 'object') {
      list.push(single)
    }
  }

  const out: PrescriptionMapServiceItem[] = []
  for (const item of list) {
    const wmsUrl = String(item.wmsUrl ?? item.wms_url ?? '').trim()
    const layers = String(
      item.wmsGetmapLayers ?? item.wms_getmap_layers ?? item.layerName ?? item.layer_name ?? ''
    ).trim()
    if (!wmsUrl || !layers) continue
    const layerKind = String(item.layerKind ?? item.layer_kind ?? 'prescription_map').trim()
    const title = String(item.title ?? layerKindLabel(layerKind)).trim() || layerKind
    const defaultVisible =
      item.defaultVisible != null
        ? Boolean(item.defaultVisible)
        : layerKind === 'prescription_map'
    const legendSnapshot =
      (item.legendSnapshot as Record<string, unknown> | undefined) ||
      (item.legend_snapshot as Record<string, unknown> | undefined) ||
      null
    const bbox = normalizeLonLatBbox(item.latLonBbox ?? item.lat_lon_bbox)
    const validBbox = normalizeLonLatBbox(item.validLatLonBbox ?? item.valid_lat_lon_bbox)
    out.push({
      layerKind,
      title,
      wmsUrl,
      wmsGetmapLayers: layers,
      latLonBbox: bbox,
      validLatLonBbox: validBbox,
      validExtentStatus: item.validExtentStatus != null ? String(item.validExtentStatus) : undefined,
      legendSnapshot,
      defaultVisible,
      publishId: item.publishId != null ? String(item.publishId) : undefined,
      runId: item.runId != null ? String(item.runId) : undefined
    })
  }
  return out
}

export function layerKindLabel(layerKind: string): string {
  switch (layerKind) {
    case 'prescription_map':
      return '处方施肥'
    case 'nitrogen_requirement':
      return '需氮量'
    case 'thematic_agb':
      return 'AGB 地上部生物量'
    case 'thematic_pnc':
      return 'PNC 植株含氮量'
    case 'thematic_nni':
      return 'NNI 氮营养指数'
    case 'thematic_cluster':
      return '聚类分区'
    case 'prescription_level':
      return '处方等级'
    default:
      return layerKind
  }
}

/** 规范化为 Cesium Rectangle.fromDegrees(west, south, east, north) */
export function normalizeLonLatBbox(raw: unknown): number[] | undefined {
  if (!Array.isArray(raw) || raw.length < 2) return undefined

  if (raw.length >= 4 && raw.every((v) => typeof v === 'number' || (typeof v === 'string' && v !== ''))) {
    const nums = raw.slice(0, 4).map((v) => Number(v))
    if (nums.every((n) => Number.isFinite(n))) {
      const [a, b, c, d] = nums
      if (Math.abs(a) <= 90 && Math.abs(c) <= 90 && (Math.abs(b) > 90 || Math.abs(d) > 90)) {
        return [b, a, d, c]
      }
      return [a, b, c, d]
    }
  }

  if (
    Array.isArray(raw[0]) &&
    Array.isArray(raw[1]) &&
    (raw[0] as unknown[]).length >= 2 &&
    (raw[1] as unknown[]).length >= 2
  ) {
    const south = Number((raw[0] as unknown[])[0])
    const west = Number((raw[0] as unknown[])[1])
    const north = Number((raw[1] as unknown[])[0])
    const east = Number((raw[1] as unknown[])[1])
    if ([west, south, east, north].every((n) => Number.isFinite(n))) {
      return [west, south, east, north]
    }
  }

  return undefined
}

function boundsFromSummaryLike(summary?: Record<string, unknown> | null): number[] | undefined {
  if (!summary) return undefined
  const stats = summary.stats as Record<string, unknown> | undefined
  const fromStats = normalizeLonLatBbox(stats?.bounds)
  if (fromStats) return fromStats
  const statistics = summary.statistics as Record<string, unknown> | undefined
  const fromStatistics = normalizeLonLatBbox(statistics?.bounds)
  if (fromStatistics) return fromStatistics
  return normalizeLonLatBbox(summary.bounds)
}

/**
 * 解析处方结果空间范围（west,south,east,north）。
 * 优先级：mapServices / mapService.latLonBbox → resultSummary.stats.bounds → resultJson.stats.bounds
 */
export function extractWmsBounds(
  manifest?: Record<string, unknown> | null,
  summary?: Record<string, unknown> | null,
  resultJson?: Record<string, unknown> | null
): number[] | undefined {
  if (manifest) {
    const services = extractMapServices(manifest)
    for (const svc of services) {
      if (svc.latLonBbox && svc.latLonBbox.length >= 4) return svc.latLonBbox
    }
    const mapService = manifest.mapService as Record<string, unknown> | undefined
    const fromService = normalizeLonLatBbox(mapService?.latLonBbox ?? mapService?.lat_lon_bbox)
    if (fromService) return fromService
  }

  const fromSummary = boundsFromSummaryLike(summary)
  if (fromSummary) return fromSummary

  return boundsFromSummaryLike(resultJson)
}

/** 给 Cesium flyTo 用的略放大矩形 */
export function paddedRectangleDegrees(bounds: number[], padRatio = 0.25, minPadDeg = 0.0003) {
  const [west, south, east, north] = bounds
  const padLon = Math.max((east - west) * padRatio, minPadDeg)
  const padLat = Math.max((north - south) * padRatio, minPadDeg)
  return {
    west: west - padLon,
    south: south - padLat,
    east: east + padLon,
    north: north + padLat
  }
}
