/*
 * @Author: Auto Generated
 * @Date: 2026-02-08
 * @Description: 字典数据 API Type Definitions
 */

import { ResponseData } from '../../types'

export type DictDataStatus = '0' | '1'

/**
 * 字典数据信息
 */
export interface DictData {
  dictCode?: string | number
  dictSort?: number
  dictLabel?: string
  dictValue?: string
  dictType: string
  cssClass?: string
  listClass?: string
  isDefault?: string
  status?: DictDataStatus
  remark?: string
  [key: string]: any
}

/**
 * 分页查询参数
 */
export interface DictDataPageQueryParams {
  pageNum?: number
  pageSize?: number
  dictType?: string
  dictLabel?: string
  status?: DictDataStatus
  [key: string]: any
}

/**
 * 普通查询参数
 */
export interface DictDataQueryParams {
  dictType?: string
  dictLabel?: string
  status?: DictDataStatus
  [key: string]: any
}

/**
 * 创建字典数据参数
 */
export interface CreateDictDataParams {
  dictSort?: number
  dictLabel: string
  dictValue: string
  dictType: string
  cssClass?: string
  listClass?: string
  isDefault?: string
  status?: DictDataStatus
  remark?: string
  [key: string]: any
}

/**
 * 更新字典数据参数
 */
export interface UpdateDictDataParams {
  dictSort?: number
  dictLabel?: string
  dictValue?: string
  dictType?: string
  cssClass?: string
  listClass?: string
  isDefault?: string
  status?: DictDataStatus
  remark?: string
  [key: string]: any
}

/**
 * 字典数据详情响应
 */
export interface DictDataDetailResponse extends ResponseData<DictData> {}

/**
 * 字典数据分页列表响应
 * 接口返回格式: { code: 200, rows: DictData[], total: number, msg: string }
 */
export interface DictDataPageListResponse {
  code: number
  msg?: string
  rows: DictData[]
  total: number
}

/**
 * 字典数据列表响应
 */
export interface DictDataListResponse extends ResponseData<DictData[]> {}
