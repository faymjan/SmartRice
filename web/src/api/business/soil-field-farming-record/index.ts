import request from '@/utils/request'
import type {
  SoilFieldFarmingRecordListResponse,
  SoilFieldFarmingRecordPayload,
  SoilFieldFarmingRecordResponse
} from './types'
import type { ResponseData } from '../../types'

export const getSoilFieldFarmingRecordList = (
  fieldId: number | string
): Promise<SoilFieldFarmingRecordListResponse> => {
  return request({
    url: '/business/soil-field-farming-record/list',
    method: 'GET',
    params: { fieldId }
  })
}

export const getSoilFieldFarmingRecordById = (id: number | string): Promise<SoilFieldFarmingRecordResponse> => {
  return request({
    url: `/business/soil-field-farming-record/${id}`,
    method: 'GET'
  })
}

export const createSoilFieldFarmingRecord = (
  data: SoilFieldFarmingRecordPayload
): Promise<ResponseData<void>> => {
  return request({
    url: '/business/soil-field-farming-record',
    method: 'POST',
    data
  })
}

export const updateSoilFieldFarmingRecord = (
  data: SoilFieldFarmingRecordPayload
): Promise<ResponseData<void>> => {
  return request({
    url: '/business/soil-field-farming-record',
    method: 'PUT',
    data
  })
}

export const deleteSoilFieldFarmingRecord = (id: number | string): Promise<ResponseData<void>> => {
  return request({
    url: `/business/soil-field-farming-record/${id}`,
    method: 'DELETE'
  })
}
