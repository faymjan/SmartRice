/*
 * @Author: Auto Generated
 * @Date: 2026-04-15
 * @Description: WmsService API Type Definitions
 */

import { ResponseData } from '../../types'

export interface WmsService {
  id?: number
  parentId?: number
  nodeType?: number
  name?: string
  styleName?: string
  serviceParams?: string
  geoserverWorkspace?: string
  geoserverLayerName?: string
  geoserverWmsUrl?: string
  geoserverWmsMaxZoom?: number
  geoserverWmsMinZoom?: number
  otherParams?: string
  status?: number
  sort?: number
  remark?: string
  createBy?: string
  createTime?: string
  updateBy?: string
  updateTime?: string
  [key: string]: any
}

export interface WmsServicePageQueryParams {
  pageNum?: number
  pageSize?: number
  parentId?: number
  nodeType?: number
  name?: string
  status?: number
  [key: string]: any
}

export interface WmsServiceQueryParams {
  parentId?: number
  nodeType?: number
  name?: string
  status?: number
  [key: string]: any
}

export interface CreateWmsServiceParams {
  parentId?: number
  nodeType: number
  name?: string
  styleName?: string
  serviceParams?: string
  geoserverWorkspace?: string
  geoserverLayerName?: string
  geoserverWmsUrl?: string
  geoserverWmsMaxZoom?: number
  geoserverWmsMinZoom?: number
  otherParams?: string
  status?: number
  sort?: number
  remark?: string
  createBy: string
  updateBy: string
  [key: string]: any
}

export interface UpdateWmsServiceParams {
  parentId?: number
  nodeType?: number
  name?: string
  styleName?: string
  serviceParams?: string
  geoserverWorkspace?: string
  geoserverLayerName?: string
  geoserverWmsUrl?: string
  geoserverWmsMaxZoom?: number
  geoserverWmsMinZoom?: number
  otherParams?: string
  status?: number
  sort?: number
  remark?: string
  createBy?: string
  updateBy?: string
  [key: string]: any
}

export interface WmsServiceDetailResponse extends ResponseData<WmsService> {}

export interface WmsServicePageListResponse {
  code: number
  msg?: string
  rows: WmsService[]
  total: number
}

export interface WmsServiceListResponse extends ResponseData<WmsService[]> {}
