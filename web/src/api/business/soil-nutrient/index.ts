/*
 * @Author: Auto Generated
 * @Date: 2026-04-15
 * @Description: 土壤养分 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import type {
  SoilNutrient,
  SoilNutrientPageQueryParams,
  SoilNutrientQueryParams,
  CreateSoilNutrientParams,
  UpdateSoilNutrientParams,
  SoilNutrientDetailResponse,
  SoilNutrientPageListResponse,
  SoilNutrientListResponse
} from './types'

export const getSoilNutrientById = (id: number | string): Promise<SoilNutrientDetailResponse> => {
  return request({
    url: `/business/soil-nutrient/${id}`,
    method: 'GET'
  })
}

export const getSoilNutrientPageList = (
  params?: SoilNutrientPageQueryParams
): Promise<SoilNutrientPageListResponse> => {
  return request({
    url: '/business/soil-nutrient/page',
    method: 'GET',
    params
  })
}

export const getSoilNutrientList = (
  params?: SoilNutrientQueryParams
): Promise<SoilNutrientListResponse> => {
  return request({
    url: '/business/soil-nutrient/list',
    method: 'GET',
    params
  })
}

export const createSoilNutrient = (
  data: CreateSoilNutrientParams
): Promise<ResponseData<SoilNutrient>> => {
  return request({
    url: '/business/soil-nutrient',
    method: 'POST',
    data
  })
}

export const updateSoilNutrient = (
  id: number | string,
  data: UpdateSoilNutrientParams
): Promise<ResponseData<SoilNutrient>> => {
  return request({
    url: '/business/soil-nutrient',
    method: 'PUT',
    data: { id, ...data }
  })
}

export const deleteSoilNutrient = (id: number | string): Promise<ResponseData<any>> => {
  return request({
    url: `/business/soil-nutrient/${id}`,
    method: 'DELETE'
  })
}
