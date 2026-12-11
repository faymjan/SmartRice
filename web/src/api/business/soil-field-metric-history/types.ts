import type { ResponseData } from '../../types'

export interface SoilFieldMetricHistoryPayload {
  id?: string | number
  fieldId?: string | number
  profileId?: string | number
  seasonLabel?: string
  metricCode?: string
  obsDate?: string
  metricValue?: number
  remark?: string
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

export interface MetricHistoryQuery {
  fieldId: number | string
  metric: string
  from?: string
  to?: string
}

export type FieldMetricHistoryListResponse = ResponseData<FieldMetricHistoryPoint[]>
