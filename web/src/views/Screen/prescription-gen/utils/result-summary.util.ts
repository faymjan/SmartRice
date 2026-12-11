/** 处方结果摘要展示辅助（卫星 + RGB） */

export type SummaryRow = { label: string; value: string }

export type LegendZone = {
  id?: number | string
  name?: string
  label?: string
  color?: string
  rate?: number
  unit?: string
  percent?: number
}

export type IndexStatCard = {
  key: string
  title: string
  min?: string
  max?: string
  mean?: string
  unit?: string
}

export type ThematicItem = {
  key: string
  title: string
  artifactName: string
}

const MODE_LABELS: Record<string, string> = {
  quantitative: '定量处方',
  qualitative: '定性处方',
  rgb: 'RGB 处方'
}

const DOSE_UNIT = 'kg/ha'
const DEFAULT_ZONE_COLORS = ['#38A800', '#8BD100', '#FFFF00', '#FF8000', '#FF0000']

const THEMATIC_CATALOG: ThematicItem[] = [
  { key: 'fertilizer', title: '处方施肥专题图', artifactName: 'fertilizer_thematic_rgb.png' },
  { key: 'agb', title: 'AGB 地上部生物量', artifactName: 'agb_thematic_rgb.png' },
  { key: 'pnc', title: 'PNC 植株含氮量', artifactName: 'pnc_thematic_rgb.png' },
  { key: 'nni', title: 'NNI 氮营养指数', artifactName: 'nni_thematic_rgb.png' },
  { key: 'cluster', title: '聚类分区专题图', artifactName: 'cluster_thematic_rgb.png' }
]

const formatNumber = (value: unknown, digits = 2): string => {
  const num = Number(value)
  if (!Number.isFinite(num)) return String(value ?? '—')
  return num.toFixed(digits)
}

export const isPlainObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

export const getStatsBag = (summary?: Record<string, unknown> | null): Record<string, unknown> | null => {
  if (!summary) return null
  if (isPlainObject(summary.stats)) return summary.stats
  if (isPlainObject(summary.statistics)) return summary.statistics
  return null
}

const cleanProgressMessage = (message: string): string => {
  return message
    .replace(/，正在渲染结果\.\.\.?/g, '')
    .replace(/正在渲染结果\.\.\.?/g, '')
    .trim()
}

const hasDoseLabel = (label: string): boolean => /kg\s*\/\s*ha|kg\s*\/\s*亩/i.test(label)

const enrichZoneLabel = (zone: LegendZone, idx: number, rates: number[], unit: string): LegendZone => {
  const rateFromZone = zone.rate != null && Number.isFinite(Number(zone.rate)) ? Number(zone.rate) : undefined
  const rate = rateFromZone ?? (Number.isFinite(rates[idx]) ? rates[idx] : undefined)
  const zoneUnit = zone.unit || unit
  let label = String(zone.label || zone.name || `等级${idx + 1}`)
  if (rate != null && !hasDoseLabel(label)) {
    // 保留原档名（低/中/高），避免改成「等级N」
    const base = String(zone.label || zone.name || `等级${idx + 1}`).trim() || `等级${idx + 1}`
    label = `${base} · ${formatNumber(rate, 1)} ${zoneUnit}`
  }
  return {
    ...zone,
    id: zone.id ?? idx + 1,
    color: zone.color || DEFAULT_ZONE_COLORS[idx % DEFAULT_ZONE_COLORS.length],
    rate,
    unit: zoneUnit,
    label
  }
}

/** 从卫星 execution_layer / legend_config 提取 kg/ha 代表值（内部 kg/mu×15） */
const satelliteRatesKgHa = (summary?: Record<string, unknown> | null): number[] => {
  if (!summary) return []
  const layer = (summary.execution_layer ?? summary.executionLayer) as Record<string, unknown> | undefined
  const ratesRaw = layer?.zone_rates ?? layer?.zoneRates
  if (isPlainObject(ratesRaw)) {
    const keys = Object.keys(ratesRaw).sort((a, b) => Number(a) - Number(b))
    const vals = keys
      .map((k) => Number((ratesRaw as Record<string, unknown>)[k]))
      .filter((n) => Number.isFinite(n))
      .map((mu) => mu * 15)
    if (vals.length) return vals
  }
  const legend = (summary.legend_config ?? summary.legendConfig) as Record<string, unknown> | undefined
  const zones = legend?.zones
  if (Array.isArray(zones)) {
    return zones
      .map((z) => {
        if (!isPlainObject(z)) return NaN
        const r = Number(z.rate)
        return Number.isFinite(r) ? r : NaN
      })
      .filter((n) => Number.isFinite(n))
  }
  return []
}

