/**
 * RGB 选文件后：尾 IFD 原生解析 → whitebox-wasm（头切片）→ geotiff.js 兜底 → 主线程 CRS 转换 → GeoJSON 画框。
 */
import { bboxPolygon } from '@turf/turf'
import { coordToDecimalString, transformCrsBbox } from '@/api/business/crs'
import {
  formatBytesAsMb,
  getPrescriptionRgbExtentSettings
} from '@/plugins/settings'
import type {
  GeotiffExtentWorkerRequest,
  GeotiffExtentWorkerResponse
} from './rgb-geotiff-extent.worker'
import GeotiffExtentWorker from './rgb-geotiff-extent.worker?worker'
import WhiteboxExtentWorker from './rgb-geotiff-extent-whitebox.worker?worker'
import {
  isTailIfdLayout,
  parseGeotiffExtentFromTailIfd,
  readTiffIfdOffset
} from './rgb-geotiff-extent-tail'

/** 地图预览目标坐标系（WGS84） */
const TARGET_EPSG = 4326

/** 已是经纬度、可直接画框的 EPSG（与 Worker 侧一致） */
const LONLAT_EPSG = new Set([4326, 4269, 4490, 4610, 4214])

export type RgbGeotiffExtentResult = {
  west: number
  south: number
  east: number
  north: number
  epsg?: number
  sourceEpsg?: number
  /** Polygon Feature GeoJSON 字符串，供 PRESCRIPTION_SHOW_SELECTION_GEOM */
  geojson: string
}

export type RgbGeotiffExtentParseOutcome =
  | { status: 'ok'; extent: RgbGeotiffExtentResult; engine: 'whitebox' | 'geotiff' | 'tail-ifd' }
  | { status: 'too_large'; maxBytes: number; engine: 'whitebox' }
  | { status: 'error'; message: string }

let activeWorker: Worker | null = null
let parseSeq = 0

function terminateActiveWorkerOnly(): void {
  if (!activeWorker) return
  try {
    activeWorker.terminate()
  } catch {
    /* ignore */
  }
  activeWorker = null
}

export function cancelRgbGeotiffExtentParse(): void {
  parseSeq += 1
  terminateActiveWorkerOnly()
}

function buildProbeSizes(fileSize: number, headerProbeMax: number): number[] {
  const steps = [
    256 * 1024,
    1024 * 1024,
    2 * 1024 * 1024,
    4 * 1024 * 1024,
    8 * 1024 * 1024,
    headerProbeMax
  ]
  const seen = new Set<number>()
  for (const step of steps) {
    const size = Math.min(Math.max(step, 64 * 1024), fileSize)
    seen.add(size)
  }
  return Array.from(seen).sort((a, b) => a - b)
}

function runWorker<TReq>(
  WorkerCtor: new () => Worker,
  payload: TReq,
  transfer?: Transferable[]
): Promise<GeotiffExtentWorkerResponse> {
  terminateActiveWorkerOnly()
  const seq = parseSeq
  const worker = new WorkerCtor()
  activeWorker = worker

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      worker.removeEventListener('message', onMessage)
      worker.removeEventListener('error', onError)
      if (activeWorker === worker) activeWorker = null
      try {
        worker.terminate()
      } catch {
        /* ignore */
      }
    }

    const onMessage = (event: MessageEvent<GeotiffExtentWorkerResponse>) => {
      if (seq !== parseSeq) {
        cleanup()
        reject(new Error('解析已取消'))
        return
      }
      cleanup()
      resolve(event.data)
    }

    const onError = (event: ErrorEvent) => {
      if (seq !== parseSeq) {
        cleanup()
        reject(new Error('解析已取消'))
        return
      }
      cleanup()
      reject(event.error ?? new Error(event.message || 'Worker 解析失败'))
    }

    worker.addEventListener('message', onMessage)
    worker.addEventListener('error', onError)

    if (transfer?.length) {
      worker.postMessage(payload, transfer)
    } else {
      worker.postMessage(payload)
    }
  })
}

