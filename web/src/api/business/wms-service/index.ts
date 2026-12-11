/*
 * @Author: Auto Generated
 * @Date: 2026-04-15
 * @Description: WMS 服务 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import type {
  WmsService,
  WmsServicePageQueryParams,
  WmsServiceQueryParams,
  CreateWmsServiceParams,
  UpdateWmsServiceParams,
  WmsServiceDetailResponse,
  WmsServicePageListResponse,
  WmsServiceListResponse
} from './types'

export const getWmsServiceById = (id: number | string): Promise<WmsServiceDetailResponse> => {
  return request({
    url: `/business/wms-service/${id}`,
    method: 'GET'
  })
}

export const getWmsServicePageList = (
  params?: WmsServicePageQueryParams
): Promise<WmsServicePageListResponse> => {
  return request({
    url: '/business/wms-service/page',
    method: 'GET',
    params
  })
}

export const getWmsServiceList = (params?: WmsServiceQueryParams): Promise<WmsServiceListResponse> => {
  return request({
    url: '/business/wms-service/list',
    method: 'GET',
    params
  })
}

export const createWmsService = (data: CreateWmsServiceParams): Promise<ResponseData<WmsService>> => {
  return request({
    url: '/business/wms-service',
    method: 'POST',
    data
  })
}

export const updateWmsService = (
  id: number | string,
  data: UpdateWmsServiceParams
): Promise<ResponseData<WmsService>> => {
  return request({
    url: '/business/wms-service',
    method: 'PUT',
    data: { id, ...data }
  })
}

export const deleteWmsService = (id: number | string): Promise<ResponseData<any>> => {
  return request({
    url: `/business/wms-service/${id}`,
    method: 'DELETE'
  })
}
