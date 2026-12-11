import request from '@/utils/request'
import type { ResponseData } from '../../types'
import type {
  AoiFromFieldsResponse,
  PrescriptionChunkCompleteResult,
  PrescriptionChunkInitResult,
  PrescriptionChunkStatusResult,
  PrescriptionInputPreview,
  PrescriptionPresignUrlResult,
  PrescriptionTask,
  PrescriptionTaskPageResponse,
  RenderTilesMeta
} from './types'
import { getToken } from '@/utils/auth'
import { getStoredActiveFarmId } from '@/utils/farm-context'

const BASE = '/business/busi/prescription-task'
const apiBase = () => (import.meta.env?.VITE_BASE_API || '/api').replace(/\/$/, '')

export type BusiTaskCreateBody = {
  farmId?: string
  taskName: string
  taskDesc?: string
  algorithmMode: string
  aoiGeojson?: string
  repLocation?: string
  inputParams?: Record<string, unknown>
  fieldIds?: string[]
  testOnly?: boolean
  testRunId?: string
  clipConfirmed?: boolean
}

export type BusiTaskFileBody = {
  fileRole: string
  originalName: string
  storagePath: string
  fileSize?: number
  mimeType?: string
}

export const createBusiPrescriptionTask = (data: BusiTaskCreateBody): Promise<ResponseData<string>> =>
  request({ url: BASE, method: 'POST', data })

export const updateBusiPrescriptionTask = (id: string, data: BusiTaskCreateBody) =>
  request({ url: `${BASE}/${id}`, method: 'PUT', data })

export const deleteBusiPrescriptionTask = (id: string) =>
  request({ url: `${BASE}/${id}`, method: 'DELETE' })

export const getBusiPrescriptionTaskById = (id: string): Promise<ResponseData<PrescriptionTask>> =>
  request({ url: `${BASE}/${id}`, method: 'GET' })

export const getBusiPrescriptionTaskPage = (
  params?: Record<string, unknown>
): Promise<PrescriptionTaskPageResponse> =>
  request({ url: `${BASE}/page`, method: 'GET', params })

export const addBusiPrescriptionTaskFile = (id: string, data: BusiTaskFileBody): Promise<ResponseData<string>> =>
  request({ url: `${BASE}/${id}/files`, method: 'POST', data })

export const generateBusiPrescriptionTask = (id: string): Promise<ResponseData<PrescriptionTask>> =>
  request({ url: `${BASE}/${id}/generate`, method: 'POST', timeout: 1000 * 180 })

export const clipBusiPrescriptionTaskInputs = (id: string) =>
  request({ url: `${BASE}/${id}/spatial/clip`, method: 'POST', params: { confirmed: true }, timeout: 1000 * 180 })

export const initBusiPrescriptionChunkUpload = (
  id: string,
  data: {
    originalName: string
    fileSize: number
    contentType?: string
    partSize?: number
    fileRole?: string
  }
): Promise<ResponseData<PrescriptionChunkInitResult>> =>
  request({ url: `${BASE}/${id}/upload/chunk/init`, method: 'POST', data, timeout: 1000 * 60 })

export const uploadBusiPrescriptionChunk = (
  id: string,
  params: {
    uploadSessionId: string
    chunkIndex: number
    file: Blob
    onProgress?: (percent: number) => void
  }
) => {
  const formData = new FormData()
  formData.append('uploadSessionId', params.uploadSessionId)
  formData.append('chunkIndex', String(params.chunkIndex))
  formData.append('file', params.file)
  return request({
    url: `${BASE}/${id}/upload/chunk`,
    method: 'POST',
    data: formData,
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 1000 * 300,
    onUploadProgress: params.onProgress
      ? (e: { loaded: number; total?: number }) => {
          const total = e.total || 0
          params.onProgress?.(total > 0 ? Math.round((e.loaded / total) * 100) : 0)
        }
      : undefined
  })
}

export const completeBusiPrescriptionChunkUpload = (
  id: string,
  uploadSessionId: string
): Promise<ResponseData<PrescriptionChunkCompleteResult>> =>
  request({
    url: `${BASE}/${id}/upload/chunk/complete`,
    method: 'POST',
    params: { uploadSessionId },
    timeout: 1000 * 120
  })

export const abortBusiPrescriptionChunkUpload = (id: string, uploadSessionId: string) =>
  request({
    url: `${BASE}/${id}/upload/chunk/abort`,
    method: 'POST',
    params: { uploadSessionId },
    timeout: 1000 * 30
  })

export const getBusiPrescriptionChunkUploadStatus = (
  id: string,
  uploadSessionId?: string
): Promise<ResponseData<PrescriptionChunkStatusResult>> =>
  request({
    url: `${BASE}/${id}/upload/chunk/status`,
    method: 'GET',
    params: uploadSessionId ? { uploadSessionId } : undefined,
    timeout: 1000 * 30
  })

/** 构建新栈 SSE URL（Bearer 由 fetch-event-source 头传递） */
export function buildBusiPrescriptionEventsUrl(taskId: string): string {
  return `${apiBase()}${BASE}/${encodeURIComponent(taskId)}/events`
}

