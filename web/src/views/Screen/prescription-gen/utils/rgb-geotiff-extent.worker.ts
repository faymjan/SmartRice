/// <reference lib="webworker" />

/**
 * RGB GeoTIFF 范围解析 Worker：只读元数据 bbox + EPSG，不请求网络、不做投影转换。
 * 投影 CRS 的转换由主线程调用 /business/crs/transform-bbox（带 token / 拦截器）。
 */
import { fromArrayBuffer } from 'geotiff'

export type GeotiffExtentWorkerRequest = {
  buffer: ArrayBuffer
}

/** 已是经纬度系，主线程可直接使用 */
export type GeotiffExtentWorkerLonLat = {
  ok: true
  kind: 'lonlat'
  epsg: number
  west: number
  south: number
  east: number
  north: number
}

/** 投影系：主线程用 sourceEpsg + 坐标调 PostGIS 转换 */
export type GeotiffExtentWorkerProjected = {
  ok: true
  kind: 'projected'
  sourceEpsg: number
  minX: number
  minY: number
  maxX: number
  maxY: number
}

export type GeotiffExtentWorkerResponse =
  | GeotiffExtentWorkerLonLat
  | GeotiffExtentWorkerProjected
  | { ok: false; error: string }

/** 可视为地理经纬度的 EPSG（无需服务端转换） */
const LONLAT_EPSG = new Set([4326, 4269, 4490, 4610, 4214])

function resolveEpsg(geoKeys: Record<string, unknown> | undefined): number | null {
  if (!geoKeys) return null
  const projected = Number(geoKeys.ProjectedCSTypeGeoKey)
  if (Number.isFinite(projected) && projected > 0 && projected < 32767) return projected
  const geographic = Number(geoKeys.GeographicTypeGeoKey)
  if (Number.isFinite(geographic) && geographic > 0 && geographic < 32767) return geographic
  return null
}

function looksLikeLonLat(minX: number, minY: number, maxX: number, maxY: number): boolean {
  return (
    Math.abs(minX) <= 180 &&
    Math.abs(maxX) <= 180 &&
    Math.abs(minY) <= 90 &&
    Math.abs(maxY) <= 90
  )
}

function assertSaneLonLat(west: number, south: number, east: number, north: number): void {
  if (![west, south, east, north].every((v) => Number.isFinite(v))) {
    throw new Error('解析到的坐标无效')
  }
  if (west < -180 || east > 180 || south < -90 || north > 90) {
    throw new Error('解析到的经纬度超出合法范围')
  }
  if (east - west < 1e-9 || north - south < 1e-9) {
    throw new Error('影像空间范围过小或无效')
  }
}

self.onmessage = async (event: MessageEvent<GeotiffExtentWorkerRequest>) => {
  try {
    const buffer = event.data?.buffer
    if (!buffer || !(buffer instanceof ArrayBuffer)) {
      throw new Error('无效的影像数据')
    }
    const tiff = await fromArrayBuffer(buffer)
    const image = await tiff.getImage()
    const bbox = image.getBoundingBox()
    if (!bbox || bbox.length < 4) {
      throw new Error('无法读取影像包围盒（可能缺少地理参考）')
    }
    const [minX, minY, maxX, maxY] = bbox.map((v) => Number(v))
    if (![minX, minY, maxX, maxY].every((v) => Number.isFinite(v))) {
      throw new Error('包围盒坐标无效')
    }

    const geoKeys = image.getGeoKeys?.() as Record<string, unknown> | undefined
    const epsg = resolveEpsg(geoKeys)

    if (epsg != null && LONLAT_EPSG.has(epsg)) {
      const west = Math.min(minX, maxX)
      const south = Math.min(minY, maxY)
      const east = Math.max(minX, maxX)
      const north = Math.max(minY, maxY)
      assertSaneLonLat(west, south, east, north)
      const response: GeotiffExtentWorkerLonLat = {
        ok: true,
        kind: 'lonlat',
        epsg,
        west,
        south,
        east,
        north
      }
      self.postMessage(response)
      return
    }

    if (epsg == null) {
      if (looksLikeLonLat(minX, minY, maxX, maxY)) {
        const west = Math.min(minX, maxX)
        const south = Math.min(minY, maxY)
        const east = Math.max(minX, maxX)
        const north = Math.max(minY, maxY)
        assertSaneLonLat(west, south, east, north)
        const response: GeotiffExtentWorkerLonLat = {
          ok: true,
          kind: 'lonlat',
          epsg: 4326,
          west,
          south,
          east,
          north
        }
        self.postMessage(response)
        return
      }
      throw new Error('影像缺少可识别的地理坐标系（GeoKey），无法预览范围')
    }

    // 投影 CRS：原样回传，由主线程调 PostGIS
    const response: GeotiffExtentWorkerProjected = {
      ok: true,
      kind: 'projected',
      sourceEpsg: epsg,
      minX: Math.min(minX, maxX),
      minY: Math.min(minY, maxY),
      maxX: Math.max(minX, maxX),
      maxY: Math.max(minY, maxY)
    }
    self.postMessage(response)
  } catch (err) {
    const response: GeotiffExtentWorkerResponse = {
      ok: false,
      error: err instanceof Error ? err.message : String(err)
    }
    self.postMessage(response)
  }
}

export {}
