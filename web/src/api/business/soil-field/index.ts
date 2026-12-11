/*
 * @Author: Auto Generated
 * @Date: 2026-04-15
 * @Description: 作物地块 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import type {
  SoilField,
  SoilFieldPageQueryParams,
  SoilFieldQueryParams,
  CreateSoilFieldParams,
  UpdateSoilFieldParams,
  SoilFieldDetailResponse,
  SoilFieldPageListResponse,
  SoilFieldListResponse
} from './types'

export const getSoilFieldById = (
  id: number | string,
  params?: { withNutrient?: boolean }
): Promise<SoilFieldDetailResponse> => {
  return request({
    url: `/business/soil-field/${id}`,
    method: 'GET',
    params
  })
}

export const getSoilFieldPageList = (
  params?: SoilFieldPageQueryParams
): Promise<SoilFieldPageListResponse> => {
  return request({
    url: '/business/soil-field/page',
    method: 'GET',
    params
  })
}

export const getSoilFieldList = (params?: SoilFieldQueryParams): Promise<SoilFieldListResponse> => {
  return request({
    url: '/business/soil-field/list',
    method: 'GET',
    params
  })
}

export const createSoilField = (data: CreateSoilFieldParams): Promise<ResponseData<string>> => {
  return request({
    url: '/business/soil-field',
    method: 'POST',
    data
  })
}

export const updateSoilField = (
  id: number | string,
  data: UpdateSoilFieldParams
): Promise<ResponseData<SoilField>> => {
  return request({
    url: '/business/soil-field',
    method: 'PUT',
    data: { id, ...data }
  })
}

export const deleteSoilField = (id: number | string): Promise<ResponseData<any>> => {
  return request({
    url: `/business/soil-field/${id}`,
    method: 'DELETE'
  })
}
