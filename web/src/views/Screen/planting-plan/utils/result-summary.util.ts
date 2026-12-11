/** 分析结果摘要展示辅助 */

const BASIC_FIELD_LABELS: Record<string, string> = {
  plantingVariety: '栽培品种',
  targetYield: '目标产量',
  actualSowingDate: '播种期',
  actualTransplantDate: '移栽期',
  reportId: '报告编号'
}

/** 算法内部生育阶段键 → 中文名（对齐 generate_full_plan / PDF） */
const GROWTH_STAGE_LABELS: Record<string, string> = {
  seedling: '苗期',
  seedling_emergence: '出苗',
  nursery: '育秧期',
  transplant: '移栽',
  greenup: '返青缓苗',
  tillering: '分蘖期',
  panicle_initiation: '拔节期',
  booting: '孕穗期',
  heading: '抽穗期',
  flowering: '开花期',
  heading_flowering: '抽穗扬花期',
  grain_filling: '灌浆期',
  maturity: '成熟期',
  分蘖期: '分蘖期',
  拔节期: '拔节期',
  孕穗期: '孕穗期',
  抽穗扬花期: '抽穗扬花期',
  灌浆期: '灌浆期',
  成熟期: '成熟期'
}

const STAGE_FIELD_LABELS: Record<string, string> = {
  date: '阶段日期',
  start_date: '开始日期',
  end_date: '结束日期',
  duration_days: '持续天数 (天)',
  '估算LAI': '估算 LAI',
  '累计GDD': '累计 GDD (℃·d)',
  '阶段GDD': '阶段 GDD (℃·d)',
  '管理要点': '管理要点',
  '平均温度_C': '平均温度 (℃)',
  '应激_阶段平均因子': '应激因子',
  lai: 'LAI',
  gdd: 'GDD',
  management: '管理要点',
  avg_temp_C: '平均温度 (℃)',
  stress_factor: '应激因子'
}

const FERT_TOTAL_LABELS: Record<string, string> = {
  '施用量_N_kg每公顷': '氮肥 N (kg/ha)',
  '施用量_P2O5_kg每公顷': '磷肥 P₂O₅ (kg/ha)',
  '施用量_K2O_kg每公顷': '钾肥 K₂O (kg/ha)',
  totals_kg_mu: '合计 (kg/亩)',
  N: '氮肥 N (kg/ha)',
  P2O5: '磷肥 P₂O₅ (kg/ha)',
  K2O: '钾肥 K₂O (kg/ha)',
  总量: '养分总量',
  比例: '分期比例',
  N_P_K_比: 'N:P:K 比',
  'N:P:K': 'N:P:K 比',
  npk_ratio: 'N:P:K 比',
  warnings: '提示',
  区域施肥约束: '区域施肥约束'
}

const FERT_NUTRIENT_ORDER = ['N', 'P2O5', 'K2O'] as const

const FERT_PHASE_LABELS: Record<string, string> = {
  基施: '基肥',
  基肥: '基肥',
  分蘖肥: '分蘖肥',
  穗肥: '穗肥',
  basal: '基肥',
  tillering: '分蘖肥',
  panicle: '穗肥'
}

const FERT_PHASE_ORDER = ['基肥', '基施', 'basal', '分蘖肥', 'tillering', '穗肥', 'panicle']

const WATER_FIELD_LABELS: Record<string, string> = {
  total_irrigation_mm: '全季灌溉需水 (mm)',
  total_mm: '灌溉需水 (mm)',
  irrigation_mm: '灌溉需水 (mm)',
  '灌溉需水_mm': '全季灌溉需水 (mm)',
  rain_total_mm: '总降雨 (mm)',
  total_water_mm: '总水量 (降雨+灌溉, mm)',
  water_use_efficiency_kg_grain_per_mm_ha: '用水效率 WUE (kg粮/mm·ha)',
  mode: '计算模式'
}

const WATER_MODE_LABELS: Record<string, string> = {
  daily_computed: '逐日演算',
  stage_summary: '阶段汇总'
}

/** 各生育阶段灌溉分配（对齐 report_pdf / growth_stage_water） */
const WATER_STAGE_LABELS: Record<string, string> = {
  seedling_stage_mm: '苗期灌溉 (mm)',
  tillering_stage_mm: '分蘖期灌溉 (mm)',
  panicle_stage_mm: '拔节孕穗期灌溉 (mm)',
  heading_stage_mm: '抽穗扬花期灌溉 (mm)',
  grainfill_stage_mm: '灌浆成熟期灌溉 (mm)',
  total_irrigation_mm: '全季合计 (mm)'
}

