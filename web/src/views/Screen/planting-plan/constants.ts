import type { PlantingPlanInputParams } from '@/api/business/planting-plan/types'

/** 与 cultivation_algorithm/web/index.html 默认参数对齐 */
export const defaultInputParams = (): PlantingPlanInputParams => ({
  location: '上海市',
  latitude: 31.2304,
  longitude: 121.4737,
  weatherStartYear: '常年',
  decisionField: '',
  prevHarvestPeriod: '2025-04-15',
  prevCrop: '小麦',
  plantingSystem: '单季稻',
  plantingMethod: '机插',
  avgYield3Years: 700,
  localMaxYield: 900,
  growthDays: 160,
  chlorineUtilization: 0.35,
  phosphorusUtilization: 0.2,
  potassiumUtilization: 0.4,
  sowingDepth: 3,
  strawReturn: '2/3还田',
  organicFertilizerType: '商品有机肥',
  breedingMethod: '机插穴盘育秧',
  seedlingRate: 0.8,
  emergenceRate: 0.9,
  transplantLeafAge: 3,
  transplantLeafAbove3: 0,
  transplantLeafBelow2: 0,
  plantingVariety: '南粳46',
  targetYield: 900,
  actualSowingDate: '2025-05-15',
  actualTransplantDate: '2025-06-15',
  varietyParams: {
    SP: 98,
    GR: 90,
    ER: 85,
    GW: 25,
    OPD: 12.5
  },
  options: {
    enable_diagnostics: true,
    strict_weather: false,
    allow_non_weather_defaults: true,
    fertilizer_ratios: {
      strict: false,
      npk_ratio: { N: 1, P2O5: 0.45, K2O: 0.8 },
      phase_ratio: { 基施: 0.4, 分蘖肥: 0.35, 穗肥: 0.25 }
    }
  },
  nutrient_utilization_rates: {
    N: 0.35,
    P: 0.2,
    K: 0.4
  }
})

export const PLAN_STATUS_MAP: Record<string, { label: string; type: '' | 'success' | 'warning' | 'info' | 'danger' }> = {
  draft: { label: '草稿', type: 'info' },
  running: { label: '分析中', type: 'warning' },
  success: { label: '成功', type: 'success' },
  failed: { label: '失败', type: 'danger' }
}
