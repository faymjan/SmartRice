<template>
  <ScreenSidePanelShell
    container-class="result-summary-panel flex min-h-0 flex-1 flex-col overflow-hidden rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="shrink-0 px-3 py-2"
    content-class="flex min-h-0 flex-1 flex-col overflow-hidden px-3 pb-3"
  >
    <template #header>
      <div class="flex items-center justify-between gap-2">
        <div class="panel-title flex min-w-0 flex-col gap-0.5">
          <span class="text-[15px] font-semibold text-[#d8f0ff]">分析结果</span>
          <span v-if="planName" class="line-clamp-1 text-xs font-normal text-[#9fc3dc]">{{ planName }}</span>
        </div>
        <el-tooltip content="收起" placement="bottom" :teleported="false">
          <el-button circle size="small" class="panel-icon-btn" :icon="Close" @click="emit('close')" />
        </el-tooltip>
      </div>
    </template>

    <template #content>
      <div v-if="fieldResults.length" class="mb-2 shrink-0" data-testid="cultivation-field-result-selector">
        <label class="mb-1 block text-xs text-[#9fc3dc]">逐田块结果</label>
        <el-select v-model="selectedFieldId" class="w-full" aria-label="逐田块结果">
          <el-option v-for="field in fieldResults" :key="field.fieldId" :value="field.fieldId"
            :label="`${field.fieldName || '田块 ' + field.fieldId} · ${field.status === 'SUCCESS' ? '已完成' : field.status}`" />
        </el-select>
        <p class="mt-1 break-all text-[11px] text-[#9fc3dc]">结构化结果：{{ selectedField?.reportId || '待生成' }}</p>
      </div>
      <el-tabs v-model="activeTab" class="result-tabs shrink-0" @tab-change="handleTabChange">
        <el-tab-pane label="指标摘要" name="summary" />
        <el-tab-pane label="PDF 预览" name="pdf" />
      </el-tabs>

      <div v-show="activeTab === 'summary'" class="result-summary-scroll screen-panel-scroll min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
        <section v-if="basicRows.length" class="summary-section">
          <h4 class="summary-section__title">基本信息</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in basicRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="growthTimelineItems.length" class="summary-section">
          <PlanGrowthTimeline :items="growthTimelineItems" />
        </section>

        <section v-if="growthBlocks.length && !growthTimelineItems.length" class="summary-section">
          <h4 class="summary-section__title">生育进程</h4>
          <div class="space-y-2">
            <div
              v-for="block in growthBlocks"
              :key="block.title"
              class="summary-subcard rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] p-2"
            >
              <p class="mb-1.5 text-xs font-semibold text-[#9df58d]">{{ block.title }}</p>
              <div class="space-y-1">
                <div
                  v-for="row in block.rows"
                  :key="`${block.title}-${row.label}`"
                  class="summary-row summary-row--compact"
                >
                  <span class="summary-row__label">{{ row.label }}</span>
                  <span class="summary-row__value">{{ row.value }}</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section v-if="hasFertContent" class="summary-section">
          <h4 class="summary-section__title">肥料施用</h4>
          <div v-if="fertTotals.length" class="summary-rows mb-2 space-y-1.5">
            <p class="text-[11px] font-medium text-[#9fc3dc]">养分总量</p>
            <div v-for="row in fertTotals" :key="`t-${row.label}`" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
          <div v-if="fertRatios.length" class="summary-rows mb-2 space-y-1.5">
            <p class="text-[11px] font-medium text-[#9fc3dc]">分期比例</p>
            <div v-for="row in fertRatios" :key="`r-${row.label}`" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
          <div v-if="fertNpkRatio" class="summary-rows mb-2 space-y-1.5">
            <div class="summary-row">
              <span class="summary-row__label">N:P:K 比</span>
              <span class="summary-row__value">{{ fertNpkRatio }}</span>
            </div>
          </div>
          <div v-if="fertConstraintRows.length" class="summary-subcard mb-2 rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] p-2">
            <p class="mb-1.5 text-xs font-semibold text-[#9fc3dc]">区域施肥约束</p>
            <div class="space-y-1">
              <div
                v-for="row in fertConstraintRows"
                :key="`c-${row.label}`"
                class="summary-row summary-row--compact"
              >
                <span class="summary-row__label">{{ row.label }}</span>
                <span class="summary-row__value">{{ row.value }}</span>
              </div>
            </div>
          </div>
          <div
            v-if="fertWarnings.length"
            class="mb-2 space-y-1 rounded border border-amber-600/40 bg-amber-950/20 px-2 py-1.5"
          >
            <p class="text-[11px] font-medium text-amber-200/90">提示</p>
            <p
              v-for="(tip, idx) in fertWarnings"
              :key="`w-${idx}`"
              class="text-xs leading-relaxed text-amber-100/85"
            >
              {{ tip }}
            </p>
          </div>
          <div v-if="fertPhases.length" class="space-y-2">
            <div
              v-for="phase in fertPhases"
              :key="phase.title"
              class="summary-subcard rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] p-2"
            >
              <p class="mb-1.5 text-xs font-semibold text-[#ffe15d]">{{ phase.title }}</p>
              <div class="space-y-1">
                <div
                  v-for="row in phase.rows"
                  :key="`${phase.title}-${row.label}`"
                  class="summary-row summary-row--compact"
                >
                  <span class="summary-row__label">{{ row.label }}</span>
                  <span class="summary-row__value">{{ row.value }}</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section v-if="hasWaterContent" class="summary-section">
          <h4 class="summary-section__title">水分管理</h4>
          <div v-if="waterSections.totals.length" class="summary-rows mb-2 space-y-1.5">
            <div v-for="row in waterSections.totals" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
          <p v-if="waterSections.note" class="mb-2 text-xs leading-relaxed text-[#9fc3dc]">
            {{ waterSections.note }}
          </p>
          <div
            v-if="waterSections.stageRows.length"
            class="summary-subcard mb-2 rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] p-2"
          >
            <PlanWaterStageChart :stage-rows="waterSections.stageRows" />
          </div>
          <div v-if="waterSections.dailyRows.length" class="water-daily-table overflow-x-auto">
            <p class="mb-1.5 text-xs font-semibold text-[#9fc3dc]">逐日水分演算（前 {{ waterSections.dailyRows.length }} 天）</p>
            <table class="w-full min-w-[420px] border-collapse text-[11px]">
              <thead>
                <tr>
                  <th
                    v-for="col in waterSections.dailyColumns"
                    :key="col.key"
                    class="border border-[#2f627e]/50 bg-[rgba(20,46,63,0.75)] px-1.5 py-1 text-left font-medium text-[#9fc3dc]"
                  >
                    {{ col.label }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, idx) in waterSections.dailyRows" :key="idx">
                  <td
                    v-for="(cell, cellIdx) in row.cells"
                    :key="cellIdx"
                    class="border border-[#2f627e]/40 px-1.5 py-1 text-[#e6f7ff]"
                  >
                    {{ cell }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <el-empty v-if="!hasContent" class="summary-empty" :image-size="56" description="暂无可展示的摘要指标" />
      </div>

      <div v-show="activeTab === 'pdf'" class="pdf-preview-wrap min-h-0 flex-1 flex flex-col overflow-hidden">
        <div class="pdf-toolbar mb-2 flex shrink-0 items-center justify-between gap-2 rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] px-2 py-1.5">
          <span class="text-xs text-[#9fc3dc]">处方报告 PDF</span>
          <el-button
            v-if="pdfUrl"
            link
            size="small"
            class="pdf-open-btn"
            @click="openPdfInNewTab"
          >
            新窗口打开
          </el-button>
        </div>

        <div v-if="pdfLoading" class="pdf-state flex flex-1 items-center justify-center text-sm text-[#9fc3dc]">
          <span>正在加载 PDF…</span>
        </div>
        <div v-else-if="pdfError" class="pdf-state flex flex-1 flex-col items-center justify-center gap-2 px-3 text-center">
          <p class="text-sm text-[#f0a8a8]">{{ pdfError }}</p>
          <div class="flex flex-wrap justify-center gap-2">
            <el-button size="small" class="field-action-btn" @click="loadPdfPreview">重试 MinIO</el-button>
            <el-button size="small" class="field-action-btn field-action-btn--primary" @click="loadPdfViaProxy">
              Spring 代理下载
            </el-button>
          </div>
        </div>
        <iframe
          v-else-if="pdfUrl"
          :src="pdfUrl"
          type="application/pdf"
          class="pdf-frame min-h-0 flex-1 w-full rounded border border-[#2f627e]/50 bg-[#525659]"
          title="播栽方案 PDF 预览"
        />
        <el-empty v-else class="pdf-state flex-1" :image-size="56" description="暂无 PDF 报告" />
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Close } from '@element-plus/icons-vue'
import to from 'await-to-js'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import PlanGrowthTimeline from './PlanGrowthTimeline.vue'
import PlanWaterStageChart from './PlanWaterStageChart.vue'
import { downloadPlantingPlanPdf, getPlantingPlanPdfUrl } from '@/api/business/planting-plan'
import {
  buildGrowthTimelineItems,
  getBasicSummaryRows,
  getFertilizerSections,
  getGrowthStageBlocks,
  getWaterSections,
  isPlainObject
} from '../utils/result-summary.util'

