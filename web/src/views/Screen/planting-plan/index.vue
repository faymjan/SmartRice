<template>
  <div class="planting-plan-page pointer-events-none flex h-full w-full justify-between text-white">
    <div class="map-area relative flex min-h-0 flex-1 items-stretch pointer-events-none">
      <div
        v-if="planFormVisible || resultSummaryVisible"
        class="left-panel-group pointer-events-auto z-[12] flex h-full shrink-0 items-stretch gap-2"
        :class="{ 'has-result': resultSummaryVisible }"
      >
        <transition
          enter-active-class="animate__animated animate__faster animate__slideInLeft"
          leave-active-class="animate__animated animate__faster animate__slideOutLeft"
        >
          <div
            v-if="planFormVisible"
            class="left-plan-panel box-border flex h-full min-h-0 max-h-full shrink-0 flex-col p-3 pr-0"
            :class="{ 'is-dimmed': areaSelectActive }"
            :style="{ width: `${SCREEN_SIDE_PANEL_WIDTH}px`, maxWidth: `${SCREEN_SIDE_PANEL_WIDTH}px` }"
          >
            <ScreenSidePanelShell
              container-class="plan-form-panel flex h-full min-h-0 flex-1 flex-col overflow-hidden rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
              header-class="shrink-0 px-3 py-2"
              content-class="flex min-h-0 flex-1 flex-col gap-2 overflow-hidden px-3 pb-3"
            >
              <template #header>
                <div class="flex items-center justify-between gap-2">
                  <div class="panel-title flex min-w-0 items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
                    <span>{{ panelTitle }}</span>
                  </div>
                  <el-tooltip content="收起" placement="bottom" :teleported="false">
                    <el-button
                      circle
                      size="small"
                      class="panel-icon-btn"
                      :icon="Close"
                      @click="handleClosePanel"
                    />
                  </el-tooltip>
                </div>
              </template>

              <template #content>
                <div
                  class="plan-form-body relative flex min-h-0 flex-1 flex-col gap-2 overflow-hidden"
                  v-loading="planDetailLoading"
                  element-loading-text="方案加载中…"
                  element-loading-background="rgba(8, 22, 36, 0.72)"
                >
                <PlanOverviewPanel
                  :field-count="selectedFields.length"
                  :total-area="totalSelectedArea"
                  :crop-label="primaryCropLabel"
                  :selected-fields="selectedFields"
                  :field-options="availableFields"
                  :field-options-loading="availableFieldsLoading"
                  :area-select-active="areaSelectActive"
                  :selection-geom="selectionGeom"
                  :read-only="isFormReadOnly"
                  @area-select="startAreaSelect"
                  @clear-selection="handleClearSelection"
                  @remove-field="handleRemoveField"
                  @update-field-selection="handleManualFieldSelection"
                />

                <PlanParamsStepForm
                  v-model:plan-name="planName"
                  v-model:plan-desc="planDesc"
                  v-model:input-params="inputParams"
                  v-model:selected-dataset-id="selectedSamplingDatasetId"
                  :read-only="isFormReadOnly"
                  :soil-loading="soilEligibilityLoading"
                  :selected-field-count="selectedFields.length"
                  :batch-preflight="batchPreflight"
                  :dataset-options="samplingDatasets"
                  :current-binding="currentSamplingBinding"
                  :binding-loading="samplingBindingLoading"
                  @bind-dataset="handleBindSamplingDataset"
                  class="min-h-0 flex-1"
                >
                  <template #actions>
                    <el-checkbox
                      v-if="showAutoExecuteOption && !isFormReadOnly"
                      v-model="autoExecute"
                      class="auto-exec-checkbox"
                    >
                      保存后自动执行播栽方案分析
                    </el-checkbox>
                    <div class="flex gap-2">
                      <el-button size="small" class="field-action-btn flex-1" @click="handleReset">
                        {{ isFormReadOnly ? '关闭' : '取消' }}
                      </el-button>
                      <el-button
                        v-if="!isFormReadOnly"
                        size="small"
                        class="field-action-btn field-action-btn--primary flex-1"
                        :loading="submitting"
                        :disabled="analyzeState.running || planDetailLoading"
                        @click="handleSubmit"
                      >
                        保存
                      </el-button>
                    </div>
                  </template>
                </PlanParamsStepForm>

                <div
                  v-if="analyzeState.running"
                  class="analyze-progress shrink-0 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] p-3"
                >
                  <div class="mb-1 flex items-center justify-between text-xs text-[#9fc3dc]">
                    <span>分析进度</span>
                    <span>{{ analyzeState.progress ?? 0 }}%</span>
                  </div>
                  <el-progress :percentage="analyzeState.progress ?? 0" :stroke-width="8" :show-text="false" />
                  <p class="mt-1 text-xs text-[#7ea8c4]">{{ analyzeState.message || '算法执行中...' }}</p>
                </div>

                <div
                  v-if="currentPlan?.status === 'success'"
                  class="result-actions shrink-0 rounded border border-emerald-700/40 bg-emerald-950/20 p-2"
                >
                  <p class="mb-2 text-xs text-emerald-200">方案分析已完成，可下载报告。</p>
                  <div class="flex gap-2">
                    <el-button
                      size="small"
                      class="field-action-btn field-action-btn--success"
                      :loading="downloadingPdf"
                      @click="handleDownloadPdf"
                    >
                      下载 PDF
                    </el-button>
                    <el-button
                      size="small"
                      class="field-action-btn"
                      :type="resultSummaryVisible ? 'primary' : 'default'"
                      @click="handleViewResult"
                    >
                      分析结果摘要
                    </el-button>
                  </div>
                </div>
                </div>
              </template>
            </ScreenSidePanelShell>
          </div>
        </transition>

        <transition
          enter-active-class="animate__animated animate__faster animate__slideInLeft"
          leave-active-class="animate__animated animate__faster animate__slideOutLeft"
        >
          <div
            v-if="resultSummaryVisible"
            class="result-summary-wrap box-border flex h-full min-h-0 max-h-full shrink-0 flex-col p-3 pl-0"
            :style="{ width: `${SCREEN_SIDE_PANEL_WIDTH}px`, maxWidth: `${SCREEN_SIDE_PANEL_WIDTH}px` }"
          >
            <PlanResultSummaryPanel
              class="min-h-0 flex-1"
              :summary="currentPlan?.resultSummary"
              :plan-name="currentPlan?.planName"
              :plan-id="currentPlanId"
              @close="handleCloseResultSummary"
            />
          </div>
        </transition>
      </div>

      <cesium-map-tools
        class="map-tools-wrap pointer-events-auto absolute bottom-1 left-2 z-10"
        :get-viewer="getScreenViewer"
      />

      <div
        v-if="areaSelectActive"
        class="area-select-overlay pointer-events-auto absolute bottom-16 left-1/2 z-[1100] flex -translate-x-1/2 items-center gap-3 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.92)] px-4 py-2.5 shadow-[0_8px_24px_rgba(0,0,0,0.35)]"
      >
        <span class="text-xs text-[#9fc3dc]">左键绘制顶点，右键结束（至少 3 个点）</span>
        <el-button size="small" class="field-action-btn" @click="cancelAreaSelect">取消绘制</el-button>
      </div>
    </div>

    <ScreenCollapsiblePanel
      v-model:expanded="rightPanelExpanded"
      side="right"
      :width="SCREEN_SIDE_PANEL_WIDTH"
      panel-class="right-panel pointer-events-auto flex h-full flex-col overflow-hidden p-3"
    >
      <PlanHistoryPanel
        v-model:page-num="pagination.pageNum"
        v-model:page-size="pagination.pageSize"
        v-model:filter-plan-name="historyFilters.planName"
        :list="historyList"
        :loading="historyLoading"
        :total="pagination.total"
        :active-id="currentPlanId"
        :analyzing-ids="analyzingPlanIds"
        @add-plan="handleAddPlan"
        @refresh="fetchHistory"
        @search="fetchHistory"
        @reset-filters="fetchHistory"
        @page-change="fetchHistory"
        @select="handleSelectHistory"
        @detail="handleDetailHistory"
        @analyze="handleAnalyzeHistory"
        @delete="handleDeleteHistory"
      />
    </ScreenCollapsiblePanel>
  </div>
