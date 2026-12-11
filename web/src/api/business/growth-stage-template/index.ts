import request from '@/utils/request'
import type {
  GrowthStageTemplateListResponse,
  GrowthStageTemplatePayload,
  GrowthStageTemplateQuery,
  GrowthStageTemplateResponse
} from './types'
import type { ResponseData } from '../../types'

export const getGrowthStageTemplateList = (
  params?: GrowthStageTemplateQuery
): Promise<GrowthStageTemplateListResponse> => {
  return request({
    url: '/business/growth-stage-template/list',
    method: 'GET',
    params
  })
}

export const getGrowthStageTemplateById = (id: number | string): Promise<GrowthStageTemplateResponse> => {
  return request({
    url: `/business/growth-stage-template/${id}`,
    method: 'GET'
  })
}

export const createGrowthStageTemplate = (data: GrowthStageTemplatePayload): Promise<ResponseData<void>> => {
  return request({
    url: '/business/growth-stage-template',
    method: 'POST',
    data
  })
}

export const updateGrowthStageTemplate = (data: GrowthStageTemplatePayload): Promise<ResponseData<void>> => {
  return request({
    url: '/business/growth-stage-template',
    method: 'PUT',
    data
  })
}

export const deleteGrowthStageTemplate = (id: number | string): Promise<ResponseData<void>> => {
  return request({
    url: `/business/growth-stage-template/${id}`,
    method: 'DELETE'
  })
}
