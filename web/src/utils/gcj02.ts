/**
 * WGS84 ↔ GCJ-02（火星坐标）转换。
 *
 * 系统田块数据为 WGS84（SRID 4326），而高德地图瓦片基于 GCJ-02 坐标基准，
 * 直接叠加会导致田块相对底图偏移约 300~500 米。加载几何数据时需将 WGS84
 * 经纬度转换为 GCJ-02，使田块与高德底图对齐。
 */

const A = 6378245.0
const EE = 0.00669342162296594323

function transformLat(x: number, y: number): number {
  let ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x))
  ret += ((20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0) / 3.0
  ret += ((20.0 * Math.sin(y * Math.PI) + 40.0 * Math.sin((y / 3.0) * Math.PI)) * 2.0) / 3.0
  ret += ((160.0 * Math.sin((y / 12.0) * Math.PI) + 320 * Math.sin((y * Math.PI) / 30.0)) * 2.0) / 3.0
  return ret
}

function transformLng(x: number, y: number): number {
  let ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x))
  ret += ((20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0) / 3.0
  ret += ((20.0 * Math.sin(x * Math.PI) + 40.0 * Math.sin((x / 3.0) * Math.PI)) * 2.0) / 3.0
  ret += ((150.0 * Math.sin((x / 12.0) * Math.PI) + 300.0 * Math.sin((x / 30.0) * Math.PI)) * 2.0) / 3.0
  return ret
}

/** 判断是否在中国境外（境外坐标不参与 GCJ-02 偏移） */
function isOutOfChina(lng: number, lat: number): boolean {
  return lng < 72.004 || lng > 137.8347 || lat < 0.8293 || lat > 55.8271
}

/** WGS84 经纬度 → GCJ-02 经纬度 */
export function wgs84ToGcj02(lng: number, lat: number): [number, number] {
  if (!Number.isFinite(lng) || !Number.isFinite(lat)) return [lng, lat]
  if (isOutOfChina(lng, lat)) return [lng, lat]
  const dLat = transformLat(lng - 105.0, lat - 35.0)
  const dLng = transformLng(lng - 105.0, lat - 35.0)
  const radLat = (lat / 180.0) * Math.PI
  let magic = Math.sin(radLat)
  magic = 1 - EE * magic * magic
  const sqrtMagic = Math.sqrt(magic)
  const dLat2 = (dLat * 180.0) / (((A * (1 - EE)) / (magic * sqrtMagic)) * Math.PI)
  const dLng2 = (dLng * 180.0) / ((A / sqrtMagic) * Math.cos(radLat) * Math.PI)
  return [lng + dLng2, lat + dLat2]
}

/**
 * 递归转换 GeoJSON geometry 的 coordinates（Polygon/MultiPolygon），
 * 把每个 [lng, lat] 叶节点从 WGS84 转成 GCJ-02。
 */
export function convertGeojsonCoordsWgs84ToGcj02(coords: any): any {
  if (!Array.isArray(coords)) return coords
  if (coords.length >= 2 && typeof coords[0] === 'number' && typeof coords[1] === 'number') {
    const [lng, lat] = wgs84ToGcj02(coords[0], coords[1])
    return [lng, lat, ...coords.slice(2)]
  }
  return coords.map(convertGeojsonCoordsWgs84ToGcj02)
}
