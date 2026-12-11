<template>
  <ScreenSidePanelShell
    container-class="params-panel flex min-h-0 flex-1 flex-col rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="shrink-0 px-3 py-2"
    content-class="flex min-h-0 flex-1 flex-col overflow-hidden px-3 pb-3"
  >
    <template #header>
      <div class="panel-title text-[15px] font-semibold text-[#d8f0ff]">方案参数</div>
    </template>
    <template #content>
      <div class="params-form-scroll min-h-0 flex-1 overflow-y-auto pr-1">
        <div class="mb-2 rounded border border-[#2f627e]/60 bg-[rgba(12,28,42,0.62)] px-2 py-2 text-xs leading-relaxed text-[#9fcfe8]">
          服务范围：上海市 · 支持单田块或多田块；系统逐田块核对真实 primary 样本与栽培输入，并采用整批全通过或整批阻断语义。
        </div>
        <div
          class="mb-2 rounded border border-[#2f627e]/60 bg-[rgba(12,28,42,0.72)] px-2 py-2 text-xs text-[#b9ddef]"
          data-testid="cultivation-batch-preflight"
          :data-selected-field-count="selectedFieldCount"
          :data-ready-field-count="batchPreflight?.readyFieldCount ?? 0"
          :data-batch-submit-allowed="String(Boolean(batchPreflight?.batchSubmitAllowed))"
        >
          <div class="mb-1 font-medium text-[#d8f0ff]">逐田块土壤与执行预检</div>
          <div v-if="!selectedFieldCount">请先选择一个或多个真实田块。</div>
          <div v-else-if="soilLoading">正在校验 {{ selectedFieldCount }} 个田块的真实样本与栽培输入…</div>
          <template v-else-if="batchPreflight">
            <div>
              已选 {{ batchPreflight.selectedFieldCount }} 块 · primary 真实样本 {{ primaryBindingCount }} 块 ·
              执行就绪 {{ batchPreflight.readyFieldCount }} 块
            </div>
            <div v-if="batchPreflight.batchSubmitAllowed" class="mt-1 text-emerald-300">
              全部田块预检通过，可按整批 all-or-none 语义提交。
            </div>
            <div v-else class="mt-1 text-rose-300" data-testid="cultivation-block-reason">
              田块仍可见、可选择并可保存草稿；执行保持阻断：{{ blockedReasonSummary }}
            </div>
          </template>
          <div v-else-if="selectedFieldCount" class="text-rose-300">
            预检状态暂不可用，不会隐藏田块，也不会使用默认值替代实测输入。
          </div>

          <template v-if="showLegacyDatasetBinding">
            <div class="mb-1 mt-2 border-t border-[#2f627e]/50 pt-2 font-medium text-[#d8f0ff]">当前田块采样数据集</div>
            <div class="flex items-center gap-2">
              <el-select
                v-model="selectedDatasetId"
                class="screen-field-select min-w-0 flex-1"
                size="small"
                placeholder="请选择有明确来源的采样数据集"
                :disabled="readOnly || bindingLoading || !datasetOptions.length"
              >
                <el-option
                  v-for="dataset in datasetOptions"
                  :key="dataset.datasetId"
                  :label="`${dataset.datasetName} · ${dataset.sampleCount} 点`"
                  :value="dataset.datasetId"
                  :disabled="!dataset.validForCultivation"
                />
              </el-select>
              <el-button
                size="small"
                class="field-action-btn"
                :loading="bindingLoading"
                :disabled="readOnly || !selectedDatasetId || selectedDatasetId === currentBinding?.datasetId"
                @click="$emit('bind-dataset')"
              >
                {{ currentBinding ? '更换绑定' : '确认绑定' }}
              </el-button>
            </div>
            <div v-if="currentBinding" class="mt-1 text-emerald-300">
              已绑定：{{ currentBinding.datasetName }} · {{ currentBinding.sampleCount }} 点 ·
              {{ currentBinding.sourceType }} / {{ currentBinding.sourceReference }}
            </div>
            <div v-else-if="datasetOptions.length" class="mt-1 text-rose-300">
              当前田块尚未显式绑定数据集；保存和分析均已阻断。
            </div>
            <div v-else class="mt-1 text-rose-300">
              当前田块没有可用的权威采样数据集，不会使用默认值或邻近田块替代。
            </div>
          </template>
        </div>
        <el-form label-position="top" class="plan-el-form pb-1" :disabled="readOnly">
          <section class="form-section">
            <h4 class="form-section__title">方案信息</h4>
            <el-form-item label="方案名称" required>
              <el-input v-model="planName" clearable placeholder="请输入方案名称" />
            </el-form-item>
            <el-form-item label="方案描述">
              <el-input v-model="planDesc" type="textarea" :rows="3" resize="none" placeholder="请输入方案描述" />
            </el-form-item>
          </section>

          <section class="form-section">
            <h4 class="form-section__title">产能品种</h4>
            <el-form-item label="目标产量 (kg/亩)" required>
              <el-input-number v-model="inputParams.targetYield" class="w-full" :controls="false" :min="0" />
            </el-form-item>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="近三年均产 (kg/亩)">
                <el-input-number v-model="inputParams.avgYield3Years" class="w-full" :controls="false" :min="0" />
              </el-form-item>
              <el-form-item label="当地最高记录 (kg/亩)">
                <el-input-number v-model="inputParams.localMaxYield" class="w-full" :controls="false" :min="0" />
              </el-form-item>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="栽培品种" required>
                <el-input v-model="inputParams.plantingVariety" placeholder="如：南粳46" />
              </el-form-item>
              <el-form-item label="标准生育期 (天)">
                <el-input-number v-model="inputParams.growthDays" class="w-full" :controls="false" :min="1" />
              </el-form-item>
            </div>
          </section>

          <section class="form-section">
            <h4 class="form-section__title">地理时空</h4>
            <el-form-item label="决策地点">
              <el-tree-select
                v-model="selectedDistrictId"
                :data="districtTreeOptions"
                :props="districtTreeProps"
                node-key="id"
                class="screen-field-select w-full"
                size="small"
                filterable
                check-strictly
                :render-after-expand="false"
                placeholder="请选择决策地点"
                :loading="districtLoading"
                popper-class="screen-panel-select-popper screen-panel-tree-select-popper"
                @change="handleDistrictChange"
              />
            </el-form-item>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="纬度 (°N)">
                <el-input-number v-model="inputParams.latitude" class="w-full" :controls="false" :step="0.0001" :precision="4" />
              </el-form-item>
              <el-form-item label="经度 (°E)">
                <el-input-number v-model="inputParams.longitude" class="w-full" :controls="false" :step="0.0001" :precision="4" />
              </el-form-item>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="实际播期" required>
                <el-date-picker
                  v-model="inputParams.actualSowingDate"
                  type="date"
                  value-format="YYYY-MM-DD"
                  size="small"
                  class="screen-field-date w-full"
                  popper-class="screen-panel-date-popper"
                />
              </el-form-item>
              <el-form-item label="实际移栽期">
                <el-date-picker
                  v-model="inputParams.actualTransplantDate"
                  type="date"
                  value-format="YYYY-MM-DD"
                  size="small"
                  class="screen-field-date w-full"
                  popper-class="screen-panel-date-popper"
                />
              </el-form-item>
            </div>
            <el-form-item label="驱动气象模型">
              <el-select
                v-model="inputParams.weatherStartYear"
                class="screen-field-select w-full"
                size="small"
                popper-class="screen-panel-select-popper"
              >
                <el-option label="常年平均历史气象 (推荐)" value="常年" />
                <el-option label="2024 年度气象复盘" value="2024" />
                <el-option label="2023 年度气象复盘" value="2023" />
              </el-select>
            </el-form-item>
          </section>

          <section class="form-section">
            <h4 class="form-section__title">农事实操</h4>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="种植方式">
                <el-select
                  v-model="inputParams.plantingMethod"
                  class="screen-field-select w-full"
                  size="small"
                  popper-class="screen-panel-select-popper"
                >
                  <el-option label="机插" value="机插" />
                  <el-option label="直播" value="直播" />
                </el-select>
              </el-form-item>
              <el-form-item label="种植制度">
                <el-input v-model="inputParams.plantingSystem" />
              </el-form-item>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="前茬作物">
                <el-input v-model="inputParams.prevCrop" />
              </el-form-item>
              <el-form-item label="前茬收获日期">
                <el-date-picker
                  v-model="inputParams.prevHarvestPeriod"
                  type="date"
                  value-format="YYYY-MM-DD"
                  size="small"
                  class="screen-field-date w-full"
                  popper-class="screen-panel-date-popper"
                />
              </el-form-item>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="秸秆还田比例">
                <el-select
                  v-model="inputParams.strawReturn"
                  class="screen-field-select w-full"
                  size="small"
                  popper-class="screen-panel-select-popper"
                >
                  <el-option label="2/3 还田" value="2/3还田" />
                  <el-option label="全量还田" value="全量还田" />
                  <el-option label="不还田" value="不还田" />
                </el-select>
              </el-form-item>
              <el-form-item label="有机肥方案">
                <el-input v-model="inputParams.organicFertilizerType" />
              </el-form-item>
            </div>
          </section>

          <section class="form-section">
            <h4 class="form-section__title">高阶参数</h4>
            <div class="grid grid-cols-2 gap-2">
              <el-form-item label="千粒重 (g)">
                <el-input-number v-model="varietyParams.GW" class="w-full" :controls="false" :step="0.1" />
              </el-form-item>
              <el-form-item label="基本苗 (万/亩)">
                <el-input-number v-model="varietyParams.OPD" class="w-full" :controls="false" :step="0.1" />
              </el-form-item>
              <el-form-item label="结实率 (%)">
                <el-input-number v-model="varietyParams.ER" class="w-full" :controls="false" :step="0.1" />
              </el-form-item>
              <el-form-item label="发芽率 (%)">
                <el-input-number v-model="varietyParams.GR" class="w-full" :controls="false" :step="0.1" />
              </el-form-item>
              <el-form-item label="成苗率 (%)">
                <el-input-number v-model="varietyParams.SP" class="w-full" :controls="false" :step="0.1" />
              </el-form-item>
              <el-form-item label="播种深度 (cm)">
                <el-input-number v-model="inputParams.sowingDepth" class="w-full" :controls="false" :min="0" />
              </el-form-item>
            </div>
            <div class="grid grid-cols-3 gap-2">
              <el-form-item label="N 利用率">
                <el-input-number v-model="inputParams.chlorineUtilization" class="w-full" :controls="false" :step="0.05" :max="1" />
              </el-form-item>
              <el-form-item label="P 利用率">
                <el-input-number v-model="inputParams.phosphorusUtilization" class="w-full" :controls="false" :step="0.05" :max="1" />
              </el-form-item>
              <el-form-item label="K 利用率">
                <el-input-number v-model="inputParams.potassiumUtilization" class="w-full" :controls="false" :step="0.05" :max="1" />
              </el-form-item>
            </div>
          </section>
        </el-form>
      </div>
      <div v-if="$slots.actions" class="params-panel__footer shrink-0 pt-3">
        <slot name="actions" />
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import type {
  CultivationBatchPreflight,
  PlantingPlanInputParams,
  SamplingDataset,
  SoilDatasetBinding
} from '@/api/business/planting-plan/types'
import { usePlantingPlanDistrictHook } from '../hooks/usePlantingPlanDistrictHook'

