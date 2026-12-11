<template>
  <div
    class="prescription-gen-page pointer-events-none flex h-full w-full justify-between text-white"
    :class="{ 'prescription-gen-page--m3m-responsive': isM3MResponsiveMode }"
  >
    <div class="map-area relative flex min-h-0 flex-1 items-stretch pointer-events-none">
      <div
        class="left-panel-group z-[12] flex h-full shrink-0 items-stretch gap-2"
        :class="leftPanelOpen ? 'pointer-events-auto' : 'pointer-events-none'"
      >
        <transition
          enter-active-class="animate__animated animate__faster animate__slideInLeft"
          leave-active-class="animate__animated animate__faster animate__slideOutLeft"
        >
          <PrescriptionCreatePanel
            v-if="create.visible"
            key="prescription-create"
            v-model:task-name="create.taskName"
            v-model:task-desc="create.taskDesc"
            v-model:algorithm-mode="create.algorithmMode"
            v-model:input-params="create.inputParams"
            v-model:rgb-image-file="create.rgbImageFile"
            v-model:rgb-image-uploaded="create.rgbImageUploaded"
            v-model:uav-multi-file="create.uavMultiFile"
            v-model:uav-multi-uploaded="create.uavMultiUploaded"
            v-model:uav-single-band-uploaded="create.uavSingleBandUploaded"
            v-model:uav-band-files="create.uavBandFiles"
            v-model:auto-execute="create.autoExecute"
            :panel-title="create.panelTitle"
            :load-error="create.loadError"
            :workflow-scope="workflowScope"
            :aoi-ready="Boolean(create.aoiGeojson)"
            :field-count="create.selectedFields.length"
            :field-names="create.selectedFields.map((field) => field.name || String(field.id || '未命名田块'))"
            :candidate-scenes="create.candidateScenes"
            :generate-running="create.generateState.running"
            :generate-progress="create.generateState.progress"
            :generate-message="create.generateState.message"
            :submitting="create.submitting"
            :show-auto-execute="create.showAutoExecuteOption"
            :area-select-active="create.areaSelectActive"
            :rgb-uploading="create.rgbUploading"
            :rgb-upload-progress="create.rgbUploadProgress"
            :rgb-upload-message="create.rgbUploadMessage"
            :rgb-pending-resume="create.rgbPendingResume"
            :rgb-file-can-resume="create.rgbFileCanResume"
            :rgb-extent-parsing="create.rgbExtentParsing"
            :rgb-extent-parse-message="create.rgbExtentParseMessage"
            :rgb-extent-parse-status="create.rgbExtentParseStatus"
            :uav-uploading="create.uavUploading"
            :uav-upload-progress="create.uavUploadProgress"
            :uav-upload-message="create.uavUploadMessage"
            @close="create.close()"
            @submit="create.submit()"
            @aoi-reset="create.handleAoiReset()"
            @start-area-select="create.startAreaSelect()"
            @rgb-file-change="create.handleRgbFileChange"
            @rgb-clear-pending="create.handleRgbClearPending()"
            @rgb-parse-extent="create.handleRgbParseExtent()"
          />
        </transition>

        <transition
          enter-active-class="animate__animated animate__faster animate__slideInLeft"
          leave-active-class="animate__animated animate__faster animate__slideOutLeft"
        >
          <PrescriptionRgbDetailPanel
            v-if="rgbDetail.visible"
            key="prescription-rgb-detail"
            panel-title="RGB 处方详情"
            :task="rgbDetail.task"
            :task-id="rgbDetail.taskId"
            :downloading="rgbDetail.downloading"
            :report-loading="rgbDetail.reportLoading"
            :generate-running="rgbDetail.generateState.running"
            :generate-progress="rgbDetail.generateState.progress"
            :generate-message="rgbDetail.generateState.message"
            :input-preview="rgbDetail.inputPreview"
            :input-tile-visible="rgbDetail.inputTileVisible"
            :input-extent-visible="rgbDetail.inputExtentVisible"
            v-model:layer-visible="rgbDetail.overlayLayerVisible"
            @close="rgbDetail.close()"
            @download-zip="rgbDetail.handleDownloadZip()"
            @download-tif="rgbDetail.handleDownloadTif()"
            @download-pdf="rgbDetail.handleDownloadPdf()"
            @open-pdf="rgbDetail.handleOpenPdf()"
            @locate="rgbDetail.handleLocate()"
            @locate-input="rgbDetail.handleLocateInput()"
            @layer-toggle="(p) => rgbDetail.setMapLayerVisible(p.layerKind, p.visible)"
            @toggle-input-layer="(v) => rgbDetail.setInputTileVisible(v)"
            @toggle-input-extent="(v) => rgbDetail.setInputExtentVisible(v)"
          />
        </transition>

        <transition
          enter-active-class="animate__animated animate__faster animate__slideInLeft"
          leave-active-class="animate__animated animate__faster animate__slideOutLeft"
        >
          <PrescriptionSatelliteDetailPanel
            v-if="satDetail.visible"
            key="prescription-sat-detail"
            :task="satDetail.task"
            :task-id="satDetail.taskId"
            :downloading="satDetail.downloading"
            :report-loading="satDetail.reportLoading"
            :generate-running="satDetail.generateState.running"
            :generate-progress="satDetail.generateState.progress"
            :generate-message="satDetail.generateState.message"
            v-model:layer-visible="satDetail.overlayLayerVisible"
            @close="satDetail.close()"
            @download-zip="satDetail.handleDownloadZip()"
            @download-tif="satDetail.handleDownloadTif()"
            @download-pdf="satDetail.handleDownloadPdf()"
            @open-pdf="satDetail.handleOpenPdf()"
            @locate="satDetail.handleLocate()"
            @layer-toggle="(p) => satDetail.setMapLayerVisible(p.layerKind, p.visible)"
          />
        </transition>

        <transition
          enter-active-class="animate__animated animate__faster animate__slideInLeft"
          leave-active-class="animate__animated animate__faster animate__slideOutLeft"
        >
          <PrescriptionUavDetailPanel
            v-if="uavDetail.visible && detailPanelExpanded"
            key="prescription-uav-detail"
            :task="uavDetail.task"
            :task-id="uavDetail.taskId"
            :downloading="uavDetail.downloading"
            :report-loading="uavDetail.reportLoading"
            :generate-running="uavDetail.generateState.running"
            :generate-progress="uavDetail.generateState.progress"
            :generate-message="uavDetail.generateState.message"
            :input-preview="uavDetail.inputPreview"
            :input-tile-visible="uavDetail.inputTileVisible"
            :input-extent-visible="uavDetail.inputExtentVisible"
            v-model:layer-visible="uavDetail.overlayLayerVisible"
            @close="detailPanelExpanded = false"
            @download-zip="uavDetail.handleDownloadZip()"
            @download-tif="uavDetail.handleDownloadTif()"
            @download-pdf="uavDetail.handleDownloadPdf()"
            @open-pdf="uavDetail.handleOpenPdf()"
            @locate="uavDetail.handleLocate()"
            @locate-input="uavDetail.handleLocateInput()"
            @layer-toggle="(p) => uavDetail.setMapLayerVisible(p.layerKind, p.visible)"
            @toggle-input-layer="(v) => uavDetail.setInputTileVisible(v)"
            @toggle-input-extent="(v) => uavDetail.setInputExtentVisible(v)"
          />
        </transition>
      </div>

      <cesium-map-tools
        class="map-tools-wrap pointer-events-auto absolute bottom-1 left-2 z-10"
        :get-viewer="getScreenViewer"
      />

      <M3MPrescriptionMapLegend
        v-if="uavDetail.visible && uavDetail.task?.status === 'success' && uavDetail.taskId"
        :task-id="uavDetail.taskId"
        :summary="uavDetail.task.resultSummary as Record<string, unknown> | null"
        :manifest="uavDetail.task.artifactManifest as Record<string, unknown> | null"
        :prescription-visible="uavDetail.overlayLayerVisible"
        :source-visible="uavDetail.inputTileVisible"
        @toggle-prescription="(visible) => uavDetail.setMapLayerVisible('prescription_map', visible)"
        @toggle-source="(visible) => uavDetail.setInputTileVisible(visible)"
      />

      <div
        v-if="create.areaSelectActive"
        class="area-select-overlay pointer-events-auto absolute bottom-16 left-1/2 z-[1100] flex -translate-x-1/2 items-center gap-3 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.92)] px-4 py-2.5 shadow-[0_8px_24px_rgba(0,0,0,0.35)]"
      >
        <span class="text-xs text-[#9fc3dc]">左键绘制顶点，右键结束（至少 3 个点）</span>
        <el-button size="small" class="field-action-btn" @click="create.cancelAreaSelect()">取消绘制</el-button>
      </div>
    </div>

    <ScreenCollapsiblePanel
      v-model:expanded="rightPanelExpanded"
      side="right"
      :width="SCREEN_SIDE_PANEL_WIDTH"
      panel-class="right-panel pointer-events-auto flex h-full flex-col overflow-hidden p-3"
    >
      <PrescriptionHistoryPanel
        v-model:page-num="history.pagination.pageNum"
        v-model:page-size="history.pagination.pageSize"
        v-model:filter-task-name="history.historyFilters.taskName"
        v-model:filter-algorithm-mode="history.historyFilters.algorithmMode"
        :list="history.historyList"
        :loading="history.historyLoading"
        :total="history.pagination.total"
        :active-id="activeTaskId"
        :analyzing-ids="history.analyzingTaskIds"
        @refresh="history.fetchHistory"
        @add-task="handleAddTask"
        @search="history.fetchHistory"
        @reset-filters="history.fetchHistory"
        @page-change="history.fetchHistory"
        @select="handleSelectHistory"
        @detail="handleDetailHistory"
        @execute="history.executeHistoryTask"
        @delete="handleDeleteHistory"
      />
    </ScreenCollapsiblePanel>
  </div>
