/// <reference lib="webworker" />

/**
 * RGB GeoTIFF 范围解析（whitebox-wasm）：优先 geotiff_info 只读头，避免对部分 slice 误走 GeoTiffReader 整段解码。
 */
import init, { GeoTiffReader, geotiff_info } from 'whitebox-wasm'
import type { GeotiffExtentWorkerResponse } from './rgb-geotiff-extent.worker'

export type WhiteboxExtentWorkerRequest = {
  buffer: ArrayBuffer
}

const LONLAT_EPSG = new Set([4326, 4269, 4490, 4610, 4214])

type GeotiffInfoJson = {
  ok?: boolean
  error?: string
  epsg?: number | null
  bbox?: number[] | null
  center_lonlat?: number[] | null
  bounds_lonlat?: number[] | null
}

let initPromise: Promise<void> | null = null

function ensureWhiteboxInit(): Promise<void> {
  if (!initPromise) {
    initPromise = init().then(() => undefined)
  }
  return initPromise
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

function lonLatResponse(
  west: number,
  south: number,
  east: number,
  north: number,
  epsg: number
): GeotiffExtentWorkerResponse {
  assertSaneLonLat(west, south, east, north)
  return {
    ok: true,
    kind: 'lonlat',
    epsg,
    west,
    south,
    east,
    north
  }
}

function parseBoundsLonLatArray(raw: unknown): GeotiffExtentWorkerResponse | null {
  if (!Array.isArray(raw) || raw.length < 4) return null
  const [a, b, c, d] = raw.map((v) => Number(v))
  if (![a, b, c, d].every((v) => Number.isFinite(v))) return null
  // whitebox bounds_lonlat: [min_lon, min_lat, max_lon, max_lat]
  if (Math.abs(a) <= 180 && Math.abs(c) <= 180 && Math.abs(b) <= 90 && Math.abs(d) <= 90) {
    return lonLatResponse(a, b, c, d, 4326)
  }
  // bbox 原生: [min_x, min_y, max_x, max_y]
  if (looksLikeLonLat(a, b, c, d)) {
    return lonLatResponse(Math.min(a, c), Math.min(b, d), Math.max(a, c), Math.max(b, d), 4326)
  }
  return null
}

function parseFromInfoJson(info: GeotiffInfoJson): GeotiffExtentWorkerResponse | null {
  const fromBoundsLonLat = parseBoundsLonLatArray(info.bounds_lonlat)
  if (fromBoundsLonLat) return fromBoundsLonLat

  const fromBboxLonLat = parseBoundsLonLatArray(info.bbox)
  if (fromBboxLonLat) return fromBboxLonLat

  const epsg = Number(info.epsg)
  if (!Number.isFinite(epsg) || epsg <= 0) return null

  const bbox = info.bbox
  if (!Array.isArray(bbox) || bbox.length < 4) return null
  const [minX, minY, maxX, maxY] = bbox.map((v) => Number(v))
  if (![minX, minY, maxX, maxY].every((v) => Number.isFinite(v))) return null

  if (LONLAT_EPSG.has(epsg) || looksLikeLonLat(minX, minY, maxX, maxY)) {
    return lonLatResponse(
      Math.min(minX, maxX),
      Math.min(minY, maxY),
      Math.max(minX, maxX),
      Math.max(minY, maxY),
      LONLAT_EPSG.has(epsg) ? epsg : 4326
    )
  }

  return {
    ok: true,
    kind: 'projected',
    sourceEpsg: epsg,
    minX: Math.min(minX, maxX),
    minY: Math.min(minY, maxY),
    maxX: Math.max(minX, maxX),
    maxY: Math.max(minY, maxY)
  }
}

function parseBoundsLonLat(reader: GeoTiffReader): GeotiffExtentWorkerResponse | null {
  const raw = reader.bounds_lonlat?.()
  if (!Array.isArray(raw) || raw.length < 4) return null
  const [west, south, east, north] = raw.map((v) => Number(v))
  if (![west, south, east, north].every((v) => Number.isFinite(v))) return null
  return lonLatResponse(west, south, east, north, 4326)
}

function parseNativeBoundingBox(reader: GeoTiffReader): GeotiffExtentWorkerResponse | null {
  const bb = reader.bounding_box?.()
  if (!Array.isArray(bb) || bb.length < 4) return null
  const [minX, minY, maxX, maxY] = bb.map((v) => Number(v))
  if (![minX, minY, maxX, maxY].every((v) => Number.isFinite(v))) return null

  const epsg = Number(reader.epsg)
  if (Number.isFinite(epsg) && epsg > 0 && LONLAT_EPSG.has(epsg)) {
    return lonLatResponse(
      Math.min(minX, maxX),
      Math.min(minY, maxY),
      Math.max(minX, maxX),
      Math.max(minY, maxY),
      epsg
    )
  }

  if (!Number.isFinite(epsg) || epsg <= 0) {
    if (looksLikeLonLat(minX, minY, maxX, maxY)) {
      return lonLatResponse(
        Math.min(minX, maxX),
        Math.min(minY, maxY),
        Math.max(minX, maxX),
        Math.max(minY, maxY),
        4326
      )
    }
    throw new Error('影像缺少可识别的地理坐标系（GeoKey），无法预览范围')
  }

  return {
    ok: true,
    kind: 'projected',
    sourceEpsg: epsg,
    minX: Math.min(minX, maxX),
    minY: Math.min(minY, maxY),
    maxX: Math.max(minX, maxX),
    maxY: Math.max(minY, maxY)
  }
}

function parseWithWhitebox(bytes: Uint8Array): GeotiffExtentWorkerResponse {
  let info: GeotiffInfoJson
  try {
    info = JSON.parse(geotiff_info(bytes)) as GeotiffInfoJson
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err)
    throw new Error(`whitebox 头信息解析失败（可能需更大头切片）: ${msg}`)
  }

  if (info.ok === false) {
    throw new Error(info.error || 'whitebox 无法读取 GeoTIFF 头信息')
  }

  const fromInfo = parseFromInfoJson(info)
  if (fromInfo) return fromInfo

  // geotiff_info 元数据不足时，再尝试 Reader（仍可能因 slice 不足失败 → 外层放大 slice）
  try {
    const reader = new GeoTiffReader(bytes)
    const fromLonLat = parseBoundsLonLat(reader)
    if (fromLonLat) return fromLonLat
    const fromNative = parseNativeBoundingBox(reader)
    if (fromNative) return fromNative
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err)
    throw new Error(`whitebox 头信息不足且 Reader 失败（可能需更大头切片）: ${msg}`)
  }

  throw new Error('无法从影像读取有效空间范围')
}

self.onmessage = async (event: MessageEvent<WhiteboxExtentWorkerRequest>) => {
  try {
    await ensureWhiteboxInit()
    const buffer = event.data?.buffer
    if (!buffer || !(buffer instanceof ArrayBuffer)) {
      throw new Error('无效的影像数据')
    }
    const result = parseWithWhitebox(new Uint8Array(buffer))
    self.postMessage(result)
  } catch (err) {
    const response: GeotiffExtentWorkerResponse = {
      ok: false,
      error: err instanceof Error ? err.message : String(err)
    }
    self.postMessage(response)
  }
}

export {}
