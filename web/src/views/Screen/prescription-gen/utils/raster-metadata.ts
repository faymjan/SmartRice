import { fromBlob } from 'geotiff'

export type RasterMetadata = {
  width: number
  height: number
  bands: number
  crs: string
  extent: string
  resolution: string
}

const isFiniteNumber = (value: unknown) => Number.isFinite(Number(value))

const resolveEpsg = (geoKeys: Record<string, unknown> | undefined) => {
  const projected = Number(geoKeys?.ProjectedCSTypeGeoKey)
  if (isFiniteNumber(projected) && projected > 0 && projected < 32767) return projected
  const geographic = Number(geoKeys?.GeographicTypeGeoKey)
  if (isFiniteNumber(geographic) && geographic > 0 && geographic < 32767) return geographic
  return null
}

const formatCoordinate = (value: number) =>
  Math.abs(value) >= 1000 ? value.toFixed(2) : value.toFixed(6)

export async function inspectRasterMetadata(file: Blob): Promise<RasterMetadata> {
  const tiff = await fromBlob(file)
  const image = await tiff.getImage()
  const bbox = image.getBoundingBox().map(Number)
  const resolution = image.getResolution().map((value) => Math.abs(Number(value)))
  const epsg = resolveEpsg(image.getGeoKeys?.() as Record<string, unknown> | undefined)

  return {
    width: image.getWidth(),
    height: image.getHeight(),
    bands: image.getSamplesPerPixel(),
    crs: epsg ? `EPSG:${epsg}` : '未识别',
    extent:
      bbox.length >= 4 && bbox.every(isFiniteNumber)
        ? `${formatCoordinate(bbox[0])}, ${formatCoordinate(bbox[1])} → ${formatCoordinate(bbox[2])}, ${formatCoordinate(bbox[3])}`
        : '未识别',
    resolution:
      resolution.length >= 2 && resolution.slice(0, 2).every(isFiniteNumber)
        ? `${resolution[0].toFixed(4)} × ${resolution[1].toFixed(4)}`
        : '未识别'
  }
}