const props = defineProps<{
  summary?: Record<string, unknown> | null
  planName?: string
  planId?: string | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const activeTab = ref<'summary' | 'pdf'>('summary')
const pdfUrl = ref('')
const pdfLoading = ref(false)
const pdfError = ref('')
const pdfUsedFallback = ref(false)
const loadedPlanId = ref<string | null>(null)
let pdfRevision = 0
let pdfBlobUrl: string | null = null

const revokePdfBlob = () => {
  if (pdfBlobUrl) {
    URL.revokeObjectURL(pdfBlobUrl)
    pdfBlobUrl = null
  }
}

interface FieldResult {
  fieldId: string
  fieldName?: string
  status: string
  reportId?: string
  resultSummary?: Record<string, unknown>
}
const fieldResults = computed<FieldResult[]>(() =>
  ['CULTIVATION_PER_FIELD_V1', 'CULTIVATION_PARENT_REPORT_V1'].includes(String(props.summary?.schema || ''))
    && Array.isArray(props.summary?.fields)
    ? props.summary.fields as FieldResult[] : [])
const selectedFieldId = ref('')
watch(fieldResults, (fields) => {
  if (!fields.some(f => f.fieldId === selectedFieldId.value)) selectedFieldId.value = fields[0]?.fieldId || ''
}, { immediate: true })
const selectedField = computed(() => fieldResults.value.find(f => f.fieldId === selectedFieldId.value))
const resultIdentity = computed(() => props.planId || '')
const normalizedSummary = computed(() => {
  const summary = fieldResults.value.length ? selectedField.value?.resultSummary : props.summary
  return isPlainObject(summary) ? summary : {}
})

const basicRows = computed(() => getBasicSummaryRows(normalizedSummary.value))
const growthTimelineItems = computed(() => buildGrowthTimelineItems(normalizedSummary.value.growthStages))
const growthBlocks = computed(() => getGrowthStageBlocks(normalizedSummary.value.growthStages))
const fertSections = computed(() => getFertilizerSections(normalizedSummary.value))
const fertTotals = computed(() => fertSections.value.totals)
const fertRatios = computed(() => fertSections.value.ratios)
const fertNpkRatio = computed(() => fertSections.value.npkRatio)
const fertWarnings = computed(() => fertSections.value.warnings)
const fertConstraintRows = computed(() => fertSections.value.constraintRows)
const fertPhases = computed(() => fertSections.value.phases)
const waterSections = computed(() => getWaterSections(normalizedSummary.value))

const hasFertContent = computed(
  () =>
    fertTotals.value.length > 0 ||
    fertRatios.value.length > 0 ||
    Boolean(fertNpkRatio.value) ||
    fertWarnings.value.length > 0 ||
    fertConstraintRows.value.length > 0 ||
    fertPhases.value.length > 0
)

const hasWaterContent = computed(
  () =>
    waterSections.value.totals.length > 0 ||
    waterSections.value.stageRows.length > 0 ||
    waterSections.value.dailyRows.length > 0 ||
    Boolean(waterSections.value.note)
)

const hasContent = computed(
  () =>
    basicRows.value.length > 0 ||
    growthTimelineItems.value.length > 0 ||
    growthBlocks.value.length > 0 ||
    hasFertContent.value ||
    hasWaterContent.value
)

const resetPdfState = () => {
  pdfRevision++
  revokePdfBlob()
  pdfUrl.value = ''
  pdfError.value = ''
  pdfLoading.value = false
  pdfUsedFallback.value = false
  loadedPlanId.value = null
}

const applyPdfBlob = (blob: Blob) => {
  if (!blob?.size) {
    throw new Error('empty blob')
  }
  revokePdfBlob()
  pdfBlobUrl = URL.createObjectURL(blob)
  pdfUrl.value = pdfBlobUrl
}

const resolvePdfPreviewUrl = async (remoteUrl: string, revision: number): Promise<string> => {
  const res = await fetch(remoteUrl, { cache: 'no-store' })
  if (!res.ok) {
    throw new Error(`fetch failed: ${res.status}`)
  }
  const contentType = (res.headers.get('content-type') || '').toLowerCase()
  if (!contentType.includes('application/pdf')) {
    throw new Error('not pdf content')
  }
  const blob = await res.blob()
  if (revision !== pdfRevision) throw new Error('superseded report request')
  applyPdfBlob(blob)
  return pdfBlobUrl!
}

const loadPdfViaProxy = async () => {
  const revision = pdfRevision
  const id = props.planId
  if (!id) {
    pdfError.value = '方案 ID 无效'
    return
  }
  pdfLoading.value = true
  pdfError.value = ''
  const [err, blob] = await to(downloadPlantingPlanPdf(id))
  if (revision !== pdfRevision) return
  pdfLoading.value = false
  if (err || !blob) {
    pdfError.value = 'PDF 代理下载失败，请确认分析已完成'
    return
  }
  try {
    applyPdfBlob(blob as Blob)
    pdfUsedFallback.value = true
    loadedPlanId.value = resultIdentity.value
    pdfError.value = ''
  } catch {
    pdfError.value = 'PDF 预览解析失败'
  }
}

const loadPdfPreview = async () => {
  const revision = pdfRevision
  const id = props.planId
  if (!id) {
    pdfError.value = '方案 ID 无效'
    return
  }
  if (pdfLoading.value) return
  pdfLoading.value = true
  pdfError.value = ''
  pdfUsedFallback.value = false

  const [err, res] = await to(getPlantingPlanPdfUrl(id))
  if (revision !== pdfRevision) return
  if (err || !res?.data?.url) {
    pdfLoading.value = false
    await loadPdfViaProxy()
    return
  }

  try {
    await resolvePdfPreviewUrl(res.data.url, revision)
    if (revision !== pdfRevision) return
    loadedPlanId.value = resultIdentity.value
  } catch {
    if (revision !== pdfRevision) return
    pdfLoading.value = false
    await loadPdfViaProxy()
  } finally {
    if (revision === pdfRevision) pdfLoading.value = false
  }
}

const handleTabChange = (name: string | number) => {
  if (name === 'pdf' && props.planId && loadedPlanId.value !== resultIdentity.value) {
    void loadPdfPreview()
  }
}

const openPdfInNewTab = () => {
  if (pdfUrl.value) window.open(pdfUrl.value, '_blank', 'noopener,noreferrer')
}

watch(
  () => resultIdentity.value,
  (id, prev) => {
    if (id !== prev) resetPdfState()
    if (activeTab.value === 'pdf' && id) void loadPdfPreview()
  }
)
</script>

<style scoped lang="scss">
@import '../styles/screen-panel.scss';

.panel-icon-btn {
  border-color: rgba(38, 85, 111, 0.5);
  background: rgba(20, 46, 63, 0.6);
  color: #9fc3dc;
  transition: all 0.2s ease;

  &:hover {
    color: #eaf7ff;
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.8);
  }
}

