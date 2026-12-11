<template>
  <div
    class="result-summary-wrap box-border flex h-full min-h-0 max-h-full shrink-0 flex-col p-3 pr-0"
    :style="{ width: `min(${SCREEN_SIDE_PANEL_WIDTH}px, 100vw)`, maxWidth: '100vw' }"
  >
    <div
      class="mb-2 shrink-0 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] px-3 py-2 text-xs leading-relaxed text-[#9fc3dc]"
    >
      无人机多光谱消息化真算已开放。支持 multi_band / single_band 分片上传与 WMS 图层、产物下载。
    </div>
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
    <PrescriptionResultBody
      class="min-h-0 flex-1"
      panel-title="无人机多光谱详情"
      :summary="task?.resultSummary"
      :manifest="task?.artifactManifest"
      :config-param-rows="configParamRows"
      :task-name="task?.taskName"
      :task-id="taskId"
      :execution-mode="task?.executionMode"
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
</script>
