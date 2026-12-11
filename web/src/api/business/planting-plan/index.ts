import request from '@/utils/request'
import type { ResponseData } from '../../types'
import type {
  BboxFieldListResponse,
  BboxFieldQuery,
  PolygonFieldQuery,
  CreatePlantingPlanParams,
  PlantingPlan,
  PlantingPlanAnalyzeResponse,
  PlantingPlanCreateResponse,
  PlantingPlanDetailResponse,
  PlantingPlanPageQuery,
  PlantingPlanPageResponse,
  CultivationBatchPreflight,
  CultivationBatchPreflightParams,
  CultivationSoilEligibility,
  SamplingDataset,
  SoilDatasetBinding,
  UpdatePlantingPlanParams
} from './types'

export const preflightCultivationBatch = (
  data: CultivationBatchPreflightParams
): Promise<ResponseData<CultivationBatchPreflight>> => {
  return request({ url: '/business/planting-plan/batch/preflight', method: 'POST', data })
}

export const createPlantingPlan = (data: CreatePlantingPlanParams): Promise<PlantingPlanCreateResponse> => {
  return request({ url: '/business/planting-plan', method: 'POST', data })
}

export const updatePlantingPlan = (data: UpdatePlantingPlanParams): Promise<ResponseData<void>> => {
  return request({ url: '/business/planting-plan', method: 'PUT', data })
}

export const deletePlantingPlan = (id: number | string): Promise<ResponseData<void>> => {
  return request({ url: `/business/planting-plan/${id}`, method: 'DELETE' })
}

export const getPlantingPlanById = (id: number | string): Promise<PlantingPlanDetailResponse> => {
  return request({ url: `/business/planting-plan/${id}`, method: 'GET' })
}

export const getPlantingPlanPage = (params?: PlantingPlanPageQuery): Promise<PlantingPlanPageResponse> => {
  return request({ url: '/business/planting-plan/page', method: 'GET', params })
}

export const queryFieldsByBbox = (data: BboxFieldQuery): Promise<BboxFieldListResponse> => {
  return request({ url: '/business/planting-plan/fields/query-by-bbox', method: 'POST', data })
}

export const queryFieldsByPolygon = (data: PolygonFieldQuery): Promise<BboxFieldListResponse> => {
  return request({ url: '/business/planting-plan/fields/query-by-polygon', method: 'POST', data })
}

export const getCultivationSoilEligibility = (
  fieldId: number | string
): Promise<ResponseData<CultivationSoilEligibility>> => {
  return request({
    url: `/business/planting-plan/fields/${fieldId}/soil-eligibility`,
    method: 'GET'
  })
}

export const getSamplingDatasets = (
  fieldId: number | string
): Promise<ResponseData<SamplingDataset[]>> => {
  return request({ url: `/business/planting-plan/fields/${fieldId}/sampling-datasets`, method: 'GET' })
}

export const getCurrentSamplingDatasetBinding = (
  fieldId: number | string
): Promise<ResponseData<SoilDatasetBinding | null>> => {
  return request({ url: `/business/planting-plan/fields/${fieldId}/sampling-dataset-binding`, method: 'GET' })
}

export const bindSamplingDataset = (
  fieldId: number | string,
  datasetId: number | string
): Promise<ResponseData<SoilDatasetBinding>> => {
  return request({
    url: `/business/planting-plan/fields/${fieldId}/sampling-dataset-binding`,
    method: 'PUT',
    data: {
      datasetId,
      provenanceType: 'EXPLICIT_USER',
      provenanceReference: 'SMART_RICE_PLANTING_PLAN_UI'
    }
  })
}

export const analyzePlantingPlan = (id: number | string): Promise<PlantingPlanAnalyzeResponse> => {
  return request({ url: `/business/planting-plan/${id}/analyze`, method: 'POST' })
}

export const getPlantingPlanProgress = (
  id: number | string,
  signal?: AbortSignal
): Promise<PlantingPlanDetailResponse> => {
  return request({ url: `/business/planting-plan/${id}/progress`, method: 'GET', signal })
}

export interface PlantingPlanPdfUrlResult {
  key?: string
  method?: string
  url?: string
  expireInSeconds?: number
}

export const getPlantingPlanPdfUrl = (
  id: number | string
): Promise<ResponseData<PlantingPlanPdfUrlResult>> => {
  return request({ url: `/business/planting-plan/${id}/download/pdf-url`, method: 'GET' })
}

export const downloadPlantingPlanPdf = (id: number | string): Promise<Blob> => {
  return request({
    url: `/business/planting-plan/${id}/download/pdf`,
    method: 'GET',
    responseType: 'blob'
  })
}

export const downloadPlantingPlanJson = (
  id: number | string
): Promise<ResponseData<Record<string, unknown>>> => {
  return request({ url: `/business/planting-plan/${id}/download/json`, method: 'GET' })
}

export type { PlantingPlan, PlantingPlanPageQuery, CreatePlantingPlanParams }
