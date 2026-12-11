/*
 * @Author: Auto Generated
 * @Date: 2026-04-10
 * @Description: 参数配置 API Type Definitions
 */

import { ResponseData } from '../../types'

/**
 * 参数配置信息
 */
export interface SysConfig {
  configId?: string
  configName: string
  configKey: string
  configValue: string
  configType?: string
  createBy?: string
  createTime?: string
  updateBy?: string
  updateTime?: string
  remark?: string
  [key: string]: any
}

/**
 * 分页查询参数
 */
export interface SysConfigPageQueryParams {
  pageNum?: number
  pageSize?: number
  configName?: string
  configKey?: string
  configType?: string
  [key: string]: any
}

/**
 * 普通查询参数
 */
export interface SysConfigQueryParams {
  configName?: string
  configKey?: string
  configType?: string
  [key: string]: any
}

/**
 * 创建参数配置参数
 */
export interface CreateSysConfigParams {
  configName: string
  configKey: string
  configValue: string
  configType?: string
  remark?: string
  [key: string]: any
}

/**
 * 更新参数配置参数
 */
export interface UpdateSysConfigParams {
  configName?: string
  configKey?: string
  configValue?: string
  configType?: string
  remark?: string
  [key: string]: any
}

/**
 * 参数配置详情响应
 */
export interface SysConfigDetailResponse extends ResponseData<SysConfig> {}

/**
 * 参数配置分页列表响应
 * 接口返回格式: { code: 200, rows: SysConfig[], total: number, msg: string }
 */
export interface SysConfigPageListResponse {
  code: number
  msg?: string
  rows: SysConfig[]
  total: number
}

/**
 * 参数配置列表响应
 */
export interface SysConfigListResponse extends ResponseData<SysConfig[]> {}