</template>

<script setup lang="ts">
import 'animate.css'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PrescriptionCreatePanel from './components/PrescriptionCreatePanel.vue'
import PrescriptionHistoryPanel from './components/PrescriptionHistoryPanel.vue'
import PrescriptionRgbDetailPanel from './components/detail/PrescriptionRgbDetailPanel.vue'
import PrescriptionSatelliteDetailPanel from './components/detail/PrescriptionSatelliteDetailPanel.vue'
import PrescriptionUavDetailPanel from './components/detail/PrescriptionUavDetailPanel.vue'
import M3MPrescriptionMapLegend from './components/M3MPrescriptionMapLegend.vue'
import ScreenCollapsiblePanel from '@/components/ScreenCollapsiblePanel/index.vue'
import CesiumMapTools from '@/components/CesiumMapTools/index.vue'
import { SCREEN_SIDE_PANEL_WIDTH } from '@/views/Screen/constants/panel-layout'
import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer'
import type { PrescriptionTask } from '@/api/business/prescription-task/types'
import { usePrescriptionCreate } from './hooks/usePrescriptionCreate'
import { usePrescriptionHistory } from './hooks/usePrescriptionHistory'
import { usePrescriptionRgbDetail } from './hooks/usePrescriptionRgbDetail'
import { usePrescriptionSatelliteDetail } from './hooks/usePrescriptionSatelliteDetail'
import { usePrescriptionUavDetail } from './hooks/usePrescriptionUavDetail'
import { resolveDetailAlgorithm } from './types/left-panel'

