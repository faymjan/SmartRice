import request from '@/utils/request'
import type { ResponseData } from '../../types'

export type CrsTransformBboxParams = {
  sourceEpsg: number
  targetEpsg?: number
  /** 十进制字符串，避免 IEEE-754 传输精度损失 */
  minX: string
  minY: string
  maxX: string
  maxY: string
}

export type CrsTransformBboxResult = {
  sourceEpsg: number
  targetEpsg: number
  west: string
  south: string
  east: string
  north: string
}

/**
 * PostGIS 包围盒坐标系转换（主线程调用，走 token 拦截器）。
 * 坐标字段请传十进制字符串。
 */
export const transformCrsBbox = (
  data: CrsTransformBboxParams
): Promise<ResponseData<CrsTransformBboxResult>> => {
  return request({
    url: '/business/crs/transform-bbox',
    method: 'POST',
    data
  })
}

/** number → 十进制字符串：优先原生 toString，避免科学计数法；不做额外舍入 */
export function coordToDecimalString(value: number): string {
  if (!Number.isFinite(value)) {
    throw new Error('坐标不是有限数值')
  }
  const raw = String(value)
  if (!/[eE]/.test(raw)) {
    return raw
  }
  // 展开科学计数法，避免 JSON 里出现 1.23e+5
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  const expMatch = abs.toExponential().match(/^(\d(?:\.\d+)?)e([+-]\d+)$/i)
  if (!expMatch) {
    return raw
  }
  const coeff = expMatch[1].replace('.', '')
  const exp = Number(expMatch[2])
  const point = 1 + exp
  if (point <= 0) {
    return `${sign}0.${'0'.repeat(-point)}${coeff}`
  }
  if (point >= coeff.length) {
    return `${sign}${coeff}${'0'.repeat(point - coeff.length)}`
  }
  return `${sign}${coeff.slice(0, point)}.${coeff.slice(point)}`
}