const WATER_DAILY_COL_LABELS: Record<string, string> = {
  date: '日期',
  ETo_mm: 'ETo (mm)',
  eto_mm: 'ETo (mm)',
  ETc_mm: 'ETc (mm)',
  etc_mm: 'ETc (mm)',
  rain_mm: '降雨 (mm)',
  Re_mm: '有效雨 (mm)',
  effective_rain_mm: '有效雨 (mm)',
  perc_mm: '渗漏 (mm)',
  irr_need_mm: '灌溉需水 (mm)',
  irrigation_need_mm: '灌溉需水 (mm)',
  Kc: 'Kc',
  cum_deficit_mm: '累计缺口 (mm)'
}

export interface WaterDailyColumn {
  key: string
  label: string
}

export interface WaterDailyRow {
  cells: string[]
}

export interface WaterSectionResult {
  totals: { label: string; value: string }[]
  stageRows: { label: string; value: string }[]
  dailyColumns: WaterDailyColumn[]
  dailyRows: WaterDailyRow[]
  note?: string
}

export function resolveGrowthStageTitle(key: string): string {
  const trimmed = key.trim()
  if (!trimmed) return key
  if (GROWTH_STAGE_LABELS[trimmed]) return GROWTH_STAGE_LABELS[trimmed]
  if (/[\u4e00-\u9fff]/.test(trimmed)) return trimmed
  return trimmed
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

export function resolveStageFieldLabel(key: string): string {
  return STAGE_FIELD_LABELS[key] || key
}

export function resolveFertPhaseTitle(key: string): string {
  return FERT_PHASE_LABELS[key] || key
}

export function resolveWaterFieldLabel(key: string): string {
  return WATER_FIELD_LABELS[key] || WATER_STAGE_LABELS[key] || key
}

export function resolveWaterModeLabel(mode: unknown): string {
  if (mode == null || mode === '') return '-'
  const text = String(mode)
  return WATER_MODE_LABELS[text] || text
}

export function resolveFieldLabel(key: string, section?: 'basic' | 'fert' | 'water'): string {
  if (section === 'fert') return FERT_TOTAL_LABELS[key] || key
  if (section === 'water') return resolveWaterFieldLabel(key)
  return BASIC_FIELD_LABELS[key] || key
}

export function formatSummaryScalar(value: unknown, key?: string): string {
  if (value == null || value === '') return '-'
  if (key === 'targetYield' && typeof value === 'number') {
    return `${value} kg/亩`
  }
  if (typeof value === 'number') {
    return Number.isInteger(value) ? String(value) : value.toFixed(2)
  }
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (typeof value === 'string') return value
  if (Array.isArray(value)) {
    return value.map((item) => formatSummaryScalar(item)).join('、') || '-'
  }
  return String(value)
}

export function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value != null && typeof value === 'object' && !Array.isArray(value)
}

export function flattenEntries(
  obj: Record<string, unknown> | undefined | null,
  section?: 'fert' | 'water'
): { label: string; value: string }[] {
  if (!obj) return []
  return Object.entries(obj)
    .filter(([, v]) => v != null && v !== '')
    .map(([key, value]) => ({
      label: resolveFieldLabel(key, section),
      value: isPlainObject(value) || Array.isArray(value)
        ? JSON.stringify(value)
        : formatSummaryScalar(value, key)
    }))
}

export function getBasicSummaryRows(summary: Record<string, unknown>) {
  const keys = ['plantingVariety', 'targetYield', 'actualSowingDate', 'actualTransplantDate', 'reportId']
  return keys
    .filter((key) => summary[key] != null && summary[key] !== '')
    .map((key) => ({
      label: resolveFieldLabel(key, 'basic'),
      value: formatSummaryScalar(summary[key], key)
    }))
}

export function getGrowthStageBlocks(stages: unknown): { title: string; rows: { label: string; value: string }[] }[] {
  if (!isPlainObject(stages)) return []
  return Object.entries(stages).map(([title, raw]) => {
    if (isPlainObject(raw)) {
      return {
        title: resolveGrowthStageTitle(title),
        rows: Object.entries(raw).map(([k, v]) => ({
          label: resolveStageFieldLabel(k),
          value: formatSummaryScalar(v)
        }))
      }
    }
    return {
      title: resolveGrowthStageTitle(title),
      rows: [{ label: '说明', value: formatSummaryScalar(raw) }]
    }
  })
}

