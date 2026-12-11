<template>
  <div
    class="left-task-panel box-border flex h-full min-h-0 max-h-full shrink-0 flex-col p-3 pr-0"
    :class="{ 'is-dimmed': areaSelectActive }"
    :style="{ width: `${SCREEN_SIDE_PANEL_WIDTH}px`, maxWidth: `${SCREEN_SIDE_PANEL_WIDTH}px` }"
  >
    <ScreenSidePanelShell
      container-class="task-form-panel flex h-full min-h-0 flex-1 flex-col overflow-hidden rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
      header-class="shrink-0 px-3 py-2"
      content-class="flex min-h-0 flex-1 flex-col gap-2 overflow-hidden px-3 pb-3"
    >
      <template #header>
        <div class="flex items-center justify-between gap-2">
          <div class="panel-title flex min-w-0 items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
            <span>{{ panelTitle }}</span>
          </div>
          <el-tooltip content="收起" placement="bottom" :teleported="false">
            <el-button circle size="small" class="panel-icon-btn" :icon="Close" @click="emit('close')" />
          </el-tooltip>
        </div>
      </template>

      <template #content>
        <div class="params-panel flex min-h-0 flex-1 flex-col overflow-hidden">
          <div class="params-panel__header shrink-0 pb-2">
            <div class="panel-title text-[15px] font-semibold text-[#d8f0ff]">{{ workflowTitle }}</div>
            <p class="mt-1 text-[11px] leading-relaxed text-[#7ea8c4]">{{ workflowSubtitle }}</p>
            <p class="mt-2 rounded border border-[#2f627e]/60 bg-[rgba(12,28,42,0.62)] px-2 py-1.5 text-xs text-[#9fcfe8]">
              服务范围：上海市<span v-if="workflowScope === 'satellite'"> · 可选择田块或手绘 AOI</span>
            </p>
            <el-alert
              v-if="loadError"
              class="mt-2"
              type="error"
              title="访问被拒绝"
              :description="loadError"
              :closable="false"
              show-icon
            />
          </div>
          <div class="params-form-scroll min-h-0 flex-1 overflow-y-auto pr-1">
            <el-form label-position="top" class="plan-el-form pb-1">
              <div class="workflow-steps mb-2" :aria-label="`${workflowTitle}步骤`">
                <span v-for="(step, index) in workflowSteps" :key="step" :class="{ 'is-primary': index === 0 }">
                  {{ index + 1 }}. {{ step }}
                </span>
              </div>
              <el-tabs
                v-if="workflowScope === 'uav'"
                v-model="algorithmMode"
                class="algorithm-mode-tabs"
                stretch
              >
                <el-tab-pane
                  v-for="item in workflowAlgorithmOptions"
                  :key="item.value"
                  :label="item.label"
                  :name="item.value"
                >
                  <template v-if="item.value === 'rgb'">
                    <RgbCreateFields
                      v-model:rgb-image-file="rgbImageFile"
                      v-model:rgb-image-uploaded="rgbImageUploaded"
                      :rgb-uploading="rgbUploading"
                      :rgb-upload-progress="rgbUploadProgress"
                      :rgb-upload-message="rgbUploadMessage"
                      :rgb-pending-resume="rgbPendingResume"
                      :rgb-file-can-resume="rgbFileCanResume"
                      :rgb-extent-parsing="rgbExtentParsing"
                      :rgb-extent-parse-message="rgbExtentParseMessage"
                      :rgb-extent-parse-status="rgbExtentParseStatus"
                      @rgb-file-change="emit('rgb-file-change', $event)"
                      @rgb-clear-pending="emit('rgb-clear-pending')"
                      @rgb-parse-extent="emit('rgb-parse-extent')"
                    />
                  </template>
                  <template v-else-if="item.value === 'uav_multispectral'">
                    <UavCreateFields
                      v-model:input-params="inputParams"
                      v-model:uav-multi-file="uavMultiFile"
                      v-model:uav-multi-uploaded="uavMultiUploaded"
                      v-model:uav-single-band-uploaded="uavSingleBandUploaded"
                      v-model:uav-band-files="uavBandFiles"
                      :uav-uploading="uavUploading"
                      :uav-upload-progress="uavUploadProgress"
                      :uav-upload-message="uavUploadMessage"
                    />
                  </template>
                  <template v-else>
                    <div class="mode-defer-panel rounded px-2 py-3 text-xs leading-relaxed text-[#9fc3dc]">
                      未知算法模式
                    </div>
                  </template>
                </el-tab-pane>
              </el-tabs>

              <SatelliteCreateFields
                v-else
                v-model:input-params="inputParams"
                :aoi-ready="aoiReady"
                :field-count="fieldCount"
                :field-names="fieldNames"
                :candidate-scenes="candidateScenes"
                @aoi-reset="emit('aoi-reset')"
                @start-area-select="emit('start-area-select')"
              />

              <section class="form-section">
                <h4 class="form-section__title">任务信息</h4>
                <el-form-item label="任务名称" required>
                  <el-input v-model="taskName" clearable placeholder="请输入任务名称" />
                </el-form-item>
                <el-form-item label="任务描述">
                  <el-input v-model="taskDesc" type="textarea" :rows="2" resize="none" placeholder="请输入任务描述" />
                </el-form-item>
              </section>

              <section class="form-section">
                <h4 class="form-section__title">农学与肥料设置（可选微调）</h4>
                <el-form-item label="肥料类型">
                  <el-select
                    v-model="inputParams.fertilizerType"
                    class="screen-field-select w-full"
                    size="small"
                    popper-class="screen-panel-select-popper"
                    @change="handleFertilizerTypeChange"
                  >
                    <el-option
                      v-for="opt in FERTILIZER_TYPE_OPTIONS"
                      :key="opt.value"
                      :label="opt.label"
                      :value="opt.value"
                    />
                  </el-select>
                </el-form-item>

                <el-form-item v-if="inputParams.fertilizerType === 'custom'" label="当前含氮量 (%)">
                  <el-input-number
                    v-model="inputParams.nitrogenPercent"
                    class="w-full"
                    :controls="false"
                    :min="0"
                    :max="100"
                  />
                </el-form-item>
                <el-form-item v-else label="当前含氮量">
                  <el-input :model-value="`${inputParams.nitrogenPercent ?? '-'}%`" readonly />
                </el-form-item>

                <div class="grid grid-cols-2 gap-2">
                  <el-form-item label="目标施氮量 Ns (kg/ha)">
                    <el-input-number v-model="inputParams.ns" class="w-full" :controls="false" :min="0" />
                  </el-form-item>
                  <el-form-item label="移栽后天数 DAT">
                    <el-input-number v-model="inputParams.dat" class="w-full" :controls="false" :min="0" />
                  </el-form-item>
                </div>
                <el-form-item label="商品肥基准 R_product (kg/亩)">
                  <el-input-number v-model="inputParams.rProduct" class="w-full" :controls="false" :min="0" />
                </el-form-item>

                <template v-if="algorithmMode === 'rgb'">
                  <el-form-item label="植被指数模式">
                    <el-select
                      v-model="inputParams.vegIndexMode"
                      class="screen-field-select w-full"
                      size="small"
                      popper-class="screen-panel-select-popper"
                    >
                      <el-option label="自动" value="auto" />
                      <el-option label="GNDVI" value="gndvi" />
                      <el-option label="ExG" value="exg" />
                    </el-select>
                  </el-form-item>
                </template>

                <template v-if="algorithmMode === 'uav_multispectral'">
                  <div class="grid grid-cols-2 gap-2">
                    <el-form-item label="分级数">
                      <el-input-number
                        v-model="inputParams.levels"
                        class="w-full"
                        :controls="false"
                        :min="2"
                        :max="10"
                      />
                    </el-form-item>
                    <el-form-item label="波段顺序">
                      <el-input v-model="inputParams.bandOrder" placeholder="AUTO" />
                    </el-form-item>
                  </div>
                </template>
              </section>
            </el-form>
          </div>

          <div class="params-panel__footer shrink-0 pt-3">
            <div
              v-if="generateRunning"
              class="analyze-progress shrink-0 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] p-3"
            >
              <div class="mb-1 flex items-center justify-between text-xs text-[#9fc3dc]">
                <span>生成进度</span>
                <span>{{ generateProgress ?? 0 }}%</span>
              </div>
              <el-progress :percentage="generateProgress ?? 0" :stroke-width="8" :show-text="false" />
              <p class="mt-1 text-xs text-[#7ea8c4]">{{ generateMessage || '正在检索影像并生成处方…' }}</p>
            </div>
            <el-checkbox v-if="showAutoExecute" v-model="autoExecute" class="auto-exec-checkbox">
              保存后自动执行处方生成算法
            </el-checkbox>
            <div class="flex gap-2">
              <el-button size="small" class="field-action-btn flex-1" @click="emit('close')">取消</el-button>
              <el-button
                size="small"
                class="field-action-btn field-action-btn--primary flex-1"
                :loading="submitting"
                :disabled="generateRunning"
                @click="emit('submit')"
              >
                保存
              </el-button>
            </div>
          </div>
        </div>
      </template>
    </ScreenSidePanelShell>
  </div>