const planName = defineModel<string>('planName', { default: '' })
const planDesc = defineModel<string>('planDesc', { default: '' })
const inputParams = defineModel<PlantingPlanInputParams>('inputParams', { required: true })
const selectedDatasetId = defineModel<string | null>('selectedDatasetId', { default: null })

const props = defineProps<{
  readOnly?: boolean
  selectedFieldCount: number
  soilLoading?: boolean
  batchPreflight?: CultivationBatchPreflight | null
  datasetOptions: SamplingDataset[]
  currentBinding?: SoilDatasetBinding | null
  bindingLoading?: boolean
}>()

defineEmits<{ (event: 'bind-dataset'): void }>()

const soilVariableLabels: Record<string, string> = {
  organic_matter_g_per_kg: '有机质',
  total_n_g_per_kg: '全氮',
  total_p_mg_per_kg: '全磷',
  total_k_mg_per_kg: '全钾',
  ph: 'pH',
  moisture_g_per_kg: '含水量（可选）'
}

const primaryBindingCount = computed(() => (props.batchPreflight?.fields || [])
  .filter((field) => Boolean(field.primarySample)).length)

const showLegacyDatasetBinding = computed(() => props.selectedFieldCount === 1
  && Boolean(props.batchPreflight)
  && primaryBindingCount.value === 0)