const buildZonesFromRates = (rates: number[], unit: string, percents?: Record<string, unknown>): LegendZone[] =>
  rates.map((rate, idx) => {
    const percentRaw = percents?.[String(idx)] ?? percents?.[idx]
    const percent = percentRaw != null && Number.isFinite(Number(percentRaw)) ? Number(percentRaw) : undefined
    return {
      id: idx + 1,
      label: `等级${idx + 1} · ${formatNumber(rate, 1)} ${unit}`,
      color: DEFAULT_ZONE_COLORS[idx % DEFAULT_ZONE_COLORS.length],
      rate: Number(rate),
      unit,
      percent
    }
  })

export const getBasicSummaryRows = (
  summary?: Record<string, unknown> | null,
  task?: { executionMode?: string; selectedSceneId?: string; totalArea?: number; fieldCount?: number } | null
): SummaryRow[] => {
  const rows: SummaryRow[] = []
  const stats = getStatsBag(summary)
  const mode = String(summary?.mode || task?.executionMode || '').trim()
  if (mode) rows.push({ label: '执行模式', value: MODE_LABELS[mode] || mode })

  const message = summary?.message
  if (typeof message === 'string' && message.trim()) {
    rows.push({ label: '结果说明', value: cleanProgressMessage(message) })
  }

  // Ns / DAT / 肥料 / 作物等配置项由各算法「基本参数」Tab 独立组装，避免与摘要耦合

  if (task?.fieldCount != null && Number(task.fieldCount) > 0) {
    rows.push({ label: '关联田块', value: `${task.fieldCount} 块` })
  }

  const actualMu = stats?.actual_area_mu ?? stats?.actualAreaMu
  const areaHa = stats?.total_area_ha ?? stats?.totalAreaHa
  if (actualMu != null && Number.isFinite(Number(actualMu)) && Number(actualMu) > 0) {
    rows.push({ label: '总面积', value: `${formatNumber(actualMu, 2)} 亩` })
  } else if (areaHa != null && Number.isFinite(Number(areaHa)) && Number(areaHa) > 0) {
    rows.push({
      label: '总面积',
      value: `${formatNumber(Number(areaHa) * 15, 2)} 亩（${formatNumber(areaHa, 3)} ha）`
    })
  } else if (task?.totalArea != null && Number(task.totalArea) > 0) {
    rows.push({ label: '总面积', value: `${formatNumber(Number(task.totalArea) / 666.667, 2)} 亩` })
  }

  const sceneId = task?.selectedSceneId
  if (sceneId) rows.push({ label: '选用影像', value: sceneId })

  return rows
}

export const getSceneMetadataRows = (summary?: Record<string, unknown> | null): SummaryRow[] => {
  const scene = summary?.scene_metadata ?? summary?.sceneMetadata
  if (!isPlainObject(scene)) return []
  const rows: SummaryRow[] = []
  if (scene.id) rows.push({ label: '景 ID', value: String(scene.id) })
  if (scene.shoot_date ?? scene.shootDate) {
    rows.push({ label: '成像时间', value: String(scene.shoot_date ?? scene.shootDate) })
  }
  if (scene.cloud_cover != null || scene.cloudCover != null) {
    rows.push({
      label: '云量',
      value: `${formatNumber(scene.cloud_cover ?? scene.cloudCover, 1)}%`
    })
  }
  if (scene.scene_age_days != null || scene.sceneAgeDays != null) {
    rows.push({
      label: '景龄',
      value: `${scene.scene_age_days ?? scene.sceneAgeDays} 天`
    })
  }
  return rows
}

export const getStatisticsRows = (summary?: Record<string, unknown> | null): SummaryRow[] => {
  const stats = getStatsBag(summary)
  if (!stats) return []
  const rows: SummaryRow[] = []

  if (stats.mean != null) rows.push({ label: '均值', value: formatNumber(stats.mean) })
  if (stats.min != null) rows.push({ label: '最小值', value: formatNumber(stats.min) })
  if (stats.max != null) rows.push({ label: '最大值', value: formatNumber(stats.max) })
  if (stats.std != null) rows.push({ label: '标准差', value: formatNumber(stats.std) })

  // RGB 算法侧单位为 kg/ha
  if (stats.mean_f != null) rows.push({ label: '施肥均值', value: `${formatNumber(stats.mean_f)} ${DOSE_UNIT}` })
  if (stats.min_f != null) rows.push({ label: '施肥最小', value: `${formatNumber(stats.min_f)} ${DOSE_UNIT}` })
  if (stats.max_f != null) rows.push({ label: '施肥最大', value: `${formatNumber(stats.max_f)} ${DOSE_UNIT}` })

  const levels = stats.levels
  if (levels != null) rows.push({ label: '分级数', value: String(levels) })

  // Canonical M3M legacy level_rates are kg/mu. Prefer the explicitly
  // unit-qualified execution rates, just as the published WMS legend does.
  const doseControl = isPlainObject(stats.dose_control) ? stats.dose_control : null
  const execution = isPlainObject(doseControl?.actual_execution) ? doseControl.actual_execution : null
  const explicitRates = execution?.level_rates_kg_ha
  const levelRates = Array.isArray(explicitRates) && explicitRates.length
    ? explicitRates : stats.level_rates ?? stats.levelRates
  if (Array.isArray(levelRates) && levelRates.length) {
    rows.push({
      label: '各级施肥量',
      value: levelRates.map((v) => formatNumber(v, 1)).join(' / ') + ` ${DOSE_UNIT}`
    })
  }

  const totalMass =
    stats.total_fertilizer_mass_area_weighted_kg ?? stats.totalFertilizerMassAreaWeightedKg
  if (totalMass != null && Number.isFinite(Number(totalMass))) {
    rows.push({ label: '施肥总量', value: `${formatNumber(totalMass, 1)} kg` })
  }

  return rows
}