export interface FertilizerSectionResult {
  totals: { label: string; value: string }[]
  ratios: { label: string; value: string }[]
  npkRatio: string
  warnings: string[]
  constraintRows: { label: string; value: string }[]
  phases: { title: string; rows: { label: string; value: string }[] }[]
}

const emptyFertilizerSections = (): FertilizerSectionResult => ({
  totals: [],
  ratios: [],
  npkRatio: '',
  warnings: [],
  constraintRows: [],
  phases: []
})

const formatNutrientAmount = (value: unknown): string => {
  if (value == null || value === '') return '-'
  const num = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(num)) return formatSummaryScalar(value)
  return Number.isInteger(num) ? String(num) : num.toFixed(1)
}

const formatRatioPercent = (value: unknown): string => {
  if (value == null || value === '') return '-'
  const num = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(num)) return formatSummaryScalar(value)
  const pct = Math.abs(num) <= 1.0001 ? num * 100 : num
  return `${Number.isInteger(pct) ? pct : pct.toFixed(1)}%`
}

const collectWarningTexts = (value: unknown, bucket: string[]) => {
  if (value == null || value === '') return
  if (typeof value === 'string') {
    const text = value.trim()
    if (text && !bucket.includes(text)) bucket.push(text)
    return
  }
  if (Array.isArray(value)) {
    value.forEach((item) => collectWarningTexts(item, bucket))
    return
  }
  if (isPlainObject(value)) {
    Object.values(value).forEach((item) => collectWarningTexts(item, bucket))
  }
}

const FERT_NUTRIENT_BASE_LABELS: Record<string, string> = {
  N: '氮肥 N',
  P2O5: '磷肥 P₂O₅',
  K2O: '钾肥 K₂O',
  '施用量_N_kg每公顷': '氮肥 N',
  '施用量_P2O5_kg每公顷': '磷肥 P₂O₅',
  '施用量_K2O_kg每公顷': '钾肥 K₂O'
}

const expandNutrientMap = (
  obj: Record<string, unknown>,
  unit = 'kg/ha'
): { label: string; value: string }[] => {
  const rows: { label: string; value: string }[] = []
  const seen = new Set<string>()
  const labelOf = (key: string) => {
    const base = FERT_NUTRIENT_BASE_LABELS[key] || resolveFieldLabel(key, 'fert')
    return `${base} (${unit})`
  }
  for (const key of FERT_NUTRIENT_ORDER) {
    if (obj[key] == null || obj[key] === '') continue
    rows.push({
      label: labelOf(key),
      value: formatNutrientAmount(obj[key])
    })
    seen.add(key)
  }
  for (const [key, value] of Object.entries(obj)) {
    if (seen.has(key) || value == null || value === '') continue
    if (key === 'totals_kg_mu') continue
    if (isPlainObject(value) || Array.isArray(value)) continue
    rows.push({
      label: labelOf(key),
      value: formatNutrientAmount(value)
    })
  }
  return rows
}

const expandRatioMap = (obj: Record<string, unknown>): { label: string; value: string }[] => {
  const rows: { label: string; value: string }[] = []
  const seen = new Set<string>()
  for (const key of FERT_PHASE_ORDER) {
    if (obj[key] == null || obj[key] === '') continue
    rows.push({
      label: resolveFertPhaseTitle(key),
      value: formatRatioPercent(obj[key])
    })
    seen.add(key)
  }
  for (const [key, value] of Object.entries(obj)) {
    if (seen.has(key) || value == null || value === '') continue
    rows.push({
      label: resolveFertPhaseTitle(key),
      value: formatRatioPercent(value)
    })
  }
  return rows
}

