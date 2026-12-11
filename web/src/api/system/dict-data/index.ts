/*
 * @Author: Auto Generated
 * @Date: 2026-02-08
 * @Description: 字典数据 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import {
  DictData,
  DictDataPageQueryParams,
  DictDataQueryParams,
  CreateDictDataParams,
  UpdateDictDataParams,
  DictDataDetailResponse,
  DictDataPageListResponse,
  DictDataListResponse
} from './types'

/**
 * 根据id查询字典数据详情
 * @param id 字典数据ID
 * @returns 字典数据详情响应
 */
export const getDictDataById = (id: number | string): Promise<DictDataDetailResponse> => {
  return request({
    url: `/sys-dict-data/${id}`,
    method: 'GET'
  })
}

/**
 * 根据字典类型获取所有数据（前端常用）
 * @param dictType 字典类型标识
 * @returns 字典数据列表响应
 */
export const getDictDataByType = (dictType: string): Promise<DictDataListResponse> => {
  return request({
    url: `/sys-dict-data/list-by-type/${dictType}`,
    method: 'GET'
  })
}

/**
 * 分页列表查询
 * @param params 查询参数
 * @returns 分页列表响应
 */
export const getDictDataPageList = (params?: DictDataPageQueryParams): Promise<DictDataPageListResponse> => {
  return request({
    url: '/sys-dict-data/page',
    method: 'GET',
    params
  })
}

/**
 * 全量列表查询
 * @param params 查询参数
 * @returns 列表响应
 */
export const getDictDataList = (params?: DictDataQueryParams): Promise<DictDataListResponse> => {
  return request({
    url: '/sys-dict-data/list',
    method: 'GET',
    params
  })
}

/**
 * 创建字典数据
 * @param data 字典数据创建数据
 * @returns 创建响应
 */
export const createDictData = (data: CreateDictDataParams): Promise<ResponseData<DictData>> => {
  return request({
    url: '/sys-dict-data',
    method: 'POST',
    data
  })
}

/**
 * 更新字典数据
 * @param id 字典数据ID
 * @param data 字典数据更新数据
 * @returns 更新响应
 */
export const updateDictData = (
  id: number | string,
  data: UpdateDictDataParams
): Promise<ResponseData<DictData>> => {
  return request({
    url: `/sys-dict-data`,
    method: 'PUT',
    data: { dictCode: id, ...data }
  })
}

/**
 * 根据id删除字典数据
 * @param id 字典数据ID
 * @returns 删除响应
 */
export const deleteDictData = (id: number | string): Promise<ResponseData<any>> => {
  return request({
    url: `/sys-dict-data/${id}`,
    method: 'DELETE'
  })
}