const blockedReasonSummary = computed(() => {
  const blocked = (props.batchPreflight?.fields || []).filter((field) => !field.status.startsWith('READY_'))
  const missing = new Set(blocked.flatMap((field) => field.soilExecutionReadiness?.missingVariables || []))
  const labels = [...missing].map((key) => soilVariableLabels[key] || key)
  if (labels.length) return `${blocked.length} 块缺少 ${labels.join('、')}`
  const reason = blocked.find((field) => field.blockedReason)?.blockedReason
  return reason || `${blocked.length} 块未通过执行门禁`
})

const {
  loading: districtLoading,
  districtTreeOptions,
  selectedDistrictId,
  handleDistrictChange
} = usePlantingPlanDistrictHook(inputParams)

const districtTreeProps = {
  value: 'id',
  label: 'name',
  children: 'children'
} as const

const varietyParams = computed({
  get() {
    if (!inputParams.value.varietyParams) {
      inputParams.value.varietyParams = { SP: 98, GR: 90, ER: 85, GW: 25, OPD: 12.5 }
    }
    return inputParams.value.varietyParams as Record<string, number>
  },
  set(v) {
    inputParams.value = { ...inputParams.value, varietyParams: v }
  }
})
</script>

<style scoped lang="scss">
@import '../styles/screen-panel.scss';

.params-panel__footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-top: 1px solid rgba(47, 98, 126, 0.45);
}
</style>
