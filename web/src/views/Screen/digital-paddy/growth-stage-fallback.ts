import type { GrowthStageTemplateItem } from '@/api/business/growth-stage-template/types'
import type { GrowthStageItem } from '@/api/business/screen/types'

export type StageKey = string

export interface StageItem {
  key: StageKey
  label: string
  duration: string
  stageType: '营养生长期' | '生殖生长期' | string
  desc: string
}

/** API 不可用时的本地兜底（与 seed SQL 一致） */
export const FALLBACK_GROWTH_STAGES: StageItem[] = [
  { key: 'germination', label: '萌发期', duration: '5-10天', stageType: '营养生长期', desc: '种子吸水萌发，幼根和幼芽开始生长。' },
  { key: 'seedling', label: '幼苗期', duration: '10-20天', stageType: '营养生长期', desc: '叶片与根系建立，开始稳定光合积累。' },
  { key: 'transplanting', label: '插秧期', duration: '7-10天', stageType: '营养生长期', desc: '移栽后缓苗，适应田间环境。' },
  { key: 'tillering', label: '分蘖期', duration: '约30天', stageType: '营养生长期', desc: '分蘖数量增长，是形成有效穗数关键阶段。' },
  { key: 'jointing', label: '拔节期', duration: '约15天', stageType: '营养生长期', desc: '茎秆快速伸长，营养生长向生殖生长过渡。' },
  { key: 'booting', label: '孕穗期', duration: '约15天', stageType: '生殖生长期', desc: '幼穗分化发育，决定穗型与潜在产量。' },
  { key: 'heading', label: '抽穗期', duration: '约15天', stageType: '生殖生长期', desc: '稻穗抽出，进入关键生殖发育窗口。' },
  { key: 'flowering', label: '扬花期', duration: '15-20天', stageType: '生殖生长期', desc: '授粉受精阶段，直接影响结实率。' },
  { key: 'grain-filling', label: '灌浆期', duration: '约20天', stageType: '生殖生长期', desc: '籽粒充实成熟，逐步达到收获指标。' }
]

export const FALLBACK_CURRENT_STAGE: StageKey = 'tillering'

export const mapTemplateItemsToStages = (items: GrowthStageTemplateItem[]): StageItem[] =>
  items
    .filter((item) => item.code && item.label)
    .map((item) => ({
      key: String(item.code),
      label: String(item.label),
      duration: item.duration || '--',
      stageType: item.stageType || '营养生长期',
      desc: item.desc || ''
    }))

/** 地块 profile 阶段（仅 code/label）与全局模板合并，补全 duration / stageType / desc */
export const mapProfileGrowthStagesToStages = (
  profileStages: GrowthStageItem[],
  templateStages: StageItem[] = []
): StageItem[] => {
  const templateMap = new Map(templateStages.map((item) => [item.key, item]))
  return profileStages
    .filter((item) => item.code && item.label)
    .map((item) => {
      const key = String(item.code)
      const matched = templateMap.get(key)
      return {
        key,
        label: String(item.label),
        duration: matched?.duration ?? '--',
        stageType: matched?.stageType ?? '营养生长期',
        desc: matched?.desc ?? ''
      }
    })
}

export const resolveStageKeyByIndex = (
  stageList: StageItem[],
  index?: number | null
): StageKey | null => {
  if (index == null || !Number.isFinite(index) || index < 0 || index >= stageList.length) {
    return null
  }
  return stageList[index]?.key ?? null
}
