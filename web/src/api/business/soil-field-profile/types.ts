import type { ResponseData } from '../../types'

export interface SoilFieldProfile {
  id?: string | number
  fieldId?: string | number
  seasonLabel?: string
  isCurrent?: number
  publishStatus?: string
  growthStages?: string
  currentGrowthStage?: string
  spectralIndex?: number
  lna?: number
  lai?: number
  leafAge?: number
  traitImageUrl?: string
  agronomyDesc?: string
  nitrogenKg?: number
  medicineL?: number
  irrigationMm?: number
  prescriptionSource?: string
  createTime?: string
  updateTime?: string
  remark?: string
}

export interface SoilFieldProfilePayload {
  id?: string | number
  fieldId?: string | number
  seasonLabel?: string
  isCurrent?: number
  publishStatus?: string
  growthStages?: string
  currentGrowthStage?: string
  spectralIndex?: number
  lna?: number
  lai?: number
  leafAge?: number
  traitImageUrl?: string
  agronomyDesc?: string
  nitrogenKg?: number
  medicineL?: number
  irrigationMm?: number
  prescriptionSource?: string
  remark?: string
}

export interface GrowthStageRow {
  code: string
  label: string
}

export type SoilFieldProfileResponse = ResponseData<SoilFieldProfile>
export type SoilFieldProfileListResponse = ResponseData<SoilFieldProfile[]>
