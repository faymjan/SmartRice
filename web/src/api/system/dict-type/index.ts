/*
 * @Author: Auto Generated
 * @Date: 2026-02-08
 * @Description: 字典类型 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import {
  DictType,
  DictTypePageQueryParams,
  DictTypeQueryParams,
  CreateDictTypeParams,
  UpdateDictTypeParams,
  DictTypeDetailResponse,
  DictTypePageListResponse,
  DictTypeListResponse,
  DictTypeIdNameListResponse
} from './types'

/**
 * 根据id查询字典类型详情
 * @param id 字典类型ID
 * @returns 字典类型详情响应
 */
export const getDictTypeById = (id: number | string): Promise<DictTypeDetailResponse> => {
  return request({
    url: `/sys-dict-type/${id}`,
    method: 'GET'
  })
}

/**
 * 根据字典类型查询详情
 * @param dictType 字典类型标识
 * @returns 字典类型详情响应
 */
export const getDictTypeByType = (dictType: string): Promise<DictTypeDetailResponse> => {
  // 后端无 get-by-type 端点：改为 list 查询并取第一个
  return request({
    url: `/sys-dict-type/list`,
    method: 'GET',
    params: { dictType }
  }).then((res: any) => {
    const list = res?.data || res; // 兼容 Result<List>
    const item = Array.isArray(list) ? list[0] : null;
    return { code: 200, msg: 'ok', data: item } as any;
  })
}

/**
 * 分页列表查询
 * @param params 查询参数
 * @returns 分页列表响应
 */
export const getDictTypePageList = (params?: DictTypePageQueryParams): Promise<DictTypePageListResponse> => {
  return request({
    url: '/sys-dict-type/page',
    method: 'GET',
    params
  })
}

/**
 * 全量列表查询
 * @param params 查询参数
 * @returns 列表响应
 */
export const getDictTypeList = (params?: DictTypeQueryParams): Promise<DictTypeListResponse> => {
  return request({
    url: '/sys-dict-type/list',
    method: 'GET',
    params
  })
}

/**
 * 创建字典类型
 * @param data 字典类型创建数据
 * @returns 创建响应
 */
export const createDictType = (data: CreateDictTypeParams): Promise<ResponseData<DictType>> => {
  return request({
    url: '/sys-dict-type',
    method: 'POST',
    data
  })
}

/**
 * 更新字典类型
 * @param id 字典类型ID
 * @param data 字典类型更新数据
 * @returns 更新响应
 */
export const updateDictType = (
  id: number | string,
  data: UpdateDictTypeParams
): Promise<ResponseData<DictType>> => {
  return request({
    url: `/sys-dict-type`,
    method: 'PUT',
    data: { dictId: id, ...data }
  })
}

/**
 * 根据id删除字典类型
 * @param id 字典类型ID
 * @returns 删除响应
 */
export const deleteDictType = (id: number | string): Promise<ResponseData<any>> => {
  return request({
    url: `/sys-dict-type/${id}`,
    method: 'DELETE'
  })
}

/**
 * 查询 dictName 和 dictType 的 id-name 列表
 * 后端：GET /sys-dict-type/list-id-name
 */
export const getDictTypeListIdName = (
  params?: DictTypeQueryParams
): Promise<DictTypeIdNameListResponse> => {
  return request({
    url: '/sys-dict-type/list-id-name',
    method: 'GET',
    params
  })
}
