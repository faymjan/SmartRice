/*
 * @Author: Auto Generated
 * @Date: 2026-04-17
 * @Description: Screen API Type Definitions
 */

import { ResponseData } from '../../types'

/**
 * 田块统计信息
 * 对应后端：FieldStatisticVO
 */
export interface FieldStatistic {
  /** 正式业务田块总数（包含空间信息待完善的田块） */
  total?: number
  /** 可安全渲染和定位的田块数 */
  locatableTotal?: number
  /** 空间信息待完善的正式业务田块数 */
  spatialIssueTotal?: number
  /** 已持久化业务面积汇总（平方米） */
  totalArea?: number
  /** 面积汇总覆盖的正式业务田块数 */
  areaScopeCount?: number
  /** 面积数据来源与用户可见标签 */
  areaSource?: 'BUSINESS_FIELD_AREA' | string
  areaLabel?: string
  [key: string]: any
}

/**
 * 田块统计响应
 * 后端：/business/screen/field-statistic
 */
export interface FieldStatisticResponse extends ResponseData<FieldStatistic> {}

/**
 * 大屏田块查询参数
 * 对应后端：SoilFieldQuery
 */
export interface ScreenFieldListQuery {
  /** 田块编码（模糊） */
  code?: string
  /** 田块名称（模糊） */
  name?: string
  /** 作物类型（字典值） */
  cropType?: string
  /** 最小面积（平方米） */
  minArea?: number
  /** 最大面积（平方米） */
  maxArea?: number
  [key: string]: any
}

/**
 * 大屏田块信息
 * 对应后端：ScreenSoilFieldVO
 */
export interface ScreenSoilField {
  code?: string
  displaySequence?: number | string
  /** 主键 id（雪花算法，后端序列化为 string） */
  id?: string
  /** 几何字段，GeoJSON 格式字符串 */
  geom?: string
  /** 地块名称 */
  name?: string
  /** 作物类型 */
  cropType?: string
  /** 地块面积（平方米，后端当前返回 string） */
  area?: string
  [key: string]: any
}

/**
 * 大屏田块列表响应
 * 后端：/business/screen/field-list
 */
export interface ScreenFieldListResponse extends ResponseData<ScreenSoilField[]> {}

/**
 * 田块公开详情查询参数
 */
export interface ScreenFieldDetailQuery {
  withNutrient?: boolean
  withGeom?: boolean
}

/**
 * 土壤养分（公开详情）
 */
export interface ScreenSoilNutrient {
  primarySample?: boolean
  assignmentType?: 'IN_FIELD_MEASURED' | 'REDISTRIBUTED_SURPLUS_REAL_SAMPLE'
  assignmentPolicy?: string
  originalContainingFieldId?: string | null
  originalBoundFieldId?: string | null
  assignmentDistanceM?: number
  sourceReference?: string
  sourceSha256?: string
  sourceRow?: number
  /** 雪花主键，后端 JSON 序列化为 string */
  id?: string
  rawNo?: number
  longitude?: number
  latitude?: number
  ph?: number
  organicMatterGKg?: number
  availableKMgKg?: number
  availablePMgKg?: number
  totalNGKg?: number
  [key: string]: any
}

/**
 * 田块公开详情（扫码页）
 * 对应后端：ScreenFieldDetailVO
 */
export interface ScreenFieldDetail {
  displaySequence?: number | string
  /** 雪花主键，后端 JSON 序列化为 string */
  id?: string
  code?: string
  name?: string
  cropType?: string
  cropTypeLabel?: string
  area?: number
  areaMu?: string
  repLongitude?: number
  repLatitude?: number
  detailPageUrl?: string
  geom?: string
  nutrientList?: ScreenSoilNutrient[]
  growthStages?: GrowthStageItem[]
  currentGrowthStageIndex?: number
  traitSummary?: TraitSummary
  agronomySummary?: AgronomySummary
  prescriptionSummary?: PrescriptionSummary
}

export interface GrowthStageItem {
  code?: string
  label?: string
}

export interface ScreenGrowthPhenology {
  templateId?: number
  templateKey?: string
  templateName?: string
  cropType?: string
  currentStageCode?: string
  stages?: GrowthStageTemplateItem[]
}

export interface GrowthStageTemplateItem {
  code?: string
  label?: string
  duration?: string
  stageType?: string
  desc?: string
  sortOrder?: number
}

export interface TraitSummary {
  spectralIndex?: number
  lna?: number
  lai?: number
  leafAge?: number
  imageUrl?: string
}

export interface AgronomySummary {
  description?: string
  updatedAt?: string
}

export interface PrescriptionSummary {
  nitrogenKg?: number
  medicineL?: number
  irrigationMm?: number
  source?: string
}

export interface FieldMetricHistoryPoint {
  date?: string
  value?: number
  metricCode?: string
  unit?: string
  profileId?: string | number
  source?: string
  sourceRefId?: string
}

export interface ScreenFieldOperation {
  id?: string | number
  fieldId?: string | number
  profileId?: string | number
  seasonLabel?: string
  activityType?: string
  activityDate?: string
  activityStatus?: string
  title?: string
  description?: string
  executor?: string
  source?: string
  sourceRefId?: string
}

export interface ScreenFieldHistoryQuery {
  metric: string
  from?: string
  to?: string
}

export interface ScreenFieldDetailResponse extends ResponseData<ScreenFieldDetail> {}

export interface ScreenFieldHistoryResponse extends ResponseData<FieldMetricHistoryPoint[]> {}

export interface ScreenFieldOperationsResponse extends ResponseData<ScreenFieldOperation[]> {}

export interface ScreenGrowthPhenologyResponse extends ResponseData<ScreenGrowthPhenology> {}