const expandRegionalConstraint = (
  raw: Record<string, unknown>,
  warnings: string[]
): { label: string; value: string }[] => {
  const rows: { label: string; value: string }[] = []
  if (raw.region != null && raw.region !== '') {
    rows.push({ label: '约束区域', value: formatSummaryScalar(raw.region) })
  }
  if (typeof raw.enabled === 'boolean') {
    rows.push({ label: '是否启用', value: raw.enabled ? '是' : '否' })
  }
  if (isPlainObject(raw.caps_kg_ha)) {
    expandNutrientMap(raw.caps_kg_ha as Record<string, unknown>, 'kg/ha').forEach((row) => {
      rows.push({ label: `上限 · ${row.label}`, value: row.value })
    })
  }
  if (isPlainObject(raw.caps_kg_mu)) {
    expandNutrientMap(raw.caps_kg_mu as Record<string, unknown>, 'kg/亩').forEach((row) => {
      rows.push({ label: `上限 · ${row.label}`, value: row.value })
    })
  }
  collectWarningTexts(raw.notes, warnings)
  collectWarningTexts(raw.warnings, warnings)
  return rows
}

const buildPhaseBlocks = (
  phaseSplit: Record<string, unknown>
): { title: string; rows: { label: string; value: string }[] }[] => {
  const entries = Object.entries(phaseSplit)
  const ordered: [string, unknown][] = []
  const seen = new Set<string>()
  for (const key of FERT_PHASE_ORDER) {
    if (!(key in phaseSplit)) continue
    ordered.push([key, phaseSplit[key]])
    seen.add(key)
  }
  for (const [key, value] of entries) {
    if (seen.has(key)) continue
    ordered.push([key, value])
  }

  return ordered.map(([title, raw]) => ({
    title: resolveFertPhaseTitle(title),
    rows: isPlainObject(raw)
      ? expandNutrientMap(raw as Record<string, unknown>)
      : [{ label: '用量', value: formatSummaryScalar(raw) }]
  }))
}

/** 结构化肥料摘要（兼容 recommendations.fertilizer_plan 中文键与 tables totals/phase_split） */
export function getFertilizerSections(summary: Record<string, unknown>): FertilizerSectionResult {
  const plan = summary.fertilizerPlan
  if (!isPlainObject(plan)) return emptyFertilizerSections()

  const result = emptyFertilizerSections()
  const warnings: string[] = []

  const totalsSource = isPlainObject(plan.totals)
    ? (plan.totals as Record<string, unknown>)
    : isPlainObject(plan.总量)
      ? (plan.总量 as Record<string, unknown>)
      : null

  if (totalsSource) {
    result.totals = expandNutrientMap(totalsSource)
    if (isPlainObject(totalsSource.totals_kg_mu)) {
      expandNutrientMap(totalsSource.totals_kg_mu as Record<string, unknown>, 'kg/亩').forEach((row) => {
        result.totals.push(row)
      })
    } else if (totalsSource.totals_kg_mu != null && totalsSource.totals_kg_mu !== '') {
      result.totals.push({
        label: resolveFieldLabel('totals_kg_mu', 'fert'),
        value: formatSummaryScalar(totalsSource.totals_kg_mu)
      })
    }
  } else {
    // 旧扁平 totals：施用量_N_kg每公顷 等
    for (const key of [
      '施用量_N_kg每公顷',
      '施用量_P2O5_kg每公顷',
      '施用量_K2O_kg每公顷',
      'N',
      'P2O5',
      'K2O'
    ]) {
      if (plan[key] == null || plan[key] === '') continue
      if (isPlainObject(plan[key]) || Array.isArray(plan[key])) continue
      result.totals.push({
        label: resolveFieldLabel(key, 'fert'),
        value: formatNutrientAmount(plan[key])
      })
    }
  }

  const ratioSource = isPlainObject(plan.比例)
    ? (plan.比例 as Record<string, unknown>)
    : isPlainObject(plan.ratios)
      ? (plan.ratios as Record<string, unknown>)
      : null
  if (ratioSource) {
    result.ratios = expandRatioMap(ratioSource)
  }

  const npkRaw = plan.N_P_K_比 ?? plan['N:P:K'] ?? plan.npk_ratio ?? plan.npkRatio
  if (npkRaw != null && npkRaw !== '' && !isPlainObject(npkRaw) && !Array.isArray(npkRaw)) {
    result.npkRatio = formatSummaryScalar(npkRaw)
  }

  collectWarningTexts(plan.warnings, warnings)
  collectWarningTexts(plan.提示, warnings)

  const constraintRaw = plan.区域施肥约束 ?? plan.regional_constraint ?? plan.regionConstraint
  if (isPlainObject(constraintRaw)) {
    result.constraintRows = expandRegionalConstraint(constraintRaw as Record<string, unknown>, warnings)
  }

  const phaseSplit = isPlainObject(plan.phase_split)
    ? (plan.phase_split as Record<string, unknown>)
    : isPlainObject(plan.阶段拆分)
      ? (plan.阶段拆分 as Record<string, unknown>)
      : null
  if (phaseSplit) {
    result.phases = buildPhaseBlocks(phaseSplit)
  }

  result.warnings = warnings
  return result
}

