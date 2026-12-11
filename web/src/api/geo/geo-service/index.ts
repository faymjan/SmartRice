/*
 * @Author: Auto Generated
 * @Date: 2026-04-14
 * @Description: 地理服务（POI检索）API
 */

import request from '@/utils/request'
import type {
  DistrictSearchQuery,
  DistrictSearchResponse,
  DistrictTreeResponse,
  DriverRoutePlanningQuery,
  DriverRoutePlanningResponse,
  GeocodingQuery,
  GeocodingResponse,
  PoiSearchQuery,
  PoiSearchResponse,
  ReverseGeocodingQuery,
  ReverseGeocodingResponse,
  WeatherQuery,
  WeatherResponse
} from './types'

/**
 * 查询城市天气信息
 * 后端：GET /geo-service/weather
 */
export const queryWeather = (params: WeatherQuery): Promise<WeatherResponse> => {
  return request({
    url: '/geo-service/weather',
    method: 'GET',
    params
  })
}

/**
 * POI 检索（地名搜索）
 * 后端：POST /geo-service/poi-search
 */
export const poiSearch = (data: PoiSearchQuery): Promise<PoiSearchResponse> => {
  return request({
    url: '/geo-service/poi-search',
    method: 'POST',
    data
  })
}

/**
 * 地理编码
 * 后端：POST /geo-service/geocoding
 */
export const geocoding = (params: GeocodingQuery): Promise<GeocodingResponse> => {
  return request({
    url: '/geo-service/geocoding',
    method: 'POST',
    params
  })
}

/**
 * 逆地理编码
 * 后端：POST /geo-service/reverse-geocoding
 */
export const reverseGeocoding = (params: ReverseGeocodingQuery): Promise<ReverseGeocodingResponse> => {
  return request({
    url: '/geo-service/reverse-geocoding',
    method: 'POST',
    params
  })
}

/**
 * 驾车路径规划
 * 后端：POST /geo-service/driver-route-planing
 */
export const driverRoutePlanning = (data: DriverRoutePlanningQuery): Promise<DriverRoutePlanningResponse> => {
  return request({
    url: '/geo-service/driver-route-planing',
    method: 'POST',
    data
  })
}

/**
 * 行政区划查询
 * 后端：POST /geo-service/district-search
 */
export const districtSearch = (data: DistrictSearchQuery): Promise<DistrictSearchResponse> => {
  return request({
    url: '/geo-service/district-search',
    method: 'POST',
    data
  })
}

/**
 * 行政区划树（本地资源）
 * 后端：GET /geo-service/district-tree
 */
export const districtTree = (): Promise<DistrictTreeResponse> => {
  return request({
    url: '/geo-service/district-tree',
    method: 'GET'
  })
}