</template>

<script setup lang="ts">
import 'animate.css'
import { computed, onBeforeUnmount, onMounted, reactive, ref, toRefs, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close } from '@element-plus/icons-vue'
import to from 'await-to-js'
import { screenMessageBoxConfirm } from '@/views/Screen/utils/screen-message-box'
import PlanOverviewPanel from './components/PlanOverviewPanel.vue'
import PlanParamsStepForm from './components/PlanParamsStepForm.vue'
import PlanResultSummaryPanel from './components/PlanResultSummaryPanel.vue'
import PlanHistoryPanel from './components/PlanHistoryPanel.vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import ScreenCollapsiblePanel from '@/components/ScreenCollapsiblePanel/index.vue'
import { SCREEN_SIDE_PANEL_WIDTH } from '@/views/Screen/constants/panel-layout'
import CesiumMapTools from '@/components/CesiumMapTools/index.vue'
import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer'
import { defaultInputParams, PLAN_STATUS_MAP } from './constants'
import EventBus, { EventType, type PlantingPlanAreaSelectResultPayload } from '@/utils/event-bus'
import { useDict } from '@/utils/dict'
import type {
  CultivationBatchPreflight,
  PlantingPlan,
  SamplingDataset,
  SoilDatasetBinding
} from '@/api/business/planting-plan/types'
import type { ScreenSoilField } from '@/api/business/screen/types'
import { getSoilFieldList } from '@/api/business/soil-field'
import { classifyServiceAreaAoi } from '@/api/business/farm'
import { useFarmStore } from '@/store/modules/farm'
import {
  createPlantingPlan,
  deletePlantingPlan,
  getPlantingPlanPdfUrl,
  analyzePlantingPlan,
  getPlantingPlanById,
  getPlantingPlanPage,
  getPlantingPlanProgress,
  getSamplingDatasets,
  getCurrentSamplingDatasetBinding,
  bindSamplingDataset,
  preflightCultivationBatch,
  queryFieldsByPolygon,
  updatePlantingPlan
} from '@/api/business/planting-plan'

