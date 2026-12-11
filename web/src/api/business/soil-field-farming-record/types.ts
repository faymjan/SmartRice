import type { ResponseData } from '../../types'

export interface SoilFieldFarmingRecord {
  id?: string | number
  fieldId?: string | number
  profileId?: string | number
  seasonLabel?: string
  activityType?: string
  activityDate?: string
  activityStatus?: string
  title?: string
  description?: string
  growthStageCode?: string
  nitrogenKg?: number
  medicineL?: number
  irrigationMm?: number
  materialName?: string
  dosage?: number
  dosageUnit?: string
  executor?: string
  source?: string
  sourceRefId?: string
  attachmentUrls?: string
  remark?: string
  createTime?: string
  updateTime?: string
}

export interface SoilFieldFarmingRecordPayload {
  id?: string | number
  fieldId?: string | number
  profileId?: string | number
  seasonLabel?: string
  activityType?: string
  activityDate?: string
  activityStatus?: string
  title?: string
  description?: string
  growthStageCode?: string
  nitrogenKg?: number
  medicineL?: number
  irrigationMm?: number
  materialName?: string
  dosage?: number
  dosageUnit?: string
  executor?: string
  source?: string
  sourceRefId?: string
  attachmentUrls?: string
  remark?: string
}

export type SoilFieldFarmingRecordResponse = ResponseData<SoilFieldFarmingRecord>
export type SoilFieldFarmingRecordListResponse = ResponseData<SoilFieldFarmingRecord[]>
