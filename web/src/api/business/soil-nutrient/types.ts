/*
 * @Author: Auto Generated
 * @Date: 2026-04-15
 * @Description: SoilNutrient API Type Definitions
 */

import { ResponseData } from '../../types'

export interface SoilNutrient {
  /** 雪花主键，后端 JSON 序列化为 string */
  id?: string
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

export interface SoilNutrientPageQueryParams {
  pageNum?: number
  pageSize?: number
  rawNo?: number
  adminCodeNo?: string
  minPh?: number
  maxPh?: number
  [key: string]: any
}

export interface SoilNutrientQueryParams {
  rawNo?: number
  adminCodeNo?: string
  minPh?: number
  maxPh?: number
  [key: string]: any
}

export interface CreateSoilNutrientParams {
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
  updateBy?: number
  remark?: string
  [key: string]: any
}

export interface UpdateSoilNutrientParams {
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
  updateBy?: number
  remark?: string
  [key: string]: any
}

export interface SoilNutrientDetailResponse extends ResponseData<SoilNutrient> {}

export interface SoilNutrientPageListResponse {
  code: number
  msg?: string
  rows: SoilNutrient[]
  total: number
}

export interface SoilNutrientListResponse extends ResponseData<SoilNutrient[]> {}