const { sys_crop_type } = toRefs<any>(useDict('sys_crop_type'))
const { getScreenViewer } = useScreenCesiumViewer()
const farmStore = useFarmStore()

/** 雪花 id 须保持 string，禁止 Number() 以免精度丢失 */
const normalizePlanId = (value: unknown): string | null => {
  if (value == null || value === '') return null
  return String(value)
}

const planName = ref('')
const planDesc = ref('')
const inputParams = reactive<Record<string, any>>(defaultInputParams())
const currentPlanId = ref<string | null>(null)
const currentPlan = ref<PlantingPlan | null>(null)

const selectedFields = ref<ScreenSoilField[]>([])
const availableFields = ref<ScreenSoilField[]>([])
const availableFieldsLoading = ref(false)
const batchPreflight = ref<CultivationBatchPreflight | null>(null)
const soilEligibilityLoading = ref(false)
const samplingDatasets = ref<SamplingDataset[]>([])
const currentSamplingBinding = ref<SoilDatasetBinding | null>(null)
const selectedSamplingDatasetId = ref<string | null>(null)
const samplingBindingLoading = ref(false)
const selectionGeom = ref<string | null>(null)
const areaSelectActive = ref(false)
const areaQueryLoading = ref(false)
const planFormVisible = ref(false)
const resultSummaryVisible = ref(false)
const planDetailLoading = ref(false)
const rightPanelExpanded = ref(true)

const submitting = ref(false)
const downloadingPdf = ref(false)
const autoExecute = ref(false)
const analyzeState = reactive({
  running: false,
  progress: 0,
  message: ''
})
const analyzingPlanIds = ref<string[]>([])
const planPollTimers = new Map<string, ReturnType<typeof setTimeout>>()
const planPollControllers = new Map<string, AbortController>()
let selectionReadinessRequestVersion = 0

const historyList = ref<PlantingPlan[]>([])
const historyLoading = ref(false)
const pagination = reactive({ pageNum: 1, pageSize: 10, total: 0 })
const historyFilters = reactive({
  planName: ''
})

const refreshSelectionReadiness = async () => {
  const requestVersion = ++selectionReadinessRequestVersion
  const fields = selectedFields.value
    .filter((field): field is ScreenSoilField & { id: string } => Boolean(field.id))
  batchPreflight.value = null
  samplingDatasets.value = []
  currentSamplingBinding.value = null
  selectedSamplingDatasetId.value = null
  if (!fields.length) return

  soilEligibilityLoading.value = true
  const [preflightError, preflightResponse] = await to(preflightCultivationBatch({
    farmId: farmStore.activeFarmId || undefined,
    fields: fields.map((field) => ({ fieldId: String(field.id) }))
  }))
  if (requestVersion !== selectionReadinessRequestVersion) return
  soilEligibilityLoading.value = false
  if (preflightError || !preflightResponse?.data) return

  batchPreflight.value = preflightResponse.data
  const singleReadiness = fields.length === 1
    ? preflightResponse.data.fields?.[0]
    : null
  if (!singleReadiness || singleReadiness.primarySample) return

  samplingBindingLoading.value = true
  const fieldId = String(fields[0].id)
  const [datasetsResult, bindingResult] = await Promise.all([
    to(getSamplingDatasets(fieldId)),
    to(getCurrentSamplingDatasetBinding(fieldId))
  ])
  if (requestVersion !== selectionReadinessRequestVersion) return
  samplingBindingLoading.value = false
  const [datasetsError, datasetsResponse] = datasetsResult
  const [bindingError, bindingResponse] = bindingResult
  if (!datasetsError) samplingDatasets.value = datasetsResponse?.data || []
  if (!bindingError && bindingResponse?.data) {
    currentSamplingBinding.value = bindingResponse.data
    selectedSamplingDatasetId.value = bindingResponse.data.datasetId
  }
}

