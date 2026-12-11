import type { ResponseData } from '../../types'
import type { ScreenSoilField } from '../screen/types'

export type PrescriptionAlgorithmMode = 'satellite' | 'rgb' | 'uav_multispectral'
export type PrescriptionTaskStatus =
  | 'draft'
  | 'scene_ready'
  | 'running'
  | 'success'
  | 'failed'
  | 'cancelled'

export type PrescriptionInputParams = Record<string, unknown>

export interface PrescriptionTaskFieldItem {
  id?: string
  fieldId?: string
  fieldName?: string
  fieldCode?: string
  cropType?: string
  area?: number
  sort?: number
}

export interface PrescriptionTaskFileItem {
  id?: string
  fileRole?: string
  originalName?: string
  storagePath?: string
  fileSize?: number
  farmId?: string
  scopeStatus?: 'WITHIN' | 'PARTIAL_OVERLAP' | 'OUTSIDE' | 'UNKNOWN' | 'CLIPPED' | 'UNRESOLVED'
  sourceCrs?: string
  scopeReason?: string
}

export interface PrescriptionMapServiceManifest {
  workspace?: string
  layerName?: string
  wmsUrl?: string
  wmsGetmapLayers?: string
  legendSnapshot?: {
    zones?: Array<{
      id?: number | string
      name?: string
      label?: string
      color?: string
    }>
  }
  latLonBbox?: number[]
}

export interface PrescriptionPresignUrlResult {
  key?: string
  method?: string
  url?: string
  expireInSeconds?: number
}

export interface PrescriptionStorageObjectMeta {
  objectKey?: string
  contentType?: string
  sizeBytes?: number
  status?: 'uploaded' | 'skipped' | 'failed'
  errorCode?: string
  errorMessage?: string
}

export interface PrescriptionArtifactStorage {
  backend?: 'rustfs' | 'local-only'
  bucket?: string
  uploadedAt?: string
  status?: 'complete' | 'partial' | 'local-only' | 'pending'
  objects?: {
    prescriptionTif?: PrescriptionStorageObjectMeta
    previewTif?: PrescriptionStorageObjectMeta
    djiZip?: PrescriptionStorageObjectMeta
  }
  failures?: Array<{
    artifact?: string
    errorCode?: string
    errorMessage?: string
    occurredAt?: string
  }>
}

export interface PrescriptionArtifactManifest {
  [key: string]: unknown
  prescriptionTifUrl?: string
  prescriptionTifPresignUrl?: string
  overlayPngUrl?: string
  previewPresignUrl?: string
  zipUrl?: string
  zipPresignUrl?: string
  tileMetaUrl?: string
  tileUrlTemplate?: string
  wmsUrl?: string
  mapService?: PrescriptionMapServiceManifest
  mapServices?: PrescriptionMapServiceManifest[]
  mapLifecycle?: {
    state?: 'PUBLISH_PENDING' | 'PUBLISHED' | 'PUBLISH_FAILED' | 'LAYER_MISSING' | 'SOURCE_MISSING'
    layerAvailable?: boolean
    republishable?: boolean
    reasonCode?: string | null
    reconciledAt?: string
  }
  qrCodeBase64?: string
  statistics?: Record<string, unknown>
  legend?: Record<string, unknown>
  storage?: PrescriptionArtifactStorage
}

export interface PrescriptionTask {
  /** 雪花主键，后端 JSON 序列化为 string */
  id?: string
  farmId?: string
  scopeStatus?: string
  farmScopeVersion?: number
  taskName?: string
  taskDesc?: string
  status?: PrescriptionTaskStatus
  statusLabel?: string
  algorithmMode?: PrescriptionAlgorithmMode
  algorithmModeLabel?: string
  fieldCount?: number
  totalArea?: number
  repLocation?: string
  aoiGeojson?: string
  inputParams?: PrescriptionInputParams
  sceneSearchStatus?: string
  candidateScenes?: Array<Record<string, unknown>>
  selectedSceneId?: string
  algorithmTaskId?: string
  algorithmReportId?: string
  executionMode?: string
  resultSummary?: PrescriptionInputParams
  resultJson?: PrescriptionInputParams
  scientificValidity?: {
    status?: 'VALID' | 'INVALIDATED' | 'VALIDITY_REVIEW_REQUIRED' | string
    reason?: string
    recompute_required?: boolean
    algorithm_source_commit?: string
    scientific_provenance?: string
  }
  recomputeRequired?: boolean
  algorithmSourceCommit?: string
  artifactManifest?: PrescriptionArtifactManifest
  errorMessage?: string
  progress?: number
  progressMessage?: string
  analyzeStartTime?: string
  analyzeEndTime?: string
  createTime?: string
  updateTime?: string
  remark?: string
  /** 详情接口：是否已登记 RGB 主影像（本地或对象存储） */
  hasInputImage?: boolean
  /** ZIP 产物包状态：missing|pending|running|ready|failed */
  zipPackageStatus?: string
  /** 归档状态：none|pending|running|success|partial|failed */
  archiveStatus?: string
  /** 归档失败提示（存在 failed 归档项时） */
  archiveError?: string
  zipPackageError?: string
  fields?: PrescriptionTaskFieldItem[]
  files?: PrescriptionTaskFileItem[]
}

export interface PrescriptionTaskPageQuery {
  farmId?: string
  pageNum?: number
  pageSize?: number
  taskName?: string
  status?: PrescriptionTaskStatus | ''
  algorithmMode?: PrescriptionAlgorithmMode | ''
  createTimeStart?: string
  createTimeEnd?: string
}

