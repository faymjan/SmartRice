/*
 * @Author: Auto Generated
 * @Date: 2026-02-08
 * @Description: 字典类型 API Type Definitions
 */

import { ResponseData } from '../../types'

export type DictTypeStatus = '0' | '1'

/**
 * 字典类型信息
 */
export interface DictType {
  dictId?: string | number
  dictName: string
  dictType: string
  status?: DictTypeStatus
  remark?: string
  createBy?: string
  createTime?: string
  updateBy?: string
  updateTime?: string
  [key: string]: any
}

/**
 * 分页查询参数
 */
export interface DictTypePageQueryParams {
  pageNum?: number
  pageSize?: number
  dictName?: string
  dictType?: string
  status?: DictTypeStatus
  [key: string]: any
}

/**
 * 普通查询参数
 */
export interface DictTypeQueryParams {
  dictName?: string
  dictType?: string
  status?: DictTypeStatus
  [key: string]: any
}

/**
 * 创建字典类型参数
 */
export interface CreateDictTypeParams {
  dictName: string
  dictType: string
  status?: DictTypeStatus
  remark?: string
  [key: string]: any
}

/**
 * 更新字典类型参数
 */
export interface UpdateDictTypeParams {
  dictName?: string
  dictType?: string
  status?: DictTypeStatus
  remark?: string
  [key: string]: any
}

/**
 * 字典类型详情响应
 */
export interface DictTypeDetailResponse extends ResponseData<DictType> {}

/**
 * 字典类型分页列表响应
 * 接口返回格式: { code: 200, rows: DictType[], total: number, msg: string }
 */
export interface DictTypePageListResponse {
  code: number
  msg?: string
  rows: DictType[]
  total: number
}

/**
 * 字典类型列表响应
 */
export interface DictTypeListResponse extends ResponseData<DictType[]> {}

/**
 * dictName / dictType 下拉列表项
 */
export interface DictTypeIdNameItem {
  label: string
  value: string
}

/**
 * GET /sys-dict-type/list-id-name
 */
export interface DictTypeIdNameListResponse extends ResponseData<DictTypeIdNameItem[]> {}