watch(
  () => selectedFields.value.map((field) => String(field.id || '')).join(','),
  () => { void refreshSelectionReadiness() }
)

const handleBindSamplingDataset = async () => {
  const fieldId = selectedFields.value.length === 1 ? selectedFields.value[0]?.id : null
  if (!fieldId || !selectedSamplingDatasetId.value) return
  samplingBindingLoading.value = true
  const [err, res] = await to(bindSamplingDataset(fieldId, selectedSamplingDatasetId.value))
  samplingBindingLoading.value = false
  if (err || !res?.data) return
  currentSamplingBinding.value = res.data
  selectedSamplingDatasetId.value = res.data.datasetId
  await refreshSelectionReadiness()
  ElMessage.success('采样数据集绑定已保存')
}

const syncMapFieldHighlight = (fields: ScreenSoilField[]) => {
  EventBus.emit(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, {
    fieldIds: fields.map((f) => String(f.id)).filter(Boolean)
  })
}

const syncMapSelectionGeom = (geom: string | null) => {
  EventBus.emit(EventType.PLANTING_PLAN_SHOW_SELECTION_GEOM, { geojson: geom })
}

const clearMapOverlay = () => {
  EventBus.emit(EventType.PLANTING_PLAN_BOX_SELECT_CLEAR)
  EventBus.emit(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, { fieldIds: [] })
}

const loadAvailableFields = async () => {
  availableFieldsLoading.value = true
  const [err, res] = await to(getSoilFieldList())
  availableFieldsLoading.value = false
  if (err) return
  availableFields.value = (res?.data || []).map((field) => ({
    id: field.id == null ? undefined : String(field.id),
    code: field.code,
    displaySequence: field.displaySequence,
    name: field.name,
    cropType: field.cropType,
    area: field.area == null ? undefined : String(field.area),
    scopeStatus: field.scopeStatus
  }))
}

const handleManualFieldSelection = (fieldIds: string[]) => {
  if (isFormReadOnly.value) return
  const selectedIds = new Set(fieldIds.map(String))
  selectedFields.value = availableFields.value.filter((field) => field.id && selectedIds.has(String(field.id)))
  selectionGeom.value = null
  syncMapSelectionGeom(null)
  syncMapFieldHighlight(selectedFields.value)
}

const buildHistoryQuery = () => ({
  farmId: farmStore.activeFarmId || undefined,
  pageNum: pagination.pageNum,
  pageSize: pagination.pageSize,
  planName: historyFilters.planName.trim() || undefined
})

const totalSelectedArea = computed(() =>
  selectedFields.value.reduce((sum, f) => sum + Number(f.area || 0), 0)
)

const resolveCropLabel = (cropType?: string) => {
  if (!cropType) return '-'
  const opt = (sys_crop_type.value || []).find((p: any) => String(p.value) === String(cropType))
  return opt?.label || cropType
}

const isNewPlan = computed(() => !currentPlanId.value)

const isFormReadOnly = computed(() => {
  if (planDetailLoading.value) return true
  const status = currentPlan.value?.status
  return status === 'success' || status === 'running'
})

const showAutoExecuteOption = computed(
  () =>
    !isFormReadOnly.value &&
    (isNewPlan.value || currentPlan.value?.status === 'draft' || currentPlan.value?.status === 'failed')
)

const primaryCropLabel = computed(() => {
  if (!selectedFields.value.length) return '未选择'
  const cropTypes = new Set(selectedFields.value.map((f) => String(f.cropType || '')))
  if (cropTypes.size > 1) {
    const maxField = [...selectedFields.value].sort((a, b) => Number(b.area || 0) - Number(a.area || 0))[0]
    return `混合（主：${resolveCropLabel(maxField?.cropType)}）`
  }
  return resolveCropLabel(selectedFields.value[0]?.cropType)
})

