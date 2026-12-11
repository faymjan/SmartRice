import type { Cartesian3, Color, Entity, Viewer } from 'cesium'

/** 与 cesium-draw GraphicType 对齐的核心标绘类型 */
export enum DrawGraphicType {
  POINT = 'point',
  POLYLINE = 'polyline',
  POLYGON = 'polygon',
  RECTANGLE = 'rectangle'
}

export type DrawMode = `${DrawGraphicType}`

export type Wgs84Position = {
  lng: number
  lat: number
  alt?: number
}

export type DrawStyleOptions = {
  point?: {
    pixelSize?: number
    color?: Color
    outlineColor?: Color
    outlineWidth?: number
  }
  polyline?: {
    width?: number
    material?: Color
    clampToGround?: boolean
  }
  polygon?: {
    material?: Color
    outline?: boolean
    outlineColor?: Color
    outlineWidth?: number
    perPositionHeight?: boolean
  }
  rectangle?: {
    material?: Color
    outline?: boolean
    outlineColor?: Color
    outlineWidth?: number
  }
}

export type DrawCompletePayload = {
  type: DrawGraphicType
  /** GeoJSON Geometry 对象 */
  geometry: GeoJSON.Geometry
  /** GeoJSON Geometry 字符串 */
  geojson: string
  positions: Wgs84Position[]
  entity?: Entity
}

export type DrawCompleteCallback = (payload: DrawCompletePayload) => void

export type CesiumDrawManagerOptions = {
  layerName?: string
  clampToGround?: boolean
  style?: DrawStyleOptions
}

export type Wgs84Bbox = {
  west: number
  south: number
  east: number
  north: number
}

export type ActiveDrawSession = {
  type: DrawGraphicType
  positions: Cartesian3[]
  entity: Entity | null
  outlineEntity: Entity | null
  vertexEntities: Entity[]
  /** 矩形实时 bbox（度） */
  liveBbox?: Wgs84Bbox
  /** 矩形预览拾取失败时沿用的上一帧有效点 */
  lastPreviewCartesian?: Cartesian3 | null
}

export type PickCartesianFn = (viewer: Viewer, pixel: import('cesium').Cartesian2) => Cartesian3 | null