</template>

<script setup lang="ts">
import { Close } from '@element-plus/icons-vue'
import { computed, watch } from 'vue'
import type { PrescriptionAlgorithmMode, PrescriptionInputParams } from '@/api/business/prescription-task/types'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import { SCREEN_SIDE_PANEL_WIDTH } from '@/views/Screen/constants/panel-layout'
import { FERTILIZER_TYPE_OPTIONS } from '../constants'
import { usePrescriptionAlgorithmTypeDict } from '../hooks/usePrescriptionAlgorithmTypeHook'
import type { RgbChunkPendingResume } from '../utils/rgb-local-chunk-upload-persist'
import type { UavBandFileRole } from '../constants'
import RgbCreateFields from './create-fields/RgbCreateFields.vue'
import SatelliteCreateFields from './create-fields/SatelliteCreateFields.vue'
import UavCreateFields from './create-fields/UavCreateFields.vue'

const { algorithmModeOptions } = usePrescriptionAlgorithmTypeDict()

const props = withDefaults(
  defineProps<{
    panelTitle?: string
    loadError?: string
    workflowScope?: 'uav' | 'satellite'
    aoiReady?: boolean
    fieldCount?: number
    fieldNames?: string[]
    candidateScenes?: Array<Record<string, unknown>>
    generateRunning?: boolean
    generateProgress?: number
    generateMessage?: string
    submitting?: boolean
    showAutoExecute?: boolean
    areaSelectActive?: boolean
    rgbUploading?: boolean
    rgbUploadProgress?: number
    rgbUploadMessage?: string
    rgbPendingResume?: RgbChunkPendingResume | null
    rgbFileCanResume?: boolean
    rgbExtentParsing?: boolean
    rgbExtentParseMessage?: string
    rgbExtentParseStatus?: 'idle' | 'parsing' | 'success' | 'error' | 'too_large' | 'cancelled'
    uavUploading?: boolean
    uavUploadProgress?: number
    uavUploadMessage?: string
  }>(),
  {
    panelTitle: '新增处方任务',
    loadError: '',
    workflowScope: 'uav',
    aoiReady: false,
    fieldCount: 0,
    fieldNames: () => [],
    candidateScenes: () => [],
    generateRunning: false,
    generateProgress: 0,
    generateMessage: '',
    submitting: false,
    showAutoExecute: true,
    areaSelectActive: false
  }
)

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'submit'): void
  (e: 'aoi-reset'): void
  (e: 'start-area-select'): void
  (e: 'rgb-file-change', file: File | null): void
  (e: 'rgb-clear-pending'): void
  (e: 'rgb-parse-extent'): void
}>()