export const getNitrogenStatisticsRows = (summary?: Record<string, unknown> | null): SummaryRow[] => {
  const stats = getStatsBag(summary)
  if (!stats) return []
  const rows: SummaryRow[] = []

  if (stats.mean_kg_mu != null) {
    rows.push({ label: '施氮均值', value: `${formatNumber(stats.mean_kg_mu)} kg/亩` })
  }
  if (stats.min_kg_mu != null) {
    rows.push({ label: '施氮最小', value: `${formatNumber(stats.min_kg_mu)} kg/亩` })
  }
  if (stats.max_kg_mu != null) {
    rows.push({ label: '施氮最大', value: `${formatNumber(stats.max_kg_mu)} kg/亩` })
  }

  // RGB：mean_n / min_n / max_n 为 kg N/ha
  if (stats.mean_n != null) rows.push({ label: '需氮均值', value: `${formatNumber(stats.mean_n)} kg N/ha` })
  if (stats.min_n != null) rows.push({ label: '需氮最小', value: `${formatNumber(stats.min_n)} kg N/ha` })
  if (stats.max_n != null) rows.push({ label: '需氮最大', value: `${formatNumber(stats.max_n)} kg N/ha` })

  return rows
}

export const getIndexStatCards = (summary?: Record<string, unknown> | null): IndexStatCard[] => {
  const stats = getStatsBag(summary)
  const indexStats = stats?.index_stats ?? stats?.indexStats
  if (!isPlainObject(indexStats)) return []

  const meta: Record<string, { title: string; unit?: string }> = {
    agb: { title: 'AGB 生物量', unit: 'kg/ha' },
    pnc: { title: 'PNC 含氮量', unit: '' },
    nni: { title: 'NNI 氮营养指数', unit: '' },
    exg: { title: 'ExG', unit: '' },
    vari: { title: 'VARI', unit: '' }
  }

  const cards: IndexStatCard[] = []
  Object.entries(meta).forEach(([key, info]) => {
    const item = indexStats[key]
    if (!isPlainObject(item)) return
    cards.push({
      key,
      title: info.title,
      unit: info.unit,
      min: item.min != null ? formatNumber(item.min, 3) : undefined,
      max: item.max != null ? formatNumber(item.max, 3) : undefined,
      mean: item.mean != null ? formatNumber(item.mean, 3) : undefined
    })
  })
  return cards
}

export const getZoneDistributionRows = (summary?: Record<string, unknown> | null): SummaryRow[] => {
  const stats = getStatsBag(summary)
  if (!stats) return []
  const rates = (stats.level_rates ?? stats.levelRates) as unknown
  const percents = (stats.level_percent ?? stats.levelPercent) as unknown
  const plan = stats.fertilizer_plan ?? stats.fertilizerPlan
  const rows: SummaryRow[] = []

  if (isPlainObject(plan)) {
    Object.entries(plan)
      .sort(([a], [b]) => a.localeCompare(b))
      .forEach(([, zone], idx) => {
        if (!isPlainObject(zone)) return
        const amount = zone.amount != null ? `${formatNumber(zone.amount, 1)} ${DOSE_UNIT}` : '—'
        const percent = zone.percent != null ? `${formatNumber(zone.percent, 1)}%` : ''
        rows.push({
          label: String(zone.label || `等级${idx + 1}`),
          value: percent ? `${amount} · ${percent}` : amount
        })
      })
    return rows
  }

  if (Array.isArray(rates) && rates.length && isPlainObject(percents)) {
    rates.forEach((rate, idx) => {
      const p = percents[String(idx)]
      rows.push({
        label: `等级${idx + 1}`,
        value: `${formatNumber(rate, 1)} ${DOSE_UNIT}${p != null ? ` · ${formatNumber(p, 1)}%` : ''}`
      })
    })
  }
  return rows
}

