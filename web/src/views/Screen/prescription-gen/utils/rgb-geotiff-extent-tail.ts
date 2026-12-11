/**
 * 大体积 GeoTIFF / BigTIFF 尾 IFD 元数据解析（Pix4D 等 IFD 在 EOF 的布局）。
 * 只读 IFD + GeoKey，不解码影像条带，避免 whitebox/geotiff 因头切片不足失败。
 */
import type { GeotiffExtentWorkerResponse } from './rgb-geotiff-extent.worker'

const LONLAT_EPSG = new Set([4326, 4269, 4490, 4610, 4214])

/** GeoTIFF GeoKey ID */
const GEOKEY_PROJECTED_CRS = 3072
const GEOKEY_GEOGRAPHIC = 2049

const TYPE_SIZES: Record<number, number> = {
  1: 1,
  2: 1,
  3: 2,
  4: 4,
  5: 8,
  6: 1,
  7: 1,
  8: 2,
  9: 4,
  10: 8,
  11: 4,
  12: 8,
  13: 4,
  14: 8,
  15: 8,
  16: 8
}

type TiffHeaderInfo = {
  littleEndian: boolean
  bigTiff: boolean
  ifdOffset: number
}

function looksLikeLonLat(minX: number, minY: number, maxX: number, maxY: number): boolean {
  return (
    Math.abs(minX) <= 180 &&
    Math.abs(maxX) <= 180 &&
    Math.abs(minY) <= 90 &&
    Math.abs(maxY) <= 90
  )
}

function readU16(view: DataView, offset: number, littleEndian: boolean): number {
  return view.getUint16(offset, littleEndian)
}

function readU32(view: DataView, offset: number, littleEndian: boolean): number {
  return view.getUint32(offset, littleEndian)
}

function readU64(view: DataView, offset: number, littleEndian: boolean): number {
  const lo = view.getUint32(offset, littleEndian)
  const hi = view.getUint32(offset + 4, littleEndian)
  return littleEndian ? lo + hi * 4294967296 : hi * 4294967296 + lo
}

function readF64(view: DataView, offset: number, littleEndian: boolean): number {
  return view.getFloat64(offset, littleEndian)
}

/** 读取 TIFF 头，解析首个 IFD 绝对偏移。 */
export function readTiffIfdOffset(header: ArrayBuffer): TiffHeaderInfo | null {
  if (header.byteLength < 8) return null
  const view = new DataView(header)
  const b0 = view.getUint8(0)
  const b1 = view.getUint8(1)
  const littleEndian = b0 === 0x49 && b1 === 0x49
  const bigEndian = b0 === 0x4d && b1 === 0x4d
  if (!littleEndian && !bigEndian) return null

  const magic = readU16(view, 2, littleEndian)
  if (magic === 42) {
    if (header.byteLength < 8) return null
    return {
      littleEndian,
      bigTiff: false,
      ifdOffset: readU32(view, 4, littleEndian)
    }
  }
  if (magic === 43) {
    if (header.byteLength < 16) return null
    const offsetSize = readU16(view, 4, littleEndian)
    if (offsetSize !== 8) return null
    return {
      littleEndian,
      bigTiff: true,
      ifdOffset: readU64(view, 8, littleEndian)
    }
  }
  return null
}

type ParsedTag = {
  id: number
  type: number
  count: number
  valueOrOffset: number
}

function parseIfdTags(
  view: DataView,
  sliceBaseOffset: number,
  ifdOffsetInFile: number,
  littleEndian: boolean,
  bigTiff: boolean
): Map<number, ParsedTag> {
  const relIfd = ifdOffsetInFile - sliceBaseOffset
  if (relIfd < 0 || relIfd + (bigTiff ? 8 : 2) > view.byteLength) {
    throw new Error('尾 IFD 切片不足')
  }

  const numTags = bigTiff ? readU64(view, relIfd, littleEndian) : readU16(view, relIfd, littleEndian)
  if (!Number.isFinite(numTags) || numTags <= 0 || numTags > 65535) {
    throw new Error('IFD 标签数量异常')
  }

  const entrySize = bigTiff ? 20 : 12
  const tagStart = relIfd + (bigTiff ? 8 : 2)
  const tags = new Map<number, ParsedTag>()

  for (let i = 0; i < numTags; i += 1) {
    const off = tagStart + i * entrySize
    if (off + entrySize > view.byteLength) {
      throw new Error('IFD 条目超出尾切片')
    }
    const id = readU16(view, off, littleEndian)
    const type = readU16(view, off + 2, littleEndian)
    let count = 0
    let valueOrOffset = 0
    if (bigTiff) {
      count = readU64(view, off + 4, littleEndian)
      valueOrOffset = readU64(view, off + 12, littleEndian)
    } else {
      count = readU32(view, off + 4, littleEndian)
      valueOrOffset = readU32(view, off + 8, littleEndian)
    }
    tags.set(id, { id, type, count, valueOrOffset })
  }
  return tags
}

