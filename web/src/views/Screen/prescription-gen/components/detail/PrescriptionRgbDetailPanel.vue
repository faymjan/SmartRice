<template>
  <div
    class="result-summary-wrap box-border flex h-full min-h-0 max-h-full shrink-0 flex-col p-3 pr-0"
    :style="{ width: `min(${SCREEN_SIDE_PANEL_WIDTH}px, 100vw)`, maxWidth: '100vw' }"
  >
    <div
      v-if="generateRunning"
      class="mb-2 shrink-0 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] px-3 py-2"
    >
      <div class="mb-1 flex items-center justify-between text-xs text-[#9fc3dc]">
        <span>生成进度</span>
        <span>{{ generateProgress ?? 0 }}%</span>
      </div>
      <el-progress :percentage="generateProgress ?? 0" :stroke-width="8" :show-text="false" />
      <p class="mt-1 text-xs text-[#7ea8c4]">{{ generateMessage || '处方生成中…' }}</p>
    </div>
    <div
      v-if="archiveStatusText"
      class="mb-2 shrink-0 rounded border px-3 py-2 text-xs"
      :class="archiveStatusClass"
    >
      {{ archiveStatusText }}
    </div>
    <PrescriptionResultBody
      class="min-h-0 flex-1"
      :panel-title="panelTitle"
      :summary="task?.resultSummary"
      :manifest="task?.artifactManifest"
      :config-param-rows="configParamRows"
      :task-name="task?.taskName"
      :task-id="taskId"
      :execution-mode="task?.executionMode"
      :selected-scene-id="task?.selectedSceneId"
      :total-area="task?.totalArea"
      :field-count="task?.fieldCount"
      :input-preview="inputPreview"
      :input-tile-visible="inputTileVisible"
      :input-extent-visible="inputExtentVisible"
      :downloading="downloading"
      :report-loading="reportLoading"
      v-model:layer-visible="layerVisible"
      @close="emit('close')"
      @download-zip="emit('download-zip')"
      @download-tif="emit('download-tif')"
      @download-pdf="emit('download-pdf')"
      @open-pdf="emit('open-pdf')"
      @locate="emit('locate')"
      @locate-input="emit('locate-input')"
      @layer-toggle="emit('layer-toggle', $event)"
      @toggle-input-layer="emit('toggle-input-layer', $event)"
      @toggle-input-extent="emit('toggle-input-extent', $event)"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { SCREEN_SIDE_PANEL_WIDTH } from '@/views/Screen/constants/panel-layout'
import type { PrescriptionInputPreview, PrescriptionTask } from '@/api/business/prescription-task/types'
import PrescriptionResultBody from '../PrescriptionResultBody.vue'
import { getRgbConfigParamRows } from '../../utils/rgb-config-params.util'

const props = withDefaults(
  defineProps<{
    panelTitle?: string
    task?: PrescriptionTask | null
    taskId?: string | null
    downloading?: boolean
    reportLoading?: boolean
    generateRunning?: boolean
    generateProgress?: number
    generateMessage?: string
    inputPreview?: PrescriptionInputPreview | null
    inputTileVisible?: boolean
    inputExtentVisible?: boolean
  }>(),
  {
    panelTitle: 'RGB 处方详情',
    downloading: false,
    reportLoading: false,
    generateRunning: false,
    generateProgress: 0,
    generateMessage: '',
    inputPreview: null,
    inputTileVisible: true,
    inputExtentVisible: true
  }
)

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'download-zip'): void
  (e: 'download-tif'): void
  (e: 'download-pdf'): void
  (e: 'open-pdf'): void
  (e: 'locate'): void
  (e: 'locate-input'): void
  (e: 'layer-toggle', payload: { layerKind: string; visible: boolean }): void
  (e: 'toggle-input-layer', visible: boolean): void
  (e: 'toggle-input-extent', visible: boolean): void
}>()

const layerVisible = defineModel<boolean>('layerVisible', { default: true })

const configParamRows = computed(() =>
  getRgbConfigParamRows(
    (props.task?.inputParams || null) as Record<string, unknown> | null,
    (props.task?.resultSummary || null) as Record<string, unknown> | null
  )
)

const archiveStatusText = computed(() => {
  const status = props.task?.archiveStatus
  if (status === 'pending' || status === 'running') {
    return '产物正在异步归档至对象存储，归档完成前下载走实时通道'
  }
  if (status === 'failed' || status === 'partial') {
    return `产物归档失败（${props.task?.archiveError || '请到运维页面查看'}），可到运维页面重试`
  }
  if (status === 'success') {
    return '产物已归档至对象存储'
  }
  return ''
})

const archiveStatusClass = computed(() => {
  const status = props.task?.archiveStatus
  if (status === 'failed' || status === 'partial') {
    return 'border-[#a03a3a]/70 bg-[rgba(60,20,20,0.72)] text-[#f0a8a8]'
  }
  if (status === 'pending' || status === 'running') {
    return 'border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] text-[#9fc3dc]'
  }
  return 'border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] text-[#8fd4a8]'
})
</script>
