/**
 * RGB 处方「基本参数」行（仅 RGB 业务字段，不依赖卫星/无人机映射）。
 */
import { FERTILIZER_TYPE_OPTIONS } from '../constants'
import { getStatsBag, isPlainObject } from './result-summary.util'
import {
  formatConfigNumber,
  pickParam,
  pushConfigRow,
  type ConfigParamRow
} from './config-params.shared'

const CLASSIFICATION_LABELS: Record<string, string> = {
  quantile: '分位数',
  kmeans: 'K-Means',
  equal_interval: '等间隔'
}

const VEG_INDEX_LABELS: Record<string, string> = {
  auto: '自动',
  exg: 'ExG',
  vari: 'VARI',
  rb: 'R-B',
  'r-b': 'R-B'
}

const fertilizerLabel = (value: unknown): string => {
  const raw = String(value || '')
  const hit = FERTILIZER_TYPE_OPTIONS.find((o) => o.value === raw)
  return hit?.label || raw
}

/**
 * @param inputParams 任务创建/编辑时持久化的入参
 * @param summary 成功后的 resultSummary（用于补全算法侧实际生效值，如 x_mode）
 */
export function getRgbConfigParamRows(
  inputParams?: Record<string, unknown> | null,
  summary?: Record<string, unknown> | null
): ConfigParamRow[] {
  const input = isPlainObject(inputParams) ? inputParams : null
  const stats = getStatsBag(summary)
  const top = isPlainObject(summary) ? summary : null
  const rows: ConfigParamRow[] = []

  const ns = pickParam(input, stats || top, 'ns', 'Ns')
  pushConfigRow(rows, '目标施氮 Ns', ns, (v) => `${formatConfigNumber(v, 1)} kg N/ha`)

  const dat = pickParam(input, stats || top, 'dat', 'DAT')
  pushConfigRow(rows, '移栽后天数 DAT', dat, (v) => `${formatConfigNumber(v, 0)} 天`)

  const fertilizerType = pickParam(
    input,
    stats || top,
    'fertilizerType',
    'fertilizer_type'
  )
  pushConfigRow(rows, '肥料类型', fertilizerType, fertilizerLabel)

  const nitrogenPercent = pickParam(
    input,
    stats || top,
    'nitrogenPercent',
    'nitrogen_percent'
  )
  pushConfigRow(rows, '肥料含氮率', nitrogenPercent, (v) => `${formatConfigNumber(v, 0)}%`)

  const levels = pickParam(input, stats || top, 'levels')
  pushConfigRow(rows, '分级数', levels, (v) => String(formatConfigNumber(v, 0)))

  const classificationMode = pickParam(
    input,
    null,
    'classificationMode',
    'classification_mode'
  )
  pushConfigRow(
    rows,
    '分类方式',
    classificationMode,
    (v) => CLASSIFICATION_LABELS[String(v)] || String(v)
  )

  const vegIndexMode = pickParam(input, null, 'vegIndexMode', 'veg_index_mode')
  pushConfigRow(
    rows,
    '植被指数模式',
    vegIndexMode,
    (v) => VEG_INDEX_LABELS[String(v).toLowerCase()] || String(v)
  )

  const bandOrder = pickParam(input, null, 'bandOrder', 'band_order')
  pushConfigRow(rows, '波段顺序', bandOrder)

  const cropType = pickParam(input, stats || top, 'cropType', 'crop_type', 'crop_variety')
  pushConfigRow(rows, '作物类型', cropType)

  // 算法侧实际生效（通常不在创建表单，但写在 metadata）
  const xMode = pickParam(top, stats, 'x_mode', 'xMode')
  pushConfigRow(rows, '指数组合 x_mode', xMode)

  const pncScale = pickParam(top, stats, 'pnc_scale', 'pncScale')
  pushConfigRow(rows, 'PNC 缩放系数', pncScale, (v) => formatConfigNumber(v, 1))

  return rows
}