const panelTitle = computed(() => {
  if (planDetailLoading.value) return '方案加载中'
  if (!currentPlanId.value) return '新增播栽方案'
  const status = currentPlan.value?.status
  if (status === 'success') return '播栽方案详情'
  if (status === 'running') return '方案分析中'
  return '编辑播栽方案'
})

const stopPlanProgressPolling = (planId: string) => {
  const timer = planPollTimers.get(planId)
  if (timer) {
    clearTimeout(timer)
    planPollTimers.delete(planId)
  }
  planPollControllers.get(planId)?.abort()
  planPollControllers.delete(planId)
  analyzingPlanIds.value = analyzingPlanIds.value.filter((id) => id !== planId)
  if (currentPlanId.value === planId) {
    analyzeState.running = false
  }
}

const stopAllPlanProgressPolling = () => {
  ;[...planPollTimers.keys()].forEach(stopPlanProgressPolling)
}

const patchHistoryPlanItem = (plan: Partial<PlantingPlan>) => {
  const id = normalizePlanId(plan.id)
  if (!id) return
  const statusLabel =
    plan.statusLabel || (plan.status ? PLAN_STATUS_MAP[plan.status]?.label : undefined)
  const patch = { ...plan, ...(statusLabel ? { statusLabel } : {}) }

  const idx = historyList.value.findIndex((p) => String(p.id) === id)
  if (idx >= 0) {
    historyList.value[idx] = { ...historyList.value[idx], ...patch }
  }
  if (currentPlanId.value === id && currentPlan.value) {
    currentPlan.value = { ...currentPlan.value, ...patch }
  }
}

const applyProgressToPlan = (data: PlantingPlan) => {
  patchHistoryPlanItem(data)
  const id = normalizePlanId(data.id)
  if (id && currentPlanId.value === id) {
    analyzeState.progress = data.progress ?? (data.status === 'success' ? 100 : analyzeState.progress)
    analyzeState.message = data.progressMessage || data.errorMessage || ''
    analyzeState.running = data.status === 'running'
  }
}

const onPlanAnalyzeFinished = async (data: PlantingPlan) => {
  const id = normalizePlanId(data.id)
  if (id) stopPlanProgressPolling(id)
  if (data.status === 'success') {
    if (id) {
      const [detailError, detailResponse] = await to(getPlantingPlanById(id))
      if (!detailError && detailResponse?.data) applyProgressToPlan(detailResponse.data)
    }
    ElMessage.success(`方案「${data.planName || ''}」分析完成`)
    if (currentPlanId.value === id && planFormVisible.value) {
      resultSummaryVisible.value = true
    }
  } else if (data.status === 'failed') {
    ElMessage.error(data.errorMessage || '分析失败')
    resultSummaryVisible.value = false
  }
}

const startPlanProgressPolling = (planId: string) => {
  if (planPollTimers.has(planId)) return

  if (!analyzingPlanIds.value.includes(planId)) {
    analyzingPlanIds.value = [...analyzingPlanIds.value, planId]
  }
  if (currentPlanId.value === planId) {
    analyzeState.running = true
  }

  const tick = async () => {
    if (!planPollTimers.has(planId)) return
    const controller = new AbortController()
    planPollControllers.set(planId, controller)
    const [err, res] = await to(getPlantingPlanProgress(planId, controller.signal))
    if (planPollControllers.get(planId) === controller) planPollControllers.delete(planId)
    if (!planPollTimers.has(planId)) return
    if (err) {
      planPollTimers.set(planId, setTimeout(() => void tick(), 2000))
      return
    }
    const data = res?.data
    if (!data) {
      planPollTimers.set(planId, setTimeout(() => void tick(), 2000))
      return
    }
    applyProgressToPlan(data)
    if (data.status === 'success' || data.status === 'failed') {
      await onPlanAnalyzeFinished(data)
      return
    }
    if (planPollTimers.has(planId)) {
      planPollTimers.set(planId, setTimeout(() => void tick(), 2000))
    }
  }
  planPollTimers.set(planId, setTimeout(() => void tick(), 0))
}

