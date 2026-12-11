import request from '@/utils/request'
import type {
  FieldMetricHistoryListResponse,
  MetricHistoryQuery,
  SoilFieldMetricHistoryPayload
} from './types'
import type { ResponseData } from '../../types'

export const querySoilFieldMetricHistory = (
  params: MetricHistoryQuery
): Promise<FieldMetricHistoryListResponse> => {
  return request({
    url: '/business/soil-field-metric-history/query',
    method: 'GET',
    params
  })
}

export const createSoilFieldMetricHistory = (
  data: SoilFieldMetricHistoryPayload
): Promise<ResponseData<void>> => {
  return request({
    url: '/business/soil-field-metric-history',
    method: 'POST',
    data
  })
}

export const updateSoilFieldMetricHistory = (
  data: SoilFieldMetricHistoryPayload
): Promise<ResponseData<void>> => {
  return request({
    url: '/business/soil-field-metric-history',
    method: 'PUT',
    data
  })
}

export const deleteSoilFieldMetricHistory = (id: number | string): Promise<ResponseData<void>> => {
  return request({
    url: `/business/soil-field-metric-history/${id}`,
    method: 'DELETE'
  })
}
