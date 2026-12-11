/*
 * @Author: Auto Generated
 * @Date: 2026-04-17
 * @Description: 大屏统计 API
 */

import request from '@/utils/request'
import type {
  FieldStatisticResponse,
  ScreenFieldDetailQuery,
  ScreenFieldDetailResponse,
  ScreenFieldHistoryQuery,
  ScreenFieldHistoryResponse,
  ScreenFieldOperationsResponse,
  ScreenGrowthPhenologyResponse,
  ScreenFieldListQuery,
  ScreenFieldListResponse
} from './types'

/**
 * 田块信息统计接口
 * 后端：/business/screen/field-statistic
 */
export const getFieldStatistic = (): Promise<FieldStatisticResponse> => {
  return request({
    url: '/business/screen/field-statistic',
    method: 'GET'
  })
}

/**
 * 全量田块列表（含 GeoJSON 几何）
 * 后端：/business/screen/field-list
 */
export const getScreenFieldList = (params?: ScreenFieldListQuery): Promise<ScreenFieldListResponse> => {
  return request({
    url: '/business/screen/field-list',
    method: 'GET',
    params
  })
}

/**
 * 田块公开详情（移动扫码页 / 弹窗二维码）
 * 后端：GET /business/screen/field-detail/{id}
 */
export const getScreenFieldDetail = (
  id: number | string,
  params?: ScreenFieldDetailQuery
): Promise<ScreenFieldDetailResponse> => {
  return request({
    url: `/business/screen/field-detail/${id}`,
    method: 'GET',
    params
  })
}

/**
 * 田块指标历史（移动详情历史分析）
 * 后端：GET /business/screen/field-detail/{id}/history
 */
export const getScreenFieldHistory = (
  id: number | string,
  params: ScreenFieldHistoryQuery
): Promise<ScreenFieldHistoryResponse> => {
  return request({
    url: `/business/screen/field-detail/${id}/history`,
    method: 'GET',
    params
  })
}

/**
 * 已登录用户的田间作业只读记录。
 * 后端：GET /business/screen/field-detail/{id}/operations
 */
export const getScreenFieldOperations = (
  id: number | string
): Promise<ScreenFieldOperationsResponse> => {
  return request({
    url: `/business/screen/field-detail/${id}/operations`,
    method: 'GET'
  })
}

/**
 * 沙盘【水稻生育期】面板数据
 * 后端：GET /business/screen/growth-phenology
 */
export const getScreenGrowthPhenology = (
  cropType = '1'
): Promise<ScreenGrowthPhenologyResponse> => {
  return request({
    url: '/business/screen/growth-phenology',
    method: 'GET',
    params: { cropType }
  })
}