const { getScreenViewer } = useScreenCesiumViewer()
const route = useRoute()
const router = useRouter()
const isCompactViewport = ref(typeof window !== 'undefined' && window.innerWidth < 1280)
const rightPanelExpanded = ref(true)
const detailPanelExpanded = ref(!isCompactViewport.value)
const workflowScope = computed<'uav' | 'satellite'>(() =>
  route.meta.prescriptionWorkflow === 'satellite' ? 'satellite' : 'uav'
)

const closeAllDetails = () => {
  rgbDetail.close()
  satDetail.close()
  uavDetail.close()
}

const closeCreateOnly = () => {
  if (create.visible) {
    create.close()
  }
}

const history = usePrescriptionHistory({
  onTaskProgress: (task) => {
    if (!task.id) return
    if (rgbDetail.taskId === task.id) rgbDetail.applyProgress(task)
    if (satDetail.taskId === task.id) satDetail.applyProgress(task)
    if (uavDetail.taskId === task.id) uavDetail.applyProgress(task)
  }
})

const create = usePrescriptionCreate({
  onRequestCloseOthers: closeAllDetails,
  onSaved: ({ taskId, autoExecuted }) => {
    void history.refreshHistoryList()
    if (autoExecuted) {
      history.startTaskProgressPolling(taskId)
    }
  }
})

const rgbDetail = usePrescriptionRgbDetail({
  onRequestCloseOthers: () => {
    closeCreateOnly()
    satDetail.close()
    uavDetail.close()
  }
})

