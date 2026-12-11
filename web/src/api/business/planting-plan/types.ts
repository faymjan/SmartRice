import type { ResponseData } from '../../types'
import type { ScreenSoilField, ScreenSoilNutrient } from '../screen/types'

export type PlantingPlanStatus = 'draft' | 'running' | 'success' | 'failed'

export type PlantingPlanInputParams = Record<string, unknown>

export interface PlantingPlanFieldItem {
  id?: string
  fieldId?: string
  samplingDatasetId?: string
  fieldName?: string
  fieldCode?: string
  displaySequence?: number | string
  cropType?: string
  area?: number
  sort?: number
}

export interface PlantingPlan {
  /** 雪花主键，后端 JSON 序列化为 string，勿用 Number() */
  id?: string
  farmId?: string
  scopeStatus?: string
  farmScopeVersion?: number
  planName?: string
  planDesc?: string
  status?: PlantingPlanStatus
  statusLabel?: string
  fieldCount?: number
  totalArea?: number
  primaryCropType?: string
  repLongitude?: number
  repLatitude?: number
  repLocation?: string
  inputParams?: PlantingPlanInputParams
  algorithmTaskId?: string
  algorithmReportId?: string
  pdfObjectKey?: string
  resultSummary?: PlantingPlanInputParams
  resultJson?: PlantingPlanInputParams
  errorMessage?: string
  analyzeStartTime?: string
  analyzeEndTime?: string
  createTime?: string
  updateTime?: string
  remark?: string
  fields?: PlantingPlanFieldItem[]
  selectionGeom?: string
  progress?: number
  progressMessage?: string
  totalFields?: number
  completedFields?: number
  runningFields?: number
  failedFields?: number
  activeFieldIds?: string[]
  perFieldStatus?: Array<{ fieldId?: string; status?: string; progress?: number }>
}

export interface PlantingPlanPageQuery {
  farmId?: string
  pageNum?: number
  pageSize?: number
  planName?: string
  status?: PlantingPlanStatus | ''
  createTimeStart?: string
  createTimeEnd?: string
}

export interface CreatePlantingPlanParams {
  farmId?: string
  planName: string
  planDesc?: string
  fieldIds: string[]
  samplingDatasetBindings?: Record<string, string>
  selectionGeom?: string
  inputParams: PlantingPlanInputParams
  remark?: string
  /** 保存后是否自动执行分析 */
  autoExecute?: boolean
  clipConfirmed?: boolean
}

export interface UpdatePlantingPlanParams extends CreatePlantingPlanParams {
  id: string
}

export interface PolygonFieldQuery {
  geoJson: string
}

export interface BboxFieldQuery {
  minLng: number
  minLat: number
  maxLng: number
  maxLat: number
}

export interface SoilVariableEligibility {
  variable: string
  unit?: string
  status: 'MEASURED' | 'INTERPOLATED' | 'IN_FIELD_MEASURED' | 'REDISTRIBUTED_SURPLUS_REAL_SAMPLE' | 'OPTIONAL_MISSING' | 'BLOCKED'
  value?: number | null
  interpolationMethod?: string
  sourceSampleCount?: number
  nearestDistanceM?: number
  maxUsedDistanceM?: number
  failureReason?: string
}

export interface CultivationSoilEligibility {
  fieldId: string
  status: 'READY_MEASURED' | 'READY_PRIMARY_SAMPLE' | 'READY_WITH_INTERPOLATION' | 'BLOCKED_MISSING_DATA' | 'BLOCKED_INTERPOLATION_QUALITY' | 'BLOCKED_MISSING_MEASURED_INPUTS'
  measuredVariables: string[]
  interpolatedVariables: string[]
  missingVariables: string[]
  failedInterpolationVariables: string[]
  variables: Record<string, SoilVariableEligibility>
}

export interface CultivationBatchPreflightField {
  fieldId: string
  samplingDatasetId?: string
  status: string
  blockedReason?: string
  samplingDate?: string
  pointCount?: number
  validationStatus?: string
  sourceSummary?: string
  primarySample?: ScreenSoilNutrient
  soilExecutionReadiness?: CultivationSoilEligibility
}

export interface CultivationBatchPreflight {
  batchSubmitAllowed: boolean
  selectedFieldCount: number
  readyFieldCount: number
  fields: CultivationBatchPreflightField[]
}

export interface CultivationBatchPreflightParams {
  farmId?: string
  seasonId?: string
  fields: Array<{
    fieldId: string
    samplingDatasetId?: string
  }>
}

export interface SamplingDataset {
  datasetId: string
  datasetName: string
  farmId: string
  fieldId: string
  seasonId?: string
  samplingDate: string
  sampleCount: number
  sourceType: string
  sourceReference: string
  provenance?: Record<string, unknown>
  status: string
  validationStatus: string
  validForCultivation: boolean
  validationReason?: string
}

export interface SoilDatasetBinding {
  bindingId: string
  farmId: string
  fieldId: string
  datasetId: string
  datasetName: string
  sampleCount: number
  sourceType: string
  sourceReference: string
  status: string
  provenanceType: string
  provenanceReference: string
  boundAt: string
  validForCultivation: boolean
  validationReason?: string
}

export interface PlantingPlanAnalyzeResult {
  planId?: string
  taskId?: string
  status?: string
}

export type PlantingPlanDetailResponse = ResponseData<PlantingPlan>
export type PlantingPlanPageResponse = ResponseData<PlantingPlan> & { rows?: PlantingPlan[]; total?: number }
export type PlantingPlanCreateResponse = ResponseData<string>
export type BboxFieldListResponse = ResponseData<ScreenSoilField[]>
export type PlantingPlanAnalyzeResponse = ResponseData<PlantingPlanAnalyzeResult>