const validateBeforeSubmit = () => {
  if (planDetailLoading.value) {
    ElMessage.warning('方案加载中，请稍候')
    return false
  }
  if (currentPlan.value?.status === 'success') {
    ElMessage.warning('分析已成功，方案不可编辑')
    return false
  }
  if (currentPlan.value?.status === 'running') {
    ElMessage.warning('分析进行中，请稍候')
    return false
  }
  if (!planName.value.trim()) {
    ElMessage.warning('请填写方案名称')
    return false
  }
  if (!selectedFields.value.length) {
    ElMessage.warning('请至少选择一个真实田块')
    return false
  }
  if (soilEligibilityLoading.value || !batchPreflight.value
      || batchPreflight.value.selectedFieldCount !== selectedFields.value.length) {
    ElMessage.warning('田块土壤数据正在逐项校验，请稍候')
    return false
  }
  if (autoExecute.value && !batchPreflight.value.batchSubmitAllowed) {
    ElMessage.warning('所选田块可保存为草稿，但缺少实测栽培输入，暂不能自动执行')
    return false
  }
  if (!inputParams.plantingVariety || !inputParams.targetYield || !inputParams.actualSowingDate) {
    ElMessage.warning('请完善品种、目标产量与播期')
    return false
  }
  return true
}

const buildPayload = () => ({
  farmId: farmStore.activeFarmId || undefined,
  planName: planName.value.trim(),
  planDesc: planDesc.value.trim(),
  fieldIds: selectedFields.value.map((f) => f.id).filter((id): id is string => Boolean(id)),
  samplingDatasetBindings: selectedFields.value.length === 1 && currentSamplingBinding.value
    ? { [currentSamplingBinding.value.fieldId]: currentSamplingBinding.value.datasetId }
    : undefined,
  selectionGeom: selectionGeom.value || undefined,
  inputParams: { ...inputParams }
})

const fetchHistory = async () => {
  historyLoading.value = true
  const [err, res] = await to(getPlantingPlanPage(buildHistoryQuery()))
  historyLoading.value = false
  if (err) return
  historyList.value = res?.rows || []
  pagination.total = Number(res?.total || 0)
  historyList.value.forEach((item) => {
    if (item.status === 'running') {
      const id = normalizePlanId(item.id)
      if (id) startPlanProgressPolling(id)
    }
  })
}

/** 保存成功后回到第 1 页刷新列表，并同步当前方案详情与高亮 */
const refreshHistoryAfterSave = async (planId: string) => {
  pagination.pageNum = 1
  currentPlanId.value = planId
  await fetchHistory()
  const [dErr, dRes] = await to(getPlantingPlanById(planId))
  if (!dErr && dRes?.data) {
    currentPlan.value = dRes.data
  }
}

const loadPlanDetail = async (id: string) => {
  planDetailLoading.value = true
  currentPlanId.value = id
  try {
    const [err, res] = await to(getPlantingPlanById(id))
    if (err || !res?.data) {
      ElMessage.error('加载方案详情失败')
      return
    }
    currentPlan.value = res.data
    planName.value = res.data.planName || ''
    planDesc.value = res.data.planDesc || ''
    Object.assign(inputParams, defaultInputParams(), res.data.inputParams || {})
    selectionGeom.value = res.data.selectionGeom || null
    if (res.data.fields?.length) {
      selectedFields.value = res.data.fields.map((f) => ({
        id: f.fieldId,
        name: f.fieldName,
        code: f.fieldCode,
        displaySequence: f.displaySequence,
        cropType: f.cropType,
        area: String(f.area ?? 0)
      }))
    } else {
      selectedFields.value = []
    }
    if (res.data.status === 'running') {
      startPlanProgressPolling(id)
    } else {
      stopPlanProgressPolling(id)
      analyzeState.running = false
    }
    if (res.data.status !== 'success') {
      resultSummaryVisible.value = false
    }
    syncMapFieldHighlight(selectedFields.value)
    syncMapSelectionGeom(res.data.selectionGeom || null)
  } finally {
    planDetailLoading.value = false
  }
}

const handleAnalyzeHistory = async (item: PlantingPlan) => {
  const id = normalizePlanId(item.id)
  if (!id) return
  if (!['draft', 'failed'].includes(item.status || '')) {
    ElMessage.warning('当前状态不可分析')
    return
  }

  const planLabel = item.planName?.trim() || id
  const [confirmErr] = await to(
    screenMessageBoxConfirm(`确认执行方案「${planLabel}」并提交播栽方案分析？`, '执行确认', {
      type: 'warning'
    })
  )
  if (confirmErr) return

  patchHistoryPlanItem({ id, status: 'running', statusLabel: '分析中' })

  const [err] = await to(analyzePlantingPlan(id))
  if (err) {
    const [dErr, dRes] = await to(getPlantingPlanById(id))
    if (!dErr && dRes?.data) patchHistoryPlanItem(dRes.data)
    return
  }

  ElMessage.success('分析任务已提交')
  startPlanProgressPolling(id)
  if (currentPlanId.value === id) {
    analyzeState.running = true
    analyzeState.progress = 0
    analyzeState.message = '分析任务已提交，等待算法服务处理…'
  }
}

