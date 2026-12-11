import {
  Cartesian3,
  Cartographic,
  Ellipsoid,
  EllipsoidTerrainProvider,
  Math as CesiumMath,
  type Cartesian2,
  type Viewer
} from 'cesium'
import type { Wgs84Bbox, Wgs84Position } from './types'

export const MIN_BBOX_DEG = 0.00005

/** 屏幕像素 → 地表 Cartesian3（参考 cesium-draw CVT.pixel2Cartesian） */
export function pixelToCartesian(viewer: Viewer, pixel: Cartesian2): Cartesian3 | null {
  const scene = viewer.scene
  const usingEllipsoid = viewer.terrainProvider instanceof EllipsoidTerrainProvider

  if (!usingEllipsoid) {
    const ray = viewer.camera.getPickRay(pixel)
    if (ray) {
      const hit = scene.globe.pick(ray, scene)
      if (hit) return hit
    }
  }

  return viewer.camera.pickEllipsoid(pixel, scene.globe.ellipsoid) ?? null
}

export function cartesianToWgs84(cartesian: Cartesian3): Wgs84Position {
  const carto = Cartographic.fromCartesian(cartesian, Ellipsoid.WGS84)
  return {
    lng: CesiumMath.toDegrees(carto.longitude),
    lat: CesiumMath.toDegrees(carto.latitude),
    alt: carto.height
  }
}

export function cartesianArrayToWgs84(positions: Cartesian3[]): Wgs84Position[] {
  return positions.map(cartesianToWgs84)
}

export function wgs84RingToGeoJsonCoordinates(positions: Wgs84Position[], closeRing = true): number[][] {
  const ring = positions.map((p) => [p.lng, p.lat])
  if (closeRing && ring.length > 0) {
    const [firstLng, firstLat] = ring[0]
    const [lastLng, lastLat] = ring[ring.length - 1]
    if (firstLng !== lastLng || firstLat !== lastLat) {
      ring.push([firstLng, firstLat])
    }
  }
  return ring
}

export function buildGeoJsonGeometry(
  type: 'Point' | 'LineString' | 'Polygon',
  positions: Wgs84Position[]
): GeoJSON.Geometry {
  if (type === 'Point') {
    const p = positions[0]
    return { type: 'Point', coordinates: [p.lng, p.lat] }
  }
  if (type === 'LineString') {
    return {
      type: 'LineString',
      coordinates: positions.map((p) => [p.lng, p.lat])
    }
  }
  return {
    type: 'Polygon',
    coordinates: [wgs84RingToGeoJsonCoordinates(positions, true)]
  }
}

const ringDegreesToCartesian = (ring: number[][]): Cartesian3[] => {
  const pts: Cartesian3[] = []
  for (const coord of ring) {
    if (!Array.isArray(coord) || coord.length < 2) continue
    const lng = coord[0]
    const lat = coord[1]
    if (typeof lng !== 'number' || typeof lat !== 'number') continue
    pts.push(Cartesian3.fromDegrees(lng, lat))
  }
  if (pts.length >= 2) {
    const first = pts[0]
    const last = pts[pts.length - 1]
    if (Cartesian3.equalsEpsilon(first, last, CesiumMath.EPSILON7)) {
      pts.pop()
    }
  }
  return pts
}

const extractPolygonOuterRing = (geometry: { type?: string; coordinates?: unknown }): number[][] | null => {
  if (!geometry?.type) return null
  if (geometry.type === 'Polygon' && Array.isArray(geometry.coordinates)) {
    const outer = (geometry.coordinates as number[][][])[0]
    return Array.isArray(outer) ? outer : null
  }
  if (geometry.type === 'MultiPolygon' && Array.isArray(geometry.coordinates)) {
    const firstPoly = (geometry.coordinates as number[][][][])[0]
    const outer = firstPoly?.[0]
    return Array.isArray(outer) ? outer : null
  }
  return null
}

/** GeoJSON 文本 → 多边形外环顶点（不含闭合重复点） */
export function parseGeoJsonTextToCartesianPositions(text: string): Cartesian3[] | null {
  const trimmed = text.trim()
  if (!trimmed) return null
  let parsed: unknown
  try {
    parsed = JSON.parse(trimmed)
  } catch {
    return null
  }

  const walk = (node: unknown): Cartesian3[] | null => {
    if (!node || typeof node !== 'object') return null
    const o = node as Record<string, unknown>
    if (o.type === 'Feature' && o.geometry && typeof o.geometry === 'object') {
      return walk(o.geometry)
    }
    if (o.type === 'FeatureCollection' && Array.isArray(o.features)) {
      for (const feature of o.features) {
        const result = walk(feature)
        if (result?.length) return result
      }
      return null
    }
    const ring = extractPolygonOuterRing(node as { type?: string; coordinates?: unknown })
    if (!ring) return null
    const positions = ringDegreesToCartesian(ring)
    return positions.length >= 3 ? positions : null
  }

  return walk(parsed)
}

export function cartesianPositionsToGeoJsonPolygonText(positions: Cartesian3[], pretty = true): string {
  const wgs84 = cartesianArrayToWgs84(positions)
  const geometry = buildGeoJsonGeometry('Polygon', wgs84)
  return JSON.stringify(geometry, null, pretty ? 2 : 0)
}

export function wgs84BboxFromTwoPoints(a: Wgs84Position, b: Wgs84Position): Wgs84Bbox {
  return {
    west: Math.min(a.lng, b.lng),
    east: Math.max(a.lng, b.lng),
    south: Math.min(a.lat, b.lat),
    north: Math.max(a.lat, b.lat)
  }
}

export function isValidWgs84Bbox(bbox: Wgs84Bbox | null | undefined): boolean {
  if (!bbox) return false
  return bbox.east - bbox.west >= MIN_BBOX_DEG && bbox.north - bbox.south >= MIN_BBOX_DEG
}

export function buildPolygonGeoJsonFromBbox(bbox: Wgs84Bbox): GeoJSON.Polygon {
  return {
    type: 'Polygon',
    coordinates: [
      [
        [bbox.west, bbox.south],
        [bbox.east, bbox.south],
        [bbox.east, bbox.north],
        [bbox.west, bbox.north],
        [bbox.west, bbox.south]
      ]
    ]
  }
}

export function bboxToWgs84CornerPositions(bbox: Wgs84Bbox): Wgs84Position[] {
  return [
    { lng: bbox.west, lat: bbox.south },
    { lng: bbox.east, lat: bbox.south },
    { lng: bbox.east, lat: bbox.north },
    { lng: bbox.west, lat: bbox.north }
  ]
}