function tagValueByteSize(type: number, count: number): number {
  const unit = TYPE_SIZES[type]
  if (!unit || !Number.isFinite(count) || count <= 0) return 0
  return unit * count
}

function isInlineTag(type: number, count: number, bigTiff: boolean): boolean {
  const bytes = tagValueByteSize(type, count)
  return bytes > 0 && bytes <= (bigTiff ? 8 : 4)
}

function readTagUint16(tag: ParsedTag, view: DataView, sliceBaseOffset: number, littleEndian: boolean, bigTiff: boolean): number {
  if (tag.type !== 3 || tag.count < 1) throw new Error('缺少 ImageWidth/ImageLength')
  if (isInlineTag(tag.type, tag.count, bigTiff)) return tag.valueOrOffset & 0xffff
  const abs = tag.valueOrOffset
  const rel = abs - sliceBaseOffset
  if (rel < 0 || rel + 2 > view.byteLength) throw new Error('ImageWidth/ImageLength 外部值超出切片')
  return readU16(view, rel, littleEndian)
}

function readTagDoubleArray(
  tag: ParsedTag,
  view: DataView,
  sliceBaseOffset: number,
  littleEndian: boolean,
  bigTiff: boolean,
  expected: number
): number[] {
  if (tag.type !== 12 || tag.count !== expected) {
    throw new Error('ModelPixelScale/ModelTiepoint 格式不符合预期')
  }
  let rel = 0
  if (isInlineTag(tag.type, tag.count, bigTiff)) {
    throw new Error('GeoTIFF 变换参数应为外部 DOUBLE 数组')
  }
  rel = tag.valueOrOffset - sliceBaseOffset
  const bytes = expected * 8
  if (rel < 0 || rel + bytes > view.byteLength) {
    throw new Error('GeoTIFF 变换参数超出尾切片')
  }
  const values: number[] = []
  for (let i = 0; i < expected; i += 1) {
    values.push(readF64(view, rel + i * 8, littleEndian))
  }
  return values
}

function readGeoKeyDirectory(
  tag: ParsedTag,
  view: DataView,
  sliceBaseOffset: number,
  littleEndian: boolean,
  bigTiff: boolean
): Map<number, number> {
  if (tag.type !== 3 || tag.count < 4) return new Map()
  const totalShorts = tag.count
  let rel = 0
  if (isInlineTag(tag.type, tag.count, bigTiff)) {
    throw new Error('GeoKeyDirectory 应为外部 SHORT 数组')
  }
  rel = tag.valueOrOffset - sliceBaseOffset
  const bytes = totalShorts * 2
  if (rel < 0 || rel + bytes > view.byteLength) {
    throw new Error('GeoKeyDirectory 超出尾切片')
  }
  const shorts: number[] = []
  for (let i = 0; i < totalShorts; i += 1) {
    shorts.push(readU16(view, rel + i * 2, littleEndian))
  }
  const numKeys = shorts[3]
  const out = new Map<number, number>()
  for (let i = 0; i < numKeys; i += 1) {
    const base = 4 + i * 4
    if (base + 3 >= shorts.length) break
    const keyId = shorts[base]
    const tiffTagLocation = shorts[base + 1]
    const count = shorts[base + 2]
    const valueOffset = shorts[base + 3]
    if (tiffTagLocation === 0 && count === 1) {
      out.set(keyId, valueOffset)
    }
  }
  return out
}

function resolveEpsgFromGeoKeys(geoKeys: Map<number, number>): number | null {
  const projected = geoKeys.get(GEOKEY_PROJECTED_CRS)
  if (Number.isFinite(projected) && projected! > 0 && projected! < 32767) return projected!
  const geographic = geoKeys.get(GEOKEY_GEOGRAPHIC)
  if (Number.isFinite(geographic) && geographic! > 0 && geographic! < 32767) return geographic!
  return null
}