.result-tabs {
  :deep(.el-tabs__header) {
    margin-bottom: 10px;
  }

  :deep(.el-tabs__nav-wrap::after) {
    background-color: rgba(47, 98, 126, 0.55);
  }

  :deep(.el-tabs__item) {
    height: 32px;
    padding: 0 12px;
    font-size: 12px;
    color: #9fc3dc;

    &.is-active {
      color: #d8f0ff;
    }

    &:hover {
      color: #eaf7ff;
    }
  }

  :deep(.el-tabs__active-bar) {
    background-color: #60add6;
  }
}

.summary-section__title {
  margin: 0 0 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid rgba(47, 98, 126, 0.55);
  font-size: 13px;
  font-weight: 600;
  color: #d8f0ff;
}

.summary-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  font-size: 12px;
  line-height: 1.5;

  &__label {
    flex-shrink: 0;
    color: #9fc3dc;
  }

  &__value {
    text-align: right;
    color: #e6f7ff;
    word-break: break-word;
  }

  &--compact {
    font-size: 11px;
  }
}

.result-summary-scroll {
  padding-right: 2px;
}

.summary-empty {
  padding: 24px 0;
}

.pdf-preview-wrap {
  min-height: 0;
}

.pdf-frame {
  border: none;
}

.pdf-open-btn {
  color: #9fc3dc;

  &:hover {
    color: #eaf7ff;
  }
}

.pdf-state {
  min-height: 120px;
}

.water-daily-table {
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 197, 235, 0.7) rgba(20, 46, 63, 0.45);
}
</style>
