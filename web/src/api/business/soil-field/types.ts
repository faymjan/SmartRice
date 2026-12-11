/*
 * @Author: Auto Generated
 * @Date: 2026-04-15
 * @Description: SoilField API Type Definitions
 */

import { ResponseData } from '../../types'

export interface SoilNutrient {
  id?: number
  rawNo?: number
  adminCodeNo?: string
  longitude?: number
  latitude?: number
  ph?: number
  organicMatterGKg?: number
  alkaliNMgKg?: number
  availableKMgKg?: number
  availablePMgKg?: number
  totalNGKg?: number
  totalKGKg?: number
  totalPGKg?: number
  tx?: number
  ty?: number
  createBy?: number
  createTime?: string
  updateBy?: number
  updateTime?: string
  remark?: string
  [key: string]: any
}

export interface SoilField {
  displaySequence?: number | string
  /** 雪花 ID，后端 JSON 序列化为 string */
  id?: string | number
  /** 列表/分页场景默认不返回，详情接口返回 GeoJSON */
  geom?: string
  code?: string
  name?: string
  cropType?: string
  area?: number
  /** 空间数据治理状态；VALID 表示可安全渲染定位 */
  scopeStatus?: string
  remark?: string
  createBy?: string
  createTime?: string
  updateBy?: string
  updateTime?: string
  nutrientList?: SoilNutrient[]
  [key: string]: any
}

export interface SoilFieldPageQueryParams {
  displaySequence?: number
  pageNum?: number
  pageSize?: number
  code?: string
  name?: string
  cropType?: string
  minArea?: number
  maxArea?: number
  [key: string]: any
}

export interface SoilFieldQueryParams {
  code?: string
  name?: string
  cropType?: string
  minArea?: number
  maxArea?: number
  [key: string]: any
}

export interface CreateSoilFieldParams {
  geom?: string
  code?: string
  name?: string
  cropType?: string
  remark?: string
  createBy?: string
  updateBy?: string
  nutrientList?: SoilNutrient[]
  [key: string]: any
}

export interface UpdateSoilFieldParams {
  geom?: string
  code?: string
  name?: string
  cropType?: string
  remark?: string
  createBy?: string
  updateBy?: string
  nutrientList?: SoilNutrient[]
  [key: string]: any
}

export interface SoilFieldDetailResponse extends ResponseData<SoilField> {}

export interface SoilFieldPageListResponse {
  code: number
  msg?: string
  rows: SoilField[]
  total: number
}

export interface SoilFieldListResponse extends ResponseData<SoilField[]> {}