function buildExtentResult(
  west: number,
  south: number,
  east: number,
  north: number,
  meta?: { epsg?: number; sourceEpsg?: number }
): RgbGeotiffExtentResult {
  const polygon = bboxPolygon([west, south, east, north])
  return {
    west,
    south,
    east,
    north,
    epsg: meta?.epsg,
    sourceEpsg: meta?.sourceEpsg,
    geojson: JSON.stringify(polygon)
  }
}

function isAlreadyTargetLonLat(sourceEpsg: number): boolean {
  return sourceEpsg === TARGET_EPSG || LONLAT_EPSG.has(sourceEpsg)
}

function isHeaderIncompleteError(message: string): boolean {
  const text = message.toLowerCase()
  return (
    text.includes('头切片') ||
    text.includes('header') ||
    text.includes('too short') ||
    text.includes('ifd') ||
    text.includes('truncated') ||
    text.includes('fill whole buffer') ||
    text.includes('failed to fill') ||
    text.includes('i/o error') ||
    text.includes('io error') ||
    text.includes('decode') ||
    text.includes('unexpected eof') ||
    text.includes('underflow') ||
    text.includes('premature end')
  )
}

async function parseWithWhiteboxHeaderProbe(
  file: File,
  headerProbeMax: number
): Promise<GeotiffExtentWorkerResponse> {
  const probeSizes = buildProbeSizes(file.size, headerProbeMax)
  let lastError = 'whitebox 无法读取影像头信息'

  for (const size of probeSizes) {
    const buffer = await file.slice(0, size).arrayBuffer()
    const result = await runWorker(
      WhiteboxExtentWorker,
      { buffer } satisfies GeotiffExtentWorkerRequest,
      [buffer]
    )
    if (result.ok) return result
    lastError = result.error || lastError
    if (!isHeaderIncompleteError(lastError)) {
      break
    }
  }

  return { ok: false, error: lastError }
}

async function parseWithGeotiffFullFile(file: File): Promise<GeotiffExtentWorkerResponse> {
  const buffer = await file.arrayBuffer()
  return runWorker(
    GeotiffExtentWorker,
    { buffer } satisfies GeotiffExtentWorkerRequest,
    [buffer]
  )
}

async function finalizeWorkerResult(
  result: GeotiffExtentWorkerResponse,
  seqAtStart: number,
  engine: 'whitebox' | 'geotiff' | 'tail-ifd'
): Promise<RgbGeotiffExtentParseOutcome> {
  if (seqAtStart !== parseSeq) {
    return { status: 'error', message: '解析已取消' }
  }
  if (!result.ok) {
    return { status: 'error', message: result.error || '无法解析影像范围' }
  }

  if (result.kind === 'lonlat') {
    return {
      status: 'ok',
      engine,
      extent: buildExtentResult(result.west, result.south, result.east, result.north, {
        epsg: result.epsg,
        sourceEpsg: result.epsg
      })
    }
  }

  if (isAlreadyTargetLonLat(result.sourceEpsg)) {
    return {
      status: 'ok',
      engine,
      extent: buildExtentResult(result.minX, result.minY, result.maxX, result.maxY, {
        epsg: TARGET_EPSG,
        sourceEpsg: result.sourceEpsg
      })
    }
  }

  const res = await transformCrsBbox({
    sourceEpsg: result.sourceEpsg,
    targetEpsg: TARGET_EPSG,
    minX: coordToDecimalString(result.minX),
    minY: coordToDecimalString(result.minY),
    maxX: coordToDecimalString(result.maxX),
    maxY: coordToDecimalString(result.maxY)
  })
  if (seqAtStart !== parseSeq) {
    return { status: 'error', message: '解析已取消' }
  }

  const data = res?.data
  const west = Number(data?.west)
  const south = Number(data?.south)
  const east = Number(data?.east)
  const north = Number(data?.north)
  if (![west, south, east, north].every((v) => Number.isFinite(v))) {
    return { status: 'error', message: '坐标系转换结果无效' }
  }

  return {
    status: 'ok',
    engine,
    extent: buildExtentResult(west, south, east, north, {
      epsg: data?.targetEpsg ?? TARGET_EPSG,
      sourceEpsg: data?.sourceEpsg ?? result.sourceEpsg
    })
  }
}

