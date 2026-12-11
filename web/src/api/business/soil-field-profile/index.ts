import request from '@/utils/request'
import type {
  SoilFieldProfileListResponse,
  SoilFieldProfilePayload,
  SoilFieldProfileResponse
} from './types'
import type { ResponseData } from '../../types'

export const getSoilFieldProfileList = (fieldId: number | string): Promise<SoilFieldProfileListResponse> => {
  return request({
    url: '/business/soil-field-profile/list',
    method: 'GET',
    params: { fieldId }
  })
}

export const getSoilFieldProfileById = (id: number | string): Promise<SoilFieldProfileResponse> => {
  return request({
    url: `/business/soil-field-profile/${id}`,
    method: 'GET'
  })
}

export const createSoilFieldProfile = (data: SoilFieldProfilePayload): Promise<ResponseData<void>> => {
  return request({
    url: '/business/soil-field-profile',
    method: 'POST',
    data
  })
}

export const updateSoilFieldProfile = (data: SoilFieldProfilePayload): Promise<ResponseData<void>> => {
  return request({
    url: '/business/soil-field-profile',
    method: 'PUT',
    data
  })
}

export const deleteSoilFieldProfile = (id: number | string): Promise<ResponseData<void>> => {
  return request({
    url: `/business/soil-field-profile/${id}`,
    method: 'DELETE'
  })
}
