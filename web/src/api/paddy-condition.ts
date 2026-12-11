import request from '@/utils/request'

export type PaddyConditionProductStatus =
  | 'ACTIVE_VERIFIED'
  | 'SOURCE_RASTER_PENDING'
  | 'SOURCE_DATA_REQUIRED'

export interface PaddyConditionWmsMetadata {
  workspace: string
  layerName: string
  styleName?: string | null
  crs: string
  bbox: string
  checksumSha256: string
}

export interface PaddyConditionLegendMetadata {
  available: boolean
  format: string
  styleName?: string | null
  legend_title?: string | null
  legend_unit?: string | null
  legend_classes?: PaddyConditionLegendClass[]
  break_provenance?: string | null
  semantic_key?: string | null
  year?: number | null
  applicable_years?: number[]
  classification_type?: 'DISCRETE_INTERVALS' | null
  breaks?: number[]
  labels?: string[]
  colors?: string[]
  nodata_color?: string | null
  nodata_label?: string | null
  nodata_rendering?: 'TRANSPARENT_WMS_WHITE_JPG' | null
  source?: 'AUTHORITATIVE_JPG' | null
  source_version?: string | null
}

export interface PaddyConditionLegendClass {
  order: number
  label: string
  color: string
  min: number | null
  max: number | null
  operator: string
}

export interface PaddyConditionPreviewMetadata {
  sourceYear: number
  filename: string
  url: string
  mediaType: 'image/jpeg'
  checksumSha256: string
  sourceType: 'AUTHORITATIVE_JPG'
  sourceReference: string
  displayFilename: string
  displayUrl: string
  displayChecksumSha256: string
  display: PaddyConditionPreviewDisplayMetadata
  assetId: string
  version: string
  contentHash: string
  displayPreviewUrl: string
  originalAssetUrl: string
  width: number
  height: number
  bytes: number
  mimeType: 'image/jpeg'
}

export interface PaddyConditionPreviewDisplayMetadata {
  sourceWidth: number
  sourceHeight: number
  safeCropRect: PaddyConditionPreviewSafeCropRect
  displayAspectRatio: number
  legendEmbedded: boolean
  cropSource: 'OUTER_CONNECTED_NEAR_WHITE_MARGIN_REVIEWED' | 'FULL_IMAGE_FAIL_CLOSED'
  cropVerified: boolean
  displayWidth: number
  displayHeight: number
}

export interface PaddyConditionPreviewSafeCropRect {
  x: number
  y: number
  width: number
  height: number
}

export interface PaddyConditionProduct {
  year: number
  semanticKey: string
  displayLabel: string
  unit?: string | null
  growthStage?: string | null
  status: PaddyConditionProductStatus
  available: boolean
  source?: string | null
  acquisitionStart?: string | null
  acquisitionEnd?: string | null
  wms?: PaddyConditionWmsMetadata | null
  legend?: PaddyConditionLegendMetadata | null
  preview?: PaddyConditionPreviewMetadata | null
}

export interface PaddyConditionCatalog {
  year: number
  expectedProductCount: number
  products: PaddyConditionProduct[]
}

export const getPaddyConditionCatalog = (year: number, signal?: AbortSignal) =>
  request.get<unknown, { data?: PaddyConditionCatalog }>('/business/paddy-condition/catalog', {
    params: { year },
    signal
  })

export const getPaddyConditionYears = () =>
  request.get<unknown, { data?: number[] }>('/business/paddy-condition/catalog/years')