const taskName = defineModel<string>('taskName', { default: '' })
const taskDesc = defineModel<string>('taskDesc', { default: '' })
const algorithmMode = defineModel<PrescriptionAlgorithmMode>('algorithmMode', { default: 'rgb' })
const inputParams = defineModel<PrescriptionInputParams>('inputParams', { required: true })
const rgbImageFile = defineModel<File | null>('rgbImageFile', { default: null })
const rgbImageUploaded = defineModel<boolean>('rgbImageUploaded', { default: false })
const uavMultiFile = defineModel<File | null>('uavMultiFile', { default: null })
const uavMultiUploaded = defineModel<boolean>('uavMultiUploaded', { default: false })
const uavSingleBandUploaded = defineModel<boolean>('uavSingleBandUploaded', { default: false })
const uavBandFiles = defineModel<Partial<Record<UavBandFileRole, File | null>>>('uavBandFiles', {
  default: () => ({})
})
const autoExecute = defineModel<boolean>('autoExecute', { default: false })

const workflowAlgorithmOptions = computed(() =>
  algorithmModeOptions.value.filter((item) =>
    props.workflowScope === 'satellite'
      ? item.value === 'satellite'
      : item.value === 'rgb' || item.value === 'uav_multispectral'
  )
)
const workflowTitle = computed(() =>
  props.workflowScope === 'satellite' ? '卫星遥感施肥处方' : '无人机影像施肥处方'
)
const workflowSubtitle = computed(() =>
  props.workflowScope === 'satellite'
    ? '以田块或 AOI、时间范围和云量约束提交真实卫星检索与处方任务。'
    : '导入 RGB 或多光谱无人机影像，检查空间信息并生成施肥处方。'
)
const workflowSteps = computed(() =>
  props.workflowScope === 'satellite'
    ? ['选择田块 / AOI', '时间与云量', '提交检索任务', '处方设置', '生成', '结果']
    : ['数据导入', '影像检查', '处方设置', '生成任务', '结果']
)