export function getWaterRows(summary: Record<string, unknown>) {
  return getWaterSections(summary).totals
}

const WATER_STAGE_ORDER = [
  'seedling_stage_mm',
  'tillering_stage_mm',
  'panicle_stage_mm',
  'heading_stage_mm',
  'grainfill_stage_mm',
  'total_irrigation_mm'
]

const WATER_DAILY_COL_ORDER = [
  'date',
  'ETc_mm',
  'etc_mm',
  'rain_mm',
  'Re_mm',
  'effective_rain_mm',
  'perc_mm',
  'irr_need_mm',
  'irrigation_need_mm'
]

const pickWaterTotalIrrigation = (water: Record<string, unknown>): unknown => {
  const gsw = water.growth_stage_water
  if (isPlainObject(gsw) && gsw.total_irrigation_mm != null) {
    return gsw.total_irrigation_mm
  }
  return water.total_irrigation_mm ?? water['灌溉需水_mm']
}

/** 结构化水分摘要（对齐 PDF 第六节 + 第十节逐日表） */
export function getWaterSections(summary: Record<string, unknown>): WaterSectionResult {
  const empty: WaterSectionResult = {
    totals: [],
    stageRows: [],
    dailyColumns: [],
    dailyRows: []
  }

  const water = summary.waterManagement
  if (!isPlainObject(water)) return empty

  const totals: { label: string; value: string }[] = []
  const totalIrr = pickWaterTotalIrrigation(water)
  if (totalIrr != null && totalIrr !== '') {
    totals.push({
      label: '全季灌溉需水 (mm)',
      value: formatSummaryScalar(totalIrr)
    })
  }

  if (water.mode != null && water.mode !== '') {
    totals.push({
      label: '计算模式',
      value: resolveWaterModeLabel(water.mode)
    })
  }

  const rainTotal =
    summary.rain_total_mm ??
    (isPlainObject(summary.weatherDigest) ? (summary.weatherDigest as Record<string, unknown>).rain_total_mm : null)
  if (rainTotal != null && rainTotal !== '') {
    totals.push({
      label: '总降雨 (mm)',
      value: formatSummaryScalar(rainTotal)
    })
  }

  const envMetrics = isPlainObject(summary.environmentMetrics)
    ? (summary.environmentMetrics as Record<string, unknown>)
    : null
  if (envMetrics?.total_water_mm != null) {
    totals.push({
      label: '总水量 (降雨+灌溉, mm)',
      value: formatSummaryScalar(envMetrics.total_water_mm)
    })
  }
  if (envMetrics?.water_use_efficiency_kg_grain_per_mm_ha != null) {
    totals.push({
      label: '用水效率 WUE (kg粮/mm·ha)',
      value: formatSummaryScalar(envMetrics.water_use_efficiency_kg_grain_per_mm_ha)
    })
  }

  const totalIrrNum = typeof totalIrr === 'number' ? totalIrr : Number(totalIrr)
  let note: string | undefined
  if (Number.isFinite(totalIrrNum) && Math.abs(totalIrrNum) < 1e-9) {
    note =
      rainTotal != null
        ? `本季降雨充足，无需额外灌溉（降雨总量 ${formatSummaryScalar(rainTotal)} mm）`
        : '本季灌溉需求为 0 mm；如需判读依据，请补充降雨总量数据。'
  } else if (water.mode === 'stage_summary' && !Array.isArray(water.daily)) {
    note = '本报告使用阶段汇总模式；开启 strict_weather 并提供逐日气象后可展示逐日明细。'
  }

  const stageRows: { label: string; value: string }[] = []
  const gsw = water.growth_stage_water
  if (isPlainObject(gsw)) {
    const seen = new Set<string>()
    for (const key of WATER_STAGE_ORDER) {
      if (gsw[key] == null || gsw[key] === '') continue
      stageRows.push({
        label: resolveWaterFieldLabel(key),
        value: formatSummaryScalar(gsw[key])
      })
      seen.add(key)
    }
    for (const [key, value] of Object.entries(gsw)) {
      if (seen.has(key) || value == null || value === '') continue
      stageRows.push({
        label: resolveWaterFieldLabel(key),
        value: formatSummaryScalar(value)
      })
    }
  }

  const dailyRaw = Array.isArray(water.daily) ? water.daily : []
  const dailyColumns: WaterDailyColumn[] = []
  const dailyRows: WaterDailyRow[] = []

  if (dailyRaw.length) {
    const sample = dailyRaw.find((row) => isPlainObject(row)) as Record<string, unknown> | undefined
    const colKeys = WATER_DAILY_COL_ORDER.filter((key) => sample && key in sample)
    for (const key of colKeys) {
      dailyColumns.push({
        key,
        label: WATER_DAILY_COL_LABELS[key] || key
      })
    }

    const previewLimit = 8
    for (const row of dailyRaw.slice(0, previewLimit)) {
      if (!isPlainObject(row)) continue
      dailyRows.push({
        cells: colKeys.map((key) => formatSummaryScalar(row[key]))
      })
    }
  }

  return { totals, stageRows, dailyColumns, dailyRows, note }
}