/**
 * 主线程：尾 IFD（Pix4D BigTIFF）→ whitebox 头切片 → geotiff.js 小文件兜底 → 尾 IFD 再试。
 */
export async function parseRgbGeotiffExtent(file: File): Promise<RgbGeotiffExtentParseOutcome> {
  if (!file) {
    return { status: 'error', message: '未选择文件' }
  }

  const settings = getPrescriptionRgbExtentSettings()
  if (file.size > settings.extentWhiteboxMaxBytes) {
    return {
      status: 'too_large',
      maxBytes: settings.extentWhiteboxMaxBytes,
      engine: 'whitebox'
    }
  }

  cancelRgbGeotiffExtentParse()
  const seqAtStart = parseSeq

  try {
    const headerBuffer = await file.slice(0, 16).arrayBuffer()
    const headerInfo = readTiffIfdOffset(headerBuffer)

    if (headerInfo && isTailIfdLayout(headerInfo.ifdOffset, settings.extentHeaderProbeMaxBytes)) {
      const tailResult = await parseGeotiffExtentFromTailIfd(
        file,
        headerInfo,
        settings.extentHeaderProbeMaxBytes
      )
      if (tailResult.ok) {
        return finalizeWorkerResult(tailResult, seqAtStart, 'tail-ifd')
      }
    }

    const whiteboxResult = await parseWithWhiteboxHeaderProbe(
      file,
      settings.extentHeaderProbeMaxBytes
    )
    if (whiteboxResult.ok) {
      return finalizeWorkerResult(whiteboxResult, seqAtStart, 'whitebox')
    }

    const whiteboxError = whiteboxResult.error || 'whitebox 解析失败'

    if (headerInfo && !whiteboxResult.ok) {
      const tailResult = await parseGeotiffExtentFromTailIfd(
        file,
        headerInfo,
        settings.extentHeaderProbeMaxBytes
      )
      if (tailResult.ok) {
        return finalizeWorkerResult(tailResult, seqAtStart, 'tail-ifd')
      }
    }

    if (file.size <= settings.extentGeotiffMaxBytes) {
      const geotiffResult = await parseWithGeotiffFullFile(file)
      if (geotiffResult.ok) {
        return finalizeWorkerResult(geotiffResult, seqAtStart, 'geotiff')
      }
      const geotiffError = geotiffResult.error || 'geotiff 解析失败'
      return {
        status: 'error',
        message: `${whiteboxError}；geotiff 兜底失败：${geotiffError}`
      }
    }

    const tailHint =
      headerInfo && headerInfo.ifdOffset > settings.extentHeaderProbeMaxBytes
        ? `（IFD 位于文件后部 ${formatBytesAsMb(headerInfo.ifdOffset)} 处，属 Pix4D/尾 IFD 布局）`
        : '（大文件无法在浏览器整文件解析，可上传后由服务端读取范围）'

    return {
      status: 'error',
      message: `${whiteboxError}${tailHint}；文件 ${formatBytesAsMb(file.size)} 已超过 geotiff 兜底上限 ${formatBytesAsMb(settings.extentGeotiffMaxBytes)}`
    }
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err)
    if (message.includes('已取消')) {
      return { status: 'error', message: '解析已取消' }
    }
    return { status: 'error', message: message || '解析影像范围失败' }
  }
}

export { formatBytesAsMb }