export function buildBusiEventsAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    Accept: 'text/event-stream',
    Authorization: `Bearer ${getToken() || ''}`
  }
  const farmId = getStoredActiveFarmId()
  if (farmId) headers['X-Farm-Id'] = farmId
  return headers
}

export function buildBusiTaskWmsUrl(taskId: string): string {
  return `${apiBase()}${BASE}/${encodeURIComponent(taskId)}/map/wms`
}

export const getBusiPrescriptionInputPreview = (
  id: string
): Promise<ResponseData<PrescriptionInputPreview>> =>
  request({
    url: `${BASE}/${id}/input-preview`,
    method: 'GET',
    timeout: 1000 * 60
  })

export const getBusiPrescriptionRenderTilesMeta = (
  id: string
): Promise<ResponseData<RenderTilesMeta>> =>
  request({ url: `${BASE}/${id}/render-tiles/meta`, method: 'GET' })

export const downloadBusiPrescriptionTif = (id: string): Promise<Blob> =>
  request({ url: `${BASE}/${id}/download/tif`, method: 'GET', responseType: 'blob' })

export const downloadBusiPrescriptionZip = (id: string): Promise<Blob> =>
  request({ url: `${BASE}/${id}/download/zip`, method: 'GET', responseType: 'blob' })

export const downloadBusiPrescriptionOverlay = (id: string): Promise<Blob> =>
  request({ url: `${BASE}/${id}/download/overlay`, method: 'GET', responseType: 'blob' })

export const downloadBusiPrescriptionPdf = (id: string): Promise<Blob> =>
  request({ url: `${BASE}/${id}/download/pdf`, method: 'GET', responseType: 'blob' })

export const downloadBusiPrescriptionArtifact = (id: string, artifactName: string): Promise<Blob> =>
  request({
    url: `${BASE}/${id}/download/artifact/${encodeURIComponent(artifactName)}`,
    method: 'GET',
    responseType: 'blob'
  })

export const getBusiPrescriptionTifPresignUrl = (
  id: string
): Promise<ResponseData<PrescriptionPresignUrlResult>> =>
  request({ url: `${BASE}/${id}/download/tif-url`, method: 'GET' })

export const getBusiPrescriptionZipPresignUrl = (
  id: string
): Promise<ResponseData<PrescriptionPresignUrlResult>> =>
  request({ url: `${BASE}/${id}/download/zip-url`, method: 'GET' })

export const getBusiPrescriptionPreviewPresignUrl = (
  id: string
): Promise<ResponseData<PrescriptionPresignUrlResult>> =>
  request({ url: `${BASE}/${id}/download/preview-url`, method: 'GET' })

export const regenerateBusiPrescriptionZip = (id: string) =>
  request({
    url: `${BASE}/${id}/zip/regenerate`,
    method: 'POST',
    timeout: 1000 * 60
  })

export function buildBusiRenderTileUrl(taskId: string, z: number, x: number, y: number) {
  return `${apiBase()}${BASE}/${encodeURIComponent(taskId)}/render-tiles/${z}/${x}/${y}.png`
}

export function buildBusiRenderTileUrlTemplate(taskId: string) {
  return `${apiBase()}${BASE}/${encodeURIComponent(taskId)}/render-tiles/{z}/{x}/{y}.png`
}

/** COG 运维（台账为 busi.cog_transfer；id=处方任务 ID） */
export const getBusiCogTransferPage = (
  params?: Record<string, unknown>
): Promise<ResponseData<{ rows?: unknown[]; total?: number }>> =>
  request({
    url: '/admin/cog-transfer/page',
    method: 'GET',
    params,
    timeout: 1000 * 30
  })

export const retryBusiCogTransfer = (prescriptionTaskId: string) =>
  request({
    url: `/admin/cog-transfer/${encodeURIComponent(prescriptionTaskId)}/retry`,
    method: 'POST',
    timeout: 1000 * 30
  })

/** 处方删除后异步清理 job（运维日志） */
export type BusiCleanupJob = {
  id?: string
  taskId?: string
  algorithmMode?: string
  status?: string
  attempt?: number
  maxAttempt?: number
  lastError?: string
  snapshot?: string
  createdTime?: string
  updatedTime?: string
  startedTime?: string
  finishedTime?: string
}

export const getBusiCleanupJobPage = (
  params?: Record<string, unknown>
): Promise<ResponseData<{ rows?: BusiCleanupJob[]; total?: number }>> =>
  request({
    url: `${BASE}/cleanup-jobs`,
    method: 'GET',
    params,
    timeout: 1000 * 30
  })

export const retryBusiCleanupJob = (jobId: string) =>
  request({
    url: `${BASE}/cleanup-jobs/${encodeURIComponent(jobId)}/retry`,
    method: 'POST',
    timeout: 1000 * 30
  })

export const buildBusiPrescriptionAoiFromFields = (data: {
  fieldIds: string[]
}): Promise<AoiFromFieldsResponse> =>
  request({ url: `${BASE}/aoi/from-fields`, method: 'POST', data })

export const queryBusiFieldsByBbox = (data: Record<string, unknown>) =>
  request({ url: `${BASE}/fields/query-by-bbox`, method: 'POST', data })