export interface GrowthTimelineItem {
  key: string
  label: string
  duration: string
  stageType: string
  desc: string
  sortKey: number
  isCurrent?: boolean
  isPassed?: boolean
}

const parseStageDate = (value: unknown): number | null => {
  if (value == null || value === '') return null
  const text = String(value).trim().slice(0, 10)
  const ts = Date.parse(text)
  return Number.isFinite(ts) ? ts : null
}

const buildStageDurationText = (raw: Record<string, unknown>): string => {
  const start = raw.start_date ?? raw.startDate ?? raw.date
  const end = raw.end_date ?? raw.endDate
  const startText = start != null ? String(start).slice(0, 10) : ''
  const endText = end != null ? String(end).slice(0, 10) : ''
  if (startText && endText) return `${startText} ~ ${endText}`
  if (startText) return startText
  const days = raw.duration_days ?? raw.durationDays
  if (days != null && days !== '') return `约 ${days} 天`
  return '-'
}

const buildStageDesc = (raw: Record<string, unknown>): string => {
  const parts: string[] = []
  const management = raw['管理要点'] ?? raw.management
  if (management != null && management !== '') {
    parts.push(String(management))
  }
  const gdd = raw['累计GDD'] ?? raw.gdd
  if (gdd != null && gdd !== '') {
    parts.push(`累计 GDD ${formatSummaryScalar(gdd)}`)
  }
  const lai = raw['估算LAI'] ?? raw.lai
  if (lai != null && lai !== '') {
    parts.push(`LAI ${formatSummaryScalar(lai)}`)
  }
  return parts.join(' · ') || '—'
}

/** 将 result_summary.growthStages 转为时间轴条目（按日期排序） */
export function buildGrowthTimelineItems(
  stages: unknown,
  referenceDate: Date = new Date()
): GrowthTimelineItem[] {
  if (!isPlainObject(stages)) return []

  const refTs = referenceDate.getTime()
  const items = Object.entries(stages).map(([key, raw]) => {
    const data = isPlainObject(raw) ? raw : {}
    const startTs =
      parseStageDate(data.start_date ?? data.startDate ?? data.date) ??
      Number.MAX_SAFE_INTEGER
    const endTs = parseStageDate(data.end_date ?? data.endDate) ?? startTs
    const stageType =
      data.stage_type != null
        ? String(data.stage_type)
        : data['阶段类型'] != null
          ? String(data['阶段类型'])
          : '生育阶段'

    return {
      key,
      label: resolveGrowthStageTitle(key),
      duration: buildStageDurationText(data),
      stageType,
      desc: buildStageDesc(data),
      sortKey: startTs,
      endTs
    }
  })

  items.sort((a, b) => a.sortKey - b.sortKey)

  let currentIndex = items.length - 1
  for (let i = 0; i < items.length; i += 1) {
    const item = items[i] as GrowthTimelineItem & { endTs: number }
    if (refTs < item.sortKey) {
      currentIndex = Math.max(0, i - 1)
      break
    }
    if (refTs >= item.sortKey && refTs <= (item.endTs || item.sortKey)) {
      currentIndex = i
      break
    }
  }

  return items.map((item, index) => {
    const { endTs: _end, ...rest } = item as GrowthTimelineItem & { endTs: number }
    return {
      ...rest,
      isCurrent: index === currentIndex,
      isPassed: index < currentIndex
    }
  })
}