const satDetail = usePrescriptionSatelliteDetail({
  onRequestCloseOthers: () => {
    closeCreateOnly()
    rgbDetail.close()
    uavDetail.close()
  }
})

const uavDetail = usePrescriptionUavDetail({
  onRequestCloseOthers: () => {
    closeCreateOnly()
    rgbDetail.close()
    satDetail.close()
  }
})

const isM3MResponsiveMode = computed(() => {
  if (rgbDetail.visible || satDetail.visible) return false
  if (uavDetail.visible || uavDetail.taskId) return true
  if (create.visible) return create.algorithmMode === 'uav_multispectral'
  return workflowScope.value === 'uav' && defaultAlgorithmMode.value === 'uav_multispectral'
})

const leftPanelOpen = computed(
  () => create.visible || rgbDetail.visible || satDetail.visible || (uavDetail.visible && detailPanelExpanded.value)
)

const activeTaskId = computed(
  () => create.editingTaskId || rgbDetail.taskId || satDetail.taskId || uavDetail.taskId
)

const openDetailByMode = async (item: PrescriptionTask, options?: { showPanel?: boolean }) => {
  if (!item.id) return
  const mode = resolveDetailAlgorithm(item.algorithmMode)
  if (mode === 'rgb') {
    await rgbDetail.open(item.id)
    return
  }
  if (mode === 'uav_multispectral') {
    detailPanelExpanded.value = !isCompactViewport.value || options?.showPanel !== false
    await uavDetail.open(item.id)
    return
  }
  await satDetail.open(item.id)
}

const routeFieldContext = computed(() => {
  const rawId = Array.isArray(route.query.fieldId) ? route.query.fieldId[0] : route.query.fieldId
  if (!rawId) return null
  const rawName = Array.isArray(route.query.fieldName) ? route.query.fieldName[0] : route.query.fieldName
  return { id: String(rawId), name: rawName ? String(rawName) : `田块 ${String(rawId)}` }
})

const defaultAlgorithmMode = computed(() => {
  if (workflowScope.value === 'satellite') return 'satellite' as const
  const requested = Array.isArray(route.query.mode) ? route.query.mode[0] : route.query.mode
  return requested === 'uav_multispectral' ? 'uav_multispectral' as const : 'rgb' as const
})

const openCreateForCurrentRoute = async (options?: { explicit?: boolean }) => {
  const rawEditTaskId = Array.isArray(route.query.editTaskId) ? route.query.editTaskId[0] : route.query.editTaskId
  if (rawEditTaskId) {
    await create.openEdit(String(rawEditTaskId))
    return
  }
  // Keep the map as the first mobile workspace. The create sheet is opened by
  // an explicit action, or when a route carries an edit/field context.
  if (
    !options?.explicit &&
    isM3MResponsiveMode.value &&
    isCompactViewport.value &&
    !routeFieldContext.value
  ) return
  await create.openNew({
    algorithmMode: defaultAlgorithmMode.value,
    fieldContext: routeFieldContext.value
  })
}

const handleAddTask = () => {
  if (isM3MResponsiveMode.value && isCompactViewport.value) rightPanelExpanded.value = false
  void openCreateForCurrentRoute({ explicit: true })
}

const handleSelectHistory = (item: PrescriptionTask) => {
  if (!item.id) return
  const mode = resolveDetailAlgorithm(item.algorithmMode)
  const useM3MMapFirst = mode === 'uav_multispectral' && isCompactViewport.value
  if (useM3MMapFirst) rightPanelExpanded.value = false
  const status = item.status || ''
  if (status === 'success' || status === 'running') {
    void openDetailByMode(item, { showPanel: !useM3MMapFirst })
    return
  }
  const targetScope = item.algorithmMode === 'satellite' ? 'satellite' : 'uav'
  if (targetScope !== workflowScope.value) {
    void router.push({
      name: targetScope === 'satellite' ? 'SatellitePrescription' : 'UavPrescription',
      query: { editTaskId: item.id }
    })
    return
  }
  void create.openEdit(item.id)
}

const handleDetailHistory = (item: PrescriptionTask) => {
  if (resolveDetailAlgorithm(item.algorithmMode) === 'uav_multispectral' && isCompactViewport.value) {
    rightPanelExpanded.value = false
  }
  void openDetailByMode(item)
}