export interface CreatePrescriptionTaskParams {
  farmId?: string
  taskName: string
  taskDesc?: string
  algorithmMode: PrescriptionAlgorithmMode
  fieldIds?: string[]
  aoiGeojson?: string
  inputParams: PrescriptionInputParams
  remark?: string
  /** 保存后是否自动执行处方生成 */
  autoExecute?: boolean
  clipConfirmed?: boolean
}

export interface UpdatePrescriptionTaskParams extends CreatePrescriptionTaskParams {
  id: string
}

export interface BboxFieldQuery {
  minLng: number
  minLat: number
  maxLng: number
  maxLat: number
}

export interface AoiFromFieldsParams {
  fieldIds: string[]
}

export interface RenderTilesMeta {
  render_rel?: string
  tileUrlTemplate?: string
  tileMetaUrl?: string
  bounds?: number[]
  min_zoom?: number
  max_zoom?: number
}

export type PrescriptionTaskCreateResponse = ResponseData<string>
export type PrescriptionTaskDetailResponse = ResponseData<PrescriptionTask>
export type PrescriptionTaskPageResponse = ResponseData<PrescriptionTask> & { rows?: PrescriptionTask[]; total?: number }
export type BboxFieldListResponse = ResponseData<ScreenSoilField[]>
export type AoiFromFieldsResponse = ResponseData<{ aoiGeojson: string; fieldIds: string[] }>
export type RenderTilesMetaResponse = ResponseData<RenderTilesMeta>

export interface PrescriptionChunkInitParams {
  originalName: string
  fileSize: number
  contentType?: string
  partSize?: number
}

export interface PrescriptionChunkInitResult {
  uploadSessionId?: string
  taskId?: string
  partSize?: number
  partCount?: number
  maxUploadBytes?: number
  expireAt?: string
  expireInSeconds?: number
}

export interface PrescriptionChunkCompleteResult {
  fileId?: string
  taskId?: string
  fileSize?: number
  originalName?: string
  uploadedAt?: string
  scopeStatus?: 'WITHIN' | 'PARTIAL_OVERLAP' | 'OUTSIDE' | 'UNKNOWN' | 'CLIPPED' | 'UNRESOLVED'
  scopeReason?: string
}

export interface PrescriptionChunkStatusResult {
  uploadSessionId?: string
  taskId?: string
  status?: string
  partCount?: number
  partSize?: number
  fileSize?: number
  originalName?: string
  expireAt?: string
  /** 已上传分片号（1-based） */
  uploadedChunkNumbers?: number[]
}

/** 归档任务（tb_prescription_archive_task） */
export interface PrescriptionArchiveTask {
  id?: string
  prescriptionTaskId?: string
  archiveType?: string
  sourceType?: string
  sourcePath?: string
  objectKey?: string
  status?: 'pending' | 'running' | 'success' | 'failed' | 'cancelled'
  retryCount?: number
  errorMessage?: string
  createdTime?: string
  updatedTime?: string
  finishedTime?: string
}

export interface PrescriptionArchiveQuery {
  pageNum?: number
  pageSize?: number
  prescriptionTaskId?: string
  archiveType?: string
  status?: string
}

export interface PrescriptionArchiveSummary {
  archiveStatus: 'none' | 'pending' | 'running' | 'success' | 'partial' | 'failed'
  total: number
  success: number
  failed: number
  pending: number
  running: number
  items: PrescriptionArchiveTask[]
}

/** COG 转换任务（busi.cog_transfer 台账；id=处方任务 ID） */
export interface CogTransferTask {
  id?: string
  prescriptionTaskId?: string
  status?: 'pending' | 'running' | 'success' | 'failed'
  progress?: number
  message?: string
  errorMessage?: string
  retryCount?: number
  cogTaskId?: string
  sourcePath?: string
  cogPath?: string
  cogSize?: number
  bbox?: string
  width?: number
  height?: number
  crs?: string
  createTime?: string
  updateTime?: string
  finishTime?: string
}

export interface CogTransferQuery {
  pageNum?: number
  pageSize?: number
  prescriptionTaskId?: string
  status?: string
}

/** UAV 输入影像预览（RGB 与多光谱详情共用 /input-preview） */
export interface PrescriptionInputPreview {
  /** 文件元数据 */
  inputFile?: {
    fileName?: string
    fileSize?: number
    mimeType?: string
    storageType?: 'local' | 'minio'
    uploadedAt?: string
  }
  /** COG 转换状态：none|pending|running|success|failed */
  cogStatus?: string
  /** COG 转换进度 0-100 */
  cogProgress?: number
  cogMessage?: string
  /** 转换失败原因 */
  cogError?: string
  /** COG Range 下载 URL（success 后可用；供 TIFFImageryProvider 动态切片） */
  cogUrl?: string
  /** 转换后元数据（4326） */
  cogMeta?: {
    bbox?: number[]
    width?: number
    height?: number
    crs?: string
    cogSize?: number
  }
}

/** 算法进度 SSE envelope（Python → Redis → Java → 前端） */
export interface AlgorithmProgressEvent {
  type?: string
  /** progress | succeeded | failed；与 action 同义 */
  event?: string
  /** 与 event 同义（Router envelope 字段） */
  action?: string
  platformTaskId?: string
  algorithmTaskId?: string
  progress?: number | null
  message?: string | null
  stage?: number | null
  ts?: number | null
  payload?: Record<string, unknown>
}