export const getQualityTraceRows = (summary?: Record<string, unknown> | null): SummaryRow[] => {
  const trace = summary?.quality_trace ?? summary?.qualityTrace
  if (!isPlainObject(trace)) return []
  const rows: SummaryRow[] = []
  Object.entries(trace).forEach(([key, value]) => {
    if (value == null || value === '') return
    rows.push({ label: key, value: typeof value === 'object' ? JSON.stringify(value) : String(value) })
  })
  return rows
}

export const getLegendZones = (
  summary?: Record<string, unknown> | null,
  manifest?: Record<string, unknown> | null
): LegendZone[] => {
  const stats = getStatsBag(summary)
  const ratesRaw = stats?.level_rates ?? stats?.levelRates
  let rates = Array.isArray(ratesRaw)
    ? ratesRaw.map((v) => Number(v)).filter((n) => Number.isFinite(n))
    : []
  if (!rates.length) {
    rates = satelliteRatesKgHa(summary)
  }
  const unit = DOSE_UNIT
  const percents = (stats?.level_percent ?? stats?.levelPercent) as Record<string, unknown> | undefined

  const mapService = manifest?.mapService as Record<string, unknown> | undefined
  const snapshot = mapService?.legendSnapshot ?? mapService?.legend_snapshot
  if (isPlainObject(snapshot) && Array.isArray(snapshot.zones)) {
    return (snapshot.zones as LegendZone[]).map((z, i) => enrichZoneLabel(z, i, rates, unit))
  }

  const services = manifest?.mapServices ?? manifest?.map_services
  if (Array.isArray(services)) {
    const rx = services.find((s) => isPlainObject(s) && String(s.layerKind || s.layer_kind) === 'prescription_map')
    if (isPlainObject(rx)) {
      const snap = rx.legendSnapshot ?? rx.legend_snapshot
      if (isPlainObject(snap) && Array.isArray(snap.zones)) {
        return (snap.zones as LegendZone[]).map((z, i) => enrichZoneLabel(z, i, rates, unit))
      }
    }
  }

  const executionLayer = summary?.execution_layer ?? summary?.executionLayer
  if (isPlainObject(executionLayer) && Array.isArray(executionLayer.zones)) {
    return (executionLayer.zones as LegendZone[]).map((z, i) => enrichZoneLabel(z, i, rates, unit))
  }

  const legendCfg = summary?.legend_config ?? summary?.legendConfig
  if (isPlainObject(legendCfg) && Array.isArray(legendCfg.zones)) {
    return (legendCfg.zones as LegendZone[]).map((z, i) => enrichZoneLabel(z, i, rates, unit))
  }

  const legend = manifest?.legend
  if (isPlainObject(legend) && Array.isArray(legend.zones)) {
    return (legend.zones as LegendZone[]).map((z, i) => enrichZoneLabel(z, i, rates, unit))
  }

  const statsLegend = stats?.legend
  if (isPlainObject(statsLegend) && Array.isArray(statsLegend.zones)) {
    return (statsLegend.zones as LegendZone[]).map((z, i) => enrichZoneLabel(z, i, rates, unit))
  }

  if (rates.length) {
    return buildZonesFromRates(rates, unit, percents)
  }

  return []
}

export const getThematicItems = (
  summary?: Record<string, unknown> | null,
  manifest?: Record<string, unknown> | null
): ThematicItem[] => {
  const available = manifest?.thematicAvailable
  if (Array.isArray(available)) {
    if (!available.length) return []
    const set = new Set(available.map((v) => String(v)))
    return THEMATIC_CATALOG.filter((item) => set.has(item.artifactName))
  }
  // 历史任务：有 RGB stats 即尝试展示（下载失败时由 UI 降级）
  const stats = getStatsBag(summary)
  if (stats?.index_stats || stats?.level_rates || stats?.mean_f != null) {
    return THEMATIC_CATALOG
  }
  return []
}

export const getCandidateSceneRows = (summary?: Record<string, unknown> | null): SummaryRow[] => {
  const scenes = summary?.candidate_scenes ?? summary?.candidateScenes
  if (!Array.isArray(scenes) || !scenes.length) return []
  const first = scenes[0]
  if (!isPlainObject(first)) return []
  const rows: SummaryRow[] = []
  if (first.sceneId ?? first.id) rows.push({ label: '候选景', value: String(first.sceneId ?? first.id) })
  if (first.shootDate ?? first.shoot_date) {
    rows.push({ label: '候选成像', value: String(first.shootDate ?? first.shoot_date) })
  }
  if (first.cloudCover != null || first.cloud_cover != null) {
    rows.push({ label: '候选云量', value: `${formatNumber(first.cloudCover ?? first.cloud_cover, 1)}%` })
  }
  return rows
}