function bboxFromPixelScaleAndTiepoint(
  width: number,
  height: number,
  scale: number[],
  tiepoint: number[]
): { minX: number; minY: number; maxX: number; maxY: number } {
  const [, , , originX, originY] = tiepoint
  const [scaleX, scaleY] = scale
  const x0 = originX
  const x1 = originX + width * scaleX
  // ModelPixelScale 的 scaleY 为正；行 0 为北向上影像左上角，向下行号增加时 Y 减小（同 GDAL GeoTransform 负 pixel height）
  const yTop = originY
  const yBottom = originY - height * scaleY
  return {
    minX: Math.min(x0, x1),
    minY: Math.min(yTop, yBottom),
    maxX: Math.max(x0, x1),
    maxY: Math.max(yTop, yBottom)
  }
}

function parseTailSlice(
  tailBuffer: ArrayBuffer,
  sliceBaseOffset: number,
  ifdOffsetInFile: number,
  header: TiffHeaderInfo
): GeotiffExtentWorkerResponse {
  const view = new DataView(tailBuffer)
  const tags = parseIfdTags(
    view,
    sliceBaseOffset,
    ifdOffsetInFile,
    header.littleEndian,
    header.bigTiff
  )

  const widthTag = tags.get(256)
  const heightTag = tags.get(257)
  const scaleTag = tags.get(33550)
  const tiepointTag = tags.get(33922)
  const geoKeyTag = tags.get(34735)

  if (!widthTag || !heightTag || !scaleTag || !tiepointTag) {
    throw new Error('尾 IFD 缺少宽高或 GeoTIFF 变换标签')
  }

  const width = readTagUint16(widthTag, view, sliceBaseOffset, header.littleEndian, header.bigTiff)
  const height = readTagUint16(heightTag, view, sliceBaseOffset, header.littleEndian, header.bigTiff)
  const scale = readTagDoubleArray(scaleTag, view, sliceBaseOffset, header.littleEndian, header.bigTiff, 3)
  const tiepoint = readTagDoubleArray(
    tiepointTag,
    view,
    sliceBaseOffset,
    header.littleEndian,
    header.bigTiff,
    6
  )

  const { minX, minY, maxX, maxY } = bboxFromPixelScaleAndTiepoint(width, height, scale, tiepoint)
  if (![minX, minY, maxX, maxY].every((v) => Number.isFinite(v)) || maxX <= minX || maxY <= minY) {
    throw new Error('由尾 IFD 计算的 bbox 无效')
  }

  const geoKeys = geoKeyTag
    ? readGeoKeyDirectory(geoKeyTag, view, sliceBaseOffset, header.littleEndian, header.bigTiff)
    : new Map<number, number>()
  const epsg = resolveEpsgFromGeoKeys(geoKeys)

  if (epsg && LONLAT_EPSG.has(epsg)) {
    return {
      ok: true,
      kind: 'lonlat',
      epsg,
      west: minX,
      south: minY,
      east: maxX,
      north: maxY
    }
  }
  if (epsg && epsg > 0) {
    return {
      ok: true,
      kind: 'projected',
      sourceEpsg: epsg,
      minX,
      minY,
      maxX,
      maxY
    }
  }
  if (looksLikeLonLat(minX, minY, maxX, maxY)) {
    return {
      ok: true,
      kind: 'lonlat',
      epsg: 4326,
      west: minX,
      south: minY,
      east: maxX,
      north: maxY
    }
  }
  throw new Error('尾 IFD 缺少可识别的 EPSG GeoKey')
}

/**
 * 从 File 读取尾 IFD 切片并解析空间范围。
 * @param ifdOffset 由 readTiffIfdOffset 得到的绝对文件偏移
 */
export async function parseGeotiffExtentFromTailIfd(
  file: File,
  headerInfo: TiffHeaderInfo,
  maxTailBytes: number
): Promise<GeotiffExtentWorkerResponse> {
  const ifdOffset = headerInfo.ifdOffset
  if (!Number.isFinite(ifdOffset) || ifdOffset < 0 || ifdOffset >= file.size) {
    return { ok: false, error: 'TIFF IFD 偏移无效' }
  }

  const tailLen = file.size - ifdOffset
  if (tailLen > maxTailBytes) {
    return {
      ok: false,
      error: `尾 IFD 元数据区 ${Math.ceil(tailLen / 1024)}KB 超过探测上限 ${Math.ceil(maxTailBytes / 1024)}KB`
    }
  }

  const tailBuffer = await file.slice(ifdOffset, file.size).arrayBuffer()
  try {
    return parseTailSlice(tailBuffer, ifdOffset, ifdOffset, headerInfo)
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err)
    return { ok: false, error: `尾 IFD 解析失败: ${message}` }
  }
}

/** IFD 落在文件后部、仅读头切片无法覆盖时返回 true */
export function isTailIfdLayout(ifdOffset: number, headProbeMaxBytes: number): boolean {
  return ifdOffset > headProbeMaxBytes
}
