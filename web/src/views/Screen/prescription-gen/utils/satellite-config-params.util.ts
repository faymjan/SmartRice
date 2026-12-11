/**
 * 卫星处方「基本参数」行（仅卫星业务字段，不依赖 RGB/无人机映射）。
 */
import { FERTILIZER_TYPE_OPTIONS } from '../constants'
import { getStatsBag, isPlainObject } from './result-summary.util'
import {
  formatConfigNumber,
  pickParam,
  pushConfigRow,
  type ConfigParamRow
} from './config-params.shared'

const fertilizerLabel = (value: unknown): string => {
  const raw = String(value || '')
  const hit = FERTILIZER_TYPE_OPTIONS.find((o) => o.value === raw)
  return hit?.label || raw
}

/**
 * @param inputParams 任务创建/编辑时持久化的入参
 * @param summary 成功后的 resultSummary（补全统计中回写的农学参数）
 */
export function getSatelliteConfigParamRows(
  inputParams?: Record<string, unknown> | null,
  summary?: Record<string, unknown> | null
): ConfigParamRow[] {
  const input = isPlainObject(inputParams) ? inputParams : null
  const stats = getStatsBag(summary)
  const top = isPlainObject(summary) ? summary : null
  const rows: ConfigParamRow[] = []

  const dateStart = pickParam(input, null, 'dateStart', 'date_start')
  const dateEnd = pickParam(input, null, 'dateEnd', 'date_end')
  if (dateStart || dateEnd) {
    rows.push({
      label: '影像检索时段',
      value: `${dateStart || '—'} ~ ${dateEnd || '—'}`
    })
  }

  const maxCloud = pickParam(input, null, 'maxCloudCover', 'max_cloud_cover')
  pushConfigRow(rows, '最大云量', maxCloud, (v) => `${formatConfigNumber(v, 0)}%`)

  const targetDate = pickParam(
    input,
    null,
    'targetFertilizationDate',
    'target_fertilization_date'
  )
  pushConfigRow(rows, '目标施肥日', targetDate)

  const maxSceneAge = pickParam(input, null, 'maxSceneAgeDays', 'max_scene_age_days')
  pushConfigRow(rows, '最大景龄', maxSceneAge, (v) => `${formatConfigNumber(v, 0)} 天`)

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

  const rProduct = pickParam(input, null, 'rProduct', 'r_product')
  pushConfigRow(rows, 'R 产品参数', rProduct, (v) => formatConfigNumber(v, 1))

  const cropType = pickParam(input, stats || top, 'cropType', 'crop_type', 'crop_variety')
  pushConfigRow(rows, '作物类型', cropType)

  const indexType = pickParam(top, input, 'index_type', 'indexType')
  pushConfigRow(rows, '主指数', indexType)

  const regionCode = pickParam(input, null, 'regionCode', 'region_code')
  pushConfigRow(rows, '区域代码', regionCode)

  return rows
}