watch(
  () => props.workflowScope,
  (scope) => {
    if (scope === 'satellite') algorithmMode.value = 'satellite'
    else if (algorithmMode.value === 'satellite') algorithmMode.value = 'rgb'
  },
  { immediate: true }
)

const handleFertilizerTypeChange = (value: string) => {
  const option = FERTILIZER_TYPE_OPTIONS.find((item) => item.value === value)
  if (option?.nitrogenPercent != null) {
    inputParams.value.nitrogenPercent = option.nitrogenPercent
  }
}
</script>

<style scoped lang="scss">
@import '../styles/screen-panel.scss';

.params-panel__footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-top: 1px solid rgba(47, 98, 126, 0.45);
}

.panel-icon-btn {
  --el-button-bg-color: rgba(20, 46, 63, 0.6);
  --el-button-border-color: rgba(38, 85, 111, 0.5);
  --el-button-hover-bg-color: rgba(35, 74, 98, 0.8);
  --el-button-hover-border-color: rgba(124, 197, 235, 0.92);
  --el-button-hover-text-color: #eaf7ff;
  border-color: rgba(38, 85, 111, 0.5);
  background: rgba(20, 46, 63, 0.6);
  color: #9fc3dc;
}

.left-task-panel.is-dimmed {
  opacity: 0.55;
  pointer-events: none;
}

.mode-defer-tip {
  border-style: solid;
}

.workflow-steps {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 5px;

  span {
    padding: 5px 7px;
    border: 1px solid rgba(47, 98, 126, 0.55);
    border-radius: 6px;
    background: rgba(12, 28, 42, 0.72);
    color: #7ea8c4;
    font-size: 10px;
  }

  .is-primary {
    border-color: rgba(96, 173, 214, 0.9);
    color: #d8f0ff;
    background: rgba(35, 82, 108, 0.52);
  }
}
</style>
