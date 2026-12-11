import { extractMapServices, type PrescriptionMapServiceItem } from './wms.util'

export type M3MRateUnit = 'kg/亩' | 'kg/ha'

export type M3MRateLevel = {
  id: string
  label: string
  color: string
  kgHa: number
  kgMu: number | null
}

export type M3MRateLegend = {
  levels: M3MRateLevel[]
  layer: PrescriptionMapServiceItem
  bounds: [number, number, number, number]
  validBounds?: [number, number, number, number]
  kgMuAvailable: boolean
}

const finite = (value: unknown): number | null => {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

const isBounds = (value: unknown): value is [number, number, number, number] =>
  Array.isArray(value) && value.length === 4 && value.every((item) => typeof item === 'number' && Number.isFinite(item))
  && value[0] < value[2] && value[1] < value[3]

/** No synthetic zones or UI-side unit conversion: use the published style and Canonical's two explicit arrays. */
export function extractM3MRateLegend(
  summary?: Record<string, unknown> | null,
  manifest?: Record<string, unknown> | null,
): M3MRateLegend | null {
  const layer = extractMapServices(manifest).find((item) => item.layerKind === 'prescription_map')
  const snapshot = layer?.legendSnapshot
  if (!layer || !isBounds(layer.latLonBbox) || snapshot?.kind !== 'dose_threshold'
    || snapshot?.unit !== 'kg/ha' || !Array.isArray(snapshot.zones) || !snapshot.zones.length) return null

  const stats = summary?.stats as Record<string, unknown> | undefined
  const dose = stats?.dose_control as Record<string, unknown> | undefined
  const actual = dose?.actual_execution as Record<string, unknown> | undefined
  const kgMuRates = Array.isArray(actual?.level_rates_kg_per_mu)
    ? actual.level_rates_kg_per_mu : []
  const levels: M3MRateLevel[] = []
  for (const [index, raw] of snapshot.zones.entries()) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null
    const zone = raw as Record<string, unknown>
    const kgHa = finite(zone.rate)
    const color = String(zone.color || '')
    if (kgHa === null || !/^#[0-9a-f]{6}$/i.test(color)) return null
    levels.push({ id: String(zone.id ?? index + 1),
      label: String(zone.label || zone.name || `等级${index + 1}`), color, kgHa,
      kgMu: finite(kgMuRates[index]) })
  }
  if (levels.some((level, index) => index > 0 && level.kgHa < levels[index - 1].kgHa)) return null
  const publishedValid = layer.validLatLonBbox
  const validBounds = isBounds(publishedValid) ? publishedValid : undefined
  return { levels, layer, bounds: layer.latLonBbox, validBounds,
    kgMuAvailable: levels.every((level) => level.kgMu !== null) }
}

export function rateForUnit(level: M3MRateLevel, unit: M3MRateUnit): number | null {
  return unit === 'kg/ha' ? level.kgHa : level.kgMu
}

export type M3MPixelRate = { kind: 'rate'; kgHa: number; kgMu: number | null; level: M3MRateLevel | null }
  | { kind: 'nodata' }

/** GetFeatureInfo returns the primary prescription raster's GRAY_INDEX in kg/ha. */
export function interpretM3MPixelRate(raw: unknown, legend: M3MRateLegend): M3MPixelRate {
  const kgHa = finite(raw)
  const minimum = legend.levels[0].kgHa
  const maximum = legend.levels[legend.levels.length - 1].kgHa
  if (kgHa === null || kgHa < minimum - 0.02 || kgHa > maximum + 0.02) return { kind: 'nodata' }
  const nearest = legend.levels.reduce<M3MRateLevel | null>((best, level) =>
    !best || Math.abs(level.kgHa - kgHa) < Math.abs(best.kgHa - kgHa) ? level : best, null)
  const matched = nearest && Math.abs(nearest.kgHa - kgHa) <= 0.02 ? nearest : null
  return { kind: 'rate', kgHa, kgMu: matched?.kgMu ?? null, level: matched }
}

export function parseM3MFeatureInfo(data: unknown): unknown {
  if (!data || typeof data !== 'object') return null
  const features = (data as Record<string, unknown>).features
  if (!Array.isArray(features) || !features.length) return null
  const properties = (features[0] as Record<string, unknown>)?.properties
  return properties && typeof properties === 'object'
    ? (properties as Record<string, unknown>).GRAY_INDEX ?? null : null
}

export function buildM3MFeatureInfoQuery(
  legend: M3MRateLegend, longitude: number, latitude: number,
): URLSearchParams | null {
  const [west, south, east, north] = legend.bounds
  if (![longitude, latitude].every(Number.isFinite) || longitude < west || longitude > east
    || latitude < south || latitude > north) return null
  const size = 512
  const x = Math.min(size - 1, Math.max(0, Math.floor((longitude - west) / (east - west) * size)))
  const y = Math.min(size - 1, Math.max(0, Math.floor((north - latitude) / (north - south) * size)))
  return new URLSearchParams({ SERVICE: 'WMS', VERSION: '1.1.1', REQUEST: 'GetFeatureInfo',
    LAYERS: legend.layer.wmsGetmapLayers, QUERY_LAYERS: legend.layer.wmsGetmapLayers,
    STYLES: '', SRS: 'EPSG:4326', BBOX: legend.bounds.join(','), WIDTH: String(size),
    HEIGHT: String(size), X: String(x), Y: String(y), INFO_FORMAT: 'application/json', FEATURE_COUNT: '1' })
}