const handleSubmit = async () => {
  if (!validateBeforeSubmit()) return

  submitting.value = true
  const payload = buildPayload()
  const shouldAutoExecute = autoExecute.value
  const creatingNew = isNewPlan.value
  let planId = currentPlanId.value

  try {
    if (
      planId &&
      !creatingNew &&
      (currentPlan.value?.status === 'draft' || currentPlan.value?.status === 'failed')
    ) {
      const [uErr] = await to(
        updatePlantingPlan({ id: planId, ...payload, autoExecute: shouldAutoExecute })
      )
      if (uErr) return
    } else if (creatingNew) {
      const [cErr, cRes] = await to(
        createPlantingPlan({ ...payload, autoExecute: shouldAutoExecute })
      )
      if (cErr || cRes?.data == null) return
      planId = normalizePlanId(cRes.data)
    } else {
      ElMessage.warning('当前方案状态不可保存')
      return
    }

    if (!planId) return

    await refreshHistoryAfterSave(planId)
    ElMessage.success('方案已保存')
    if (shouldAutoExecute) {
      startPlanProgressPolling(planId)
      if (currentPlanId.value === planId) {
        analyzeState.running = true
        analyzeState.progress = 0
        analyzeState.message = '分析任务已提交，等待算法服务处理…'
      }
    }
  } finally {
    submitting.value = false
  }
}

const handleReset = () => {
  if (planDetailLoading.value) return
  if (!resetPlanFormState()) return
  planFormVisible.value = false
}

const handleClosePanel = () => {
  // 与底部「取消/关闭」一致：收起前清选区与地块高亮（仅关面板会残留高亮）
  if (areaSelectActive.value) {
    cancelAreaSelect()
  }
  handleReset()
}

const handleCloseResultSummary = () => {
  resultSummaryVisible.value = false
}

const handleAddPlan = () => {
  if (!resetPlanFormState()) return
  planFormVisible.value = true
}

const resetPlanFormState = () => {
  if (analyzeState.running) {
    ElMessage.warning('分析进行中，请稍候')
    return false
  }
  planName.value = ''
  planDesc.value = ''
  Object.assign(inputParams, defaultInputParams())
  currentPlanId.value = null
  currentPlan.value = null
  selectedFields.value = []
  selectionGeom.value = null
  clearMapOverlay()
  analyzeState.progress = 0
  analyzeState.message = ''
  resultSummaryVisible.value = false
  return true
}

const openPlanForm = () => {
  planFormVisible.value = true
}

const startAreaSelect = () => {
  if (isFormReadOnly.value) return
  areaSelectActive.value = true
  EventBus.emit(EventType.PLANTING_PLAN_BOX_SELECT_START)
}

const cancelAreaSelect = () => {
  areaSelectActive.value = false
  EventBus.emit(EventType.PLANTING_PLAN_BOX_SELECT_CANCEL)
}

const handleAreaSelectResult = async (payload: PlantingPlanAreaSelectResultPayload) => {
  areaQueryLoading.value = true
  let scopedGeojson = payload.geojson
  const [scopeErr, scopeRes] = await to(classifyServiceAreaAoi({
    geojson: payload.geojson,
    clipConfirmed: false
  }))
  if (scopeErr || !scopeRes?.data) {
    areaQueryLoading.value = false
    areaSelectActive.value = false
    return
  }
  if (scopeRes.data.classification === 'PARTIAL_OVERLAP') {
    try {
      await ElMessageBox.confirm(
        '选区部分超出上海市空间处方服务范围。是否按上海市服务范围裁剪后继续？',
        '选区越界',
        { confirmButtonText: '按上海市服务范围裁剪', cancelButtonText: '重新绘制', type: 'warning' }
      )
      const clipped = await classifyServiceAreaAoi({
        geojson: payload.geojson,
        clipConfirmed: true
      })
      if (!clipped.data?.scopedGeojson) throw new Error('裁剪结果为空')
      scopedGeojson = clipped.data.scopedGeojson
    } catch {
      areaQueryLoading.value = false
      areaSelectActive.value = false
      clearMapOverlay()
      return
    }
  } else if (!scopeRes.data.eligible) {
    ElMessage.error(scopeRes.data.reason || '选区不在上海市空间处方服务范围内')
    areaQueryLoading.value = false
    areaSelectActive.value = false
    clearMapOverlay()
    return
  }
  selectionGeom.value = scopedGeojson
  const [err, res] = await to(queryFieldsByPolygon({ geoJson: scopedGeojson }))
  areaQueryLoading.value = false
  areaSelectActive.value = false
  if (err) return
  selectedFields.value = res?.data || []
  if (!selectedFields.value.length) {
    ElMessage.warning('选区范围内无田块')
    return
  }
  syncMapFieldHighlight(selectedFields.value)
  ElMessage.success(`已选中 ${selectedFields.value.length} 块田`)
}

