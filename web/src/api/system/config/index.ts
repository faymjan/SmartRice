/*
 * @Author: Auto Generated
 * @Date: 2026-04-10
 * @Description: 参数配置 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import {
  SysConfig,
  SysConfigDetailResponse,
  SysConfigPageListResponse,
  SysConfigListResponse,
  SysConfigPageQueryParams,
  SysConfigQueryParams,
  CreateSysConfigParams,
  UpdateSysConfigParams
} from './types'

/**
 * 根据 id 查询参数配置详情
 */
export const getSysConfigById = (id: number | string): Promise<SysConfigDetailResponse> => {
  return request({
    url: `/sys-config/${id}`,
    method: 'GET'
  })
}

/**
 * 参数配置分页列表查询
 */
export const getSysConfigPageList = (
  params?: SysConfigPageQueryParams
): Promise<SysConfigPageListResponse> => {
  return request({
    url: '/sys-config/page',
    method: 'GET',
    params
  })
}

/**
 * 参数配置全量列表查询
 */
export const getSysConfigList = (params?: SysConfigQueryParams): Promise<SysConfigListResponse> => {
  return request({
    url: '/sys-config/list',
    method: 'GET',
    params
  })
}

/**
 * 创建参数配置
 */
export const createSysConfig = (data: CreateSysConfigParams): Promise<ResponseData<SysConfig>> => {
  return request({
    url: '/sys-config',
    method: 'POST',
    data
  })
}

/**
 * 更新参数配置
 */
export const updateSysConfig = (
  id: number | string,
  data: UpdateSysConfigParams
): Promise<ResponseData<SysConfig>> => {
  return request({
    url: '/sys-config',
    method: 'PUT',
    data: { configId: id, ...data }
  })
}

/**
 * 根据 id 删除参数配置
 */
export const deleteSysConfig = (id: number | string): Promise<ResponseData<any>> => {
  return request({
    url: `/sys-config/${id}`,
    method: 'DELETE'
  })
}

/**
 * 更新全局仿真接口 token（对齐后端 PUT /sys-config/update-simulation-api-token）
 */
export const updateSimulationApiToken = (): Promise<ResponseData<void>> => {
  return request({
    url: '/sys-config/update-simulation-api-token',
    method: 'PUT'
  })
}