const handleDeleteHistory = async (item: PrescriptionTask) => {
  const deletedId = await history.deleteHistoryTask(item)
  if (!deletedId) return
  if (create.editingTaskId === deletedId) create.close()
  if (rgbDetail.taskId === deletedId) rgbDetail.close()
  if (satDetail.taskId === deletedId) satDetail.close()
  if (uavDetail.taskId === deletedId) uavDetail.close()
}

const syncResponsiveWorkspace = () => {
  const compact = window.innerWidth < 1280
  isCompactViewport.value = compact
  if (!isM3MResponsiveMode.value) return
  rightPanelExpanded.value = !compact
  if (compact) detailPanelExpanded.value = false
}

onMounted(() => {
  window.addEventListener('resize', syncResponsiveWorkspace)
  void history.fetchHistory()
  void openCreateForCurrentRoute()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', syncResponsiveWorkspace)
})

watch(
  () => `${workflowScope.value}|${String(route.query.fieldId || '')}|${String(route.query.mode || '')}|${String(route.query.editTaskId || '')}`,
  () => {
    void openCreateForCurrentRoute()
  },
  { immediate: false }
)

watch(
  isM3MResponsiveMode,
  (enabled) => {
    if (enabled) {
      if (isCompactViewport.value) rightPanelExpanded.value = false
      return
    }
    rightPanelExpanded.value = true
  },
  { immediate: true }
)
</script>

<style scoped lang="scss">
@import './styles/screen-panel.scss';

.prescription-gen-page--m3m-responsive {
  position: relative;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}

@media (max-width: 1279px) {
  .prescription-gen-page--m3m-responsive {
    display: block !important;
  }

  .prescription-gen-page--m3m-responsive .map-area {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
  }

  .prescription-gen-page--m3m-responsive .left-panel-group {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    min-width: 0;
    pointer-events: none !important;
  }

  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.left-task-panel),
  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.result-summary-wrap) {
    pointer-events: auto;
    width: min(400px, 42vw) !important;
    max-width: min(400px, 42vw) !important;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right) {
    position: absolute;
    top: 0;
    right: 0;
    z-index: 20;
    height: 100%;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right .screen-collapsible-panel__content) {
    width: min(380px, calc(100vw - 16px)) !important;
    max-width: min(380px, calc(100vw - 16px)) !important;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right .screen-collapsible-panel__toggle) {
    width: 24px;
    height: 56px;
  }
}

@media (min-width: 600px) and (max-width: 899px) {
  .prescription-gen-page--m3m-responsive .left-panel-group {
    inset: auto 0 0;
    height: min(54vh, 520px);
    align-items: stretch;
  }

  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.left-task-panel),
  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.result-summary-wrap) {
    pointer-events: auto;
    width: 100% !important;
    max-width: 100% !important;
    height: 100%;
    padding: 8px 8px 0;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right.is-collapsed .screen-collapsible-panel__toggle) {
    top: 14px;
    transform: none;
  }
}

@media (max-width: 599px) {
  .prescription-gen-page--m3m-responsive .left-panel-group {
    inset: auto 0 0;
    height: min(56vh, 470px);
    align-items: stretch;
  }

  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.left-task-panel),
  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.result-summary-wrap) {
    pointer-events: auto;
    width: 100% !important;
    max-width: 100% !important;
    height: 100%;
    padding: 6px 6px 0;
  }

  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.result-summary-panel),
  .prescription-gen-page--m3m-responsive .left-panel-group :deep(.task-form-panel) {
    border-radius: 8px 8px 0 0;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right) {
    top: auto;
    bottom: 0;
    height: auto;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right .screen-collapsible-panel__content) {
    width: 100vw !important;
    max-width: 100vw !important;
    height: min(72vh, 610px);
    max-height: calc(100vh - 54px);
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right .screen-collapsible-panel__toggle) {
    top: auto;
    bottom: 14px;
    width: 34px;
    height: 44px;
    transform: none;
  }

  .prescription-gen-page--m3m-responsive :deep(.screen-collapsible-panel--right.is-collapsed .screen-collapsible-panel__toggle) {
    right: 8px;
    bottom: 12px;
  }
}

:deep(.params-panel__footer .auto-exec-checkbox .el-checkbox__label) {
  color: #9fc3dc;
  font-size: 12px;
}
</style>

<style lang="scss">
@import '../planting-plan/styles/screen-panel-popper.scss';
</style>
