/*
 * @Author: Auto Generated
 * @Date: 2026-04-14
 * @Description: 地理服务 API Type Definitions
 */

import { ResponseData } from '../../types'

/**
 * 天气查询参数
 * 后端：GET /geo-service/weather
 */
export interface WeatherQuery {
  /**
   * 城市名称（可选）
   * - 为空时后端会使用配置中的默认城市
   */
  cityName?: string
}

/**
 * 天气信息（精简版）
 * 对应后端：WeatherInfoVO（二次处理后）
 */
export interface WeatherInfo {
  /** 城市名称（展示用） */
  cityName?: string
  /** 天气现象（主类别），例如：Clouds、Rain */
  weatherMain?: string
  /** 天气现象（描述），例如：阴，多云 */
  weatherDescription?: string
  /** 当前温度（摄氏度，取决于 units 配置） */
  temperature?: number
  /** 体感温度（摄氏度，取决于 units 配置） */
  feelsLike?: number
  /** 湿度（%） */
  humidity?: number
  /** 风速（米/秒） */
  windSpeed?: number
  /** 风向角度（0-360） */
  windDeg?: number
  /** 天气图标代码，例如：04d */
  icon?: string
  /** 更新时间（Unix 时间戳，秒） */
  updateTime?: number
}

/**
 * 天气查询响应
 */
export interface WeatherResponse extends ResponseData<WeatherInfo> {}

/**
 * POI 检索请求参数
 * 后端：POST /geo-service/poi-search
 * 说明：后端已支持仅传 keyWord，其它字段可选
 */
export interface PoiSearchQuery {
  /** 搜索关键词（必填） */
  keyWord: string
  /** 查询范围："minx,miny,maxx,maxy"（可选） */
  mapBound?: string
  /** 查询级别：1-18（可选） */
  level?: number
  /** 指定行政区国标码（可选） */
  specify?: string
  /** 查询类型：1 普通；7 地名（可选） */
  queryType?: number
  /** 起始位：0-300（可选） */
  start?: number
  /** 返回条数：1-300（可选） */
  count?: number
  /** 数据分类（可选，逗号分隔） */
  dataTypes?: string
  /** 返回信息类别：1 基本；2 详细（可选） */
  show?: number
  [key: string]: any
}

/**
 * 单条 POI 信息
 * 对应后端：PoiSearchInfoVO
 * 说明：当 show=1（基础信息）时，部分详细字段为 null；
 * 当 show=2（详细信息）时，返回更完整字段。
 */
export interface PoiSearchInfo {
  /** 英文名称（show=2 才返回，否则可能为 null） */
  ename?: string
  /** 英文地址（show=2 才返回，否则可能为 null） */
  eaddress?: string
  /** 中文地址 */
  address?: string
  /** 省份编码（show=2 才返回，否则可能为 null） */
  provinceCode?: string
  /** 区县名称（show=2 才返回，否则可能为 null） */
  county?: string
  /** 类型名称（show=2 才返回，否则可能为 null） */
  typeName?: string
  /** 数据来源 */
  source?: string
  /** 经纬度坐标，格式："经度,纬度" */
  lonlat?: string
  /** 类型编码（show=2 才返回，否则可能为 null） */
  typeCode?: string
  /** 区县编码（show=2 才返回，否则可能为 null） */
  countyCode?: string
  /** 省份名称（show=2 才返回，否则可能为 null） */
  province?: string
  /** 电话 */
  phone?: string
  /** POI 类型 */
  poiType?: string
  /** 名称 */
  name?: string
  /** 热点 ID */
  hotPointID?: string
  [key: string]: any
}

/**
 * POI 检索结果（后端 VO）
 */
export interface PoiSearchResult {
  total: number
  pageNo: number
  pageSize: number
  rows: PoiSearchInfo[]
}

/**
 * POI 检索响应
 */
export interface PoiSearchResponse extends ResponseData<PoiSearchResult> {}

/**
 * 地理编码请求参数
 * 后端：POST /geo-service/geocoding（RequestParam）
 */
export interface GeocodingQuery {
  /** 地址关键词 */
  keyWord: string
}

/**
 * 地理编码结果（后端 VO）
 */
export interface GeocodingInfo {
  score?: number
  level?: string
  lon?: string
  lat?: string
  keyWord?: string
}

/**
 * 地理编码响应
 */
export interface GeocodingResponse extends ResponseData<GeocodingInfo> {}

/**
 * 逆地理编码请求参数
 * 后端：POST /geo-service/reverse-geocoding（RequestParam）
 */
export interface ReverseGeocodingQuery {
  longitude: number
  latitude: number
}

/**
 * 逆地理编码结果（后端 VO）
 */
export interface ReverseGeocodingInfo {
  formattedAddress?: string
  location?: {
    lon?: number
    lat?: number
  }
  addressComponent?: {
    address?: string
    city?: string
    road?: string
    poiPosition?: string
    addressPosition?: string
    roadDistance?: number
    poi?: string
    poiDistance?: string
    addressDistance?: number
  }
}

/**
 * 逆地理编码响应
 */
export interface ReverseGeocodingResponse extends ResponseData<ReverseGeocodingInfo> {}

/**
 * 驾车路径规划请求参数
 * 后端：POST /geo-service/driver-route-planing
 */
export interface DriverRoutePlanningQuery {
  /** 起点经纬度，格式："116.35506,39.92277" */
  orig: string
  /** 终点经纬度，格式："116.39751,39.90854" */
  dest: string
  /** 途经点（可选），格式："lon,lat;lon,lat" */
  mid?: string
  /** 路线类型：0最快（默认）1最短 2避开高速 3步行 */
  style?: string
}

/**
 * 驾车路径规划结果
 * 说明：后端当前直接透传天地图 XML->JSON 的对象结构
 */
export type DriverRoutePlanningResult = Record<string, any>

/**
 * 驾车路径规划响应
 */
export interface DriverRoutePlanningResponse extends ResponseData<DriverRoutePlanningResult> {}

/**
 * 行政区划查询请求参数
 * 后端：POST /geo-service/district-search
 */
export interface DistrictSearchQuery {
  /** 关键字（行政区划名称或行政区划编码） */
  keyword: string
  /** 下级行政区级数：0-3（可选） */
  childLevel?: number
  /** 是否返回轮廓数据（可选） */
  extensions?: boolean
}

/**
 * 行政区划信息
 */
export interface DistrictInfo {
  gb?: string
  pgb?: string
  name?: string
  boundary?: string
  center?: {
    lng?: number
    lat?: number
  }
  level?: number
  children?: DistrictInfo[]
}

/**
 * 行政区划查询响应
 */
export interface DistrictSearchResponse extends ResponseData<DistrictInfo> {}

/**
 * 行政区划树节点（省-市-县/区）
 */
export interface DistrictTreeNode {
  code: string
  name: string
  children?: DistrictTreeNode[]
}

/**
 * 行政区划树响应
 */
export interface DistrictTreeResponse extends ResponseData<DistrictTreeNode[]> {}