const handleClearSelection = () => {
  if (isFormReadOnly.value || areaSelectActive.value) return
  selectedFields.value = []
  selectionGeom.value = null
  clearMapOverlay()
  ElMessage.success('已清除选区')
}

const handleRemoveField = (fieldId: string) => {
  if (isFormReadOnly.value) return
  selectedFields.value = selectedFields.value.filter((f) => f.id !== fieldId)
  syncMapFieldHighlight(selectedFields.value)
}

const handleSelectHistory = (item: PlantingPlan) => {
  const id = normalizePlanId(item.id)
  if (!id) return
  openPlanForm()
  void loadPlanDetail(id)
}

const handleDetailHistory = (item: PlantingPlan) => {
  const id = normalizePlanId(item.id)
  if (!id) return
  openPlanForm()
  void loadPlanDetail(id)
}

const handleDeleteHistory = async (item: PlantingPlan) => {
  const id = normalizePlanId(item.id)
  if (!id) return
  const [confirmErr] = await to(
    screenMessageBoxConfirm(`确认删除方案「${item.planName}」？`, '删除确认', { type: 'warning' })
  )
  if (confirmErr) return
  const [err] = await to(deletePlantingPlan(id))
  if (err) return
  ElMessage.success('删除成功')
  if (currentPlanId.value === id) handleReset()
  fetchHistory()
}

const handleDownloadPdf = async () => {
  if (!currentPlanId.value) return
  downloadingPdf.value = true
  const [err, res] = await to(getPlantingPlanPdfUrl(currentPlanId.value))
  downloadingPdf.value = false
  const url = res?.data?.url
  if (err || !url) return
  const a = document.createElement('a')
  a.href = url
  a.target = '_blank'
  a.rel = 'noopener noreferrer'
  a.download = `planting-plan-${currentPlanId.value}.pdf`
  a.click()
}

const handleViewResult = () => {
  const summary = currentPlan.value?.resultSummary
  if (!summary || !Object.keys(summary).length) {
    ElMessage.info('暂无结果摘要')
    return
  }
  if (!planFormVisible.value) {
    openPlanForm()
  }
  resultSummaryVisible.value = true
}

onMounted(() => {
  fetchHistory()
  void loadAvailableFields()
  EventBus.on(EventType.PLANTING_PLAN_BOX_SELECT_RESULT, handleAreaSelectResult)
})

onBeforeUnmount(() => {
  stopAllPlanProgressPolling()
  clearMapOverlay()
  EventBus.off(EventType.PLANTING_PLAN_BOX_SELECT_RESULT, handleAreaSelectResult)
  if (areaSelectActive.value) EventBus.emit(EventType.PLANTING_PLAN_BOX_SELECT_CANCEL)
})
</script>

<style scoped lang="scss">
@import './styles/screen-panel.scss';

.planting-plan-page {
  position: relative;

  .left-plan-panel.is-dimmed {
    opacity: 0.72;
  }

  .panel-icon-btn {
    border-color: rgba(38, 85, 111, 0.5);
    background: rgba(20, 46, 63, 0.6);
    color: #9fc3dc;
    transition: all 0.2s ease;

    &:hover {
      color: #eaf7ff;
      border-color: rgba(124, 197, 235, 0.92);
      background: rgba(35, 74, 98, 0.8);
      box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
    }
  }

  :deep(.params-panel__footer .auto-exec-checkbox .el-checkbox__label) {
    color: #9fc3dc;
    font-size: 12px;
  }

  @media (max-width: 767px) {
    .map-area { position: absolute; inset: 0; width: 100%; min-width: 0; }
    .left-panel-group { position: absolute; inset: 0; width: 100%; gap: 0; }
    .left-plan-panel, .result-summary-wrap {
      width: 100% !important;
      max-width: 100vw !important;
      padding: 8px;
    }
    .left-panel-group.has-result .left-plan-panel { display: none; }
    :deep(.screen-collapsible-panel--right) { margin-left: auto; }
    :deep(.screen-collapsible-panel__content) { max-width: 100vw !important; }
  }
}
</style>

<style lang="scss">
@import './styles/screen-panel-popper.scss';
</style>
