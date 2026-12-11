import type { ResponseData } from '../../types'

export interface GrowthStageTemplateItem {
  code?: string
  label?: string
  duration?: string
  stageType?: string
  desc?: string
  sortOrder?: number
}

export interface GrowthStageTemplate {
  id?: number
  templateKey?: string
  templateName?: string
  cropType?: string
  isDefault?: number
  isEnabled?: number
  currentStageCode?: string
  stages?: GrowthStageTemplateItem[]
  createTime?: string
  updateTime?: string
  remark?: string
}

export interface GrowthStageTemplatePayload {
  id?: number
  templateKey?: string
  templateName?: string
  cropType?: string
  isDefault?: number
  isEnabled?: number
  currentStageCode?: string
  stages?: string
  remark?: string
}

export interface GrowthStageTemplateQuery {
  templateKey?: string
  templateName?: string
  cropType?: string
  isEnabled?: number
}

export type GrowthStageTemplateResponse = ResponseData<GrowthStageTemplate>
export type GrowthStageTemplateListResponse = ResponseData<GrowthStageTemplate[]>
