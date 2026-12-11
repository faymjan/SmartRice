<template>
  <ScreenSidePanelShell
    container-class="result-summary-panel flex min-h-0 flex-1 flex-col overflow-hidden rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="shrink-0 px-3 py-2"
    content-class="flex min-h-0 flex-1 flex-col overflow-hidden px-3 pb-3"
  >
    <template #header>
      <div class="flex items-center justify-between gap-2">
        <div class="panel-title flex min-w-0 flex-col gap-0.5">
          <span class="text-[15px] font-semibold text-[#d8f0ff]">{{ panelTitle }}</span>
          <span v-if="taskName" class="line-clamp-1 text-xs font-normal text-[#9fc3dc]">{{ taskName }}</span>
        </div>
        <el-tooltip content="收起" placement="bottom" :teleported="false">
          <el-button
            circle
            size="small"
            class="panel-icon-btn shrink-0"
            :icon="Close"
            aria-label="收起处方结果"
            @click="emit('close')"
          />
        </el-tooltip>
      </div>
    </template>

    <template #content>
      <el-tabs v-model="activeTab" class="result-tabs shrink-0" @tab-change="handleTabChange">
        <el-tab-pane v-if="showConfigTab" label="基本参数" name="config" />
        <el-tab-pane label="处方摘要" name="summary" />
        <el-tab-pane label="结果图层" name="legend" />
        <el-tab-pane v-if="showThematicTab" label="专题图" name="views" />
        <el-tab-pane v-if="showReportTab" label="分析报告" name="report" />
      </el-tabs>

      <div
        v-show="showConfigTab && activeTab === 'config'"
        class="result-summary-scroll screen-panel-scroll min-h-0 flex-1 space-y-3 overflow-y-auto pr-1"
      >
        <section v-if="configParamRows.length" class="summary-section">
          <h4 class="summary-section__title">配置参数</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in configParamRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="inputFileRows.length" class="summary-section">
          <div class="mb-2 flex items-center justify-between gap-2 border-b border-[rgba(47,98,126,0.55)] pb-1.5">
            <h4 class="m-0 text-[13px] font-semibold text-[#d8f0ff]">输入影像</h4>
            <el-button
              size="small"
              class="field-action-btn shrink-0"
              :disabled="!canLocateInput"
              @click="emit('locate-input')"
            >
              自动定位
            </el-button>
          </div>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in inputFileRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
          <p
            class="mt-1.5 text-[11px] leading-relaxed"
            :class="props.inputPreview?.cogStatus === 'failed' ? 'text-[#f0a8a8]' : 'text-[#7ea8c4]'"
          >
            {{ cogStatusText }}
          </p>
          <div class="mt-2 space-y-1">
            <label class="flex cursor-pointer items-center gap-2 text-xs text-[#d8f0ff]">
              <el-checkbox
                :model-value="inputTileVisible"
                :disabled="!cogReady"
                @update:model-value="(val: boolean | string | number) => emit('toggle-input-layer', Boolean(val))"
              />
              <span>显示原始影像（COG 动态切片预览）</span>
            </label>
            <label class="flex cursor-pointer items-center gap-2 text-xs text-[#d8f0ff]">
              <el-checkbox
                :model-value="inputExtentVisible"
                @update:model-value="(val: boolean | string | number) => emit('toggle-input-extent', Boolean(val))"
              />
              <span>显示影像范围</span>
            </label>
          </div>
        </section>

        <el-empty
          v-if="!configParamRows.length && !inputFileRows.length"
          class="summary-empty"
          :image-size="56"
          description="暂无配置参数"
        />
      </div>

      <div
        v-show="activeTab === 'summary'"
        class="result-summary-scroll screen-panel-scroll min-h-0 flex-1 space-y-3 overflow-y-auto pr-1"
      >
        <section v-if="basicRows.length" class="summary-section">
          <h4 class="summary-section__title">基本信息</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in basicRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="sceneRows.length" class="summary-section">
          <h4 class="summary-section__title">影像信息</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in sceneRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="statisticsRows.length" class="summary-section">
          <h4 class="summary-section__title">处方统计</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in statisticsRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="nitrogenRows.length" class="summary-section">
          <h4 class="summary-section__title">施氮统计</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in nitrogenRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="zoneRows.length" class="summary-section">
          <h4 class="summary-section__title">分区施肥</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in zoneRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <section v-if="indexCards.length" class="summary-section">
          <h4 class="summary-section__title">农学指标</h4>
          <div class="grid grid-cols-1 gap-2">
            <div
              v-for="card in indexCards"
              :key="card.key"
              class="rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] px-2.5 py-2"
            >
              <div class="mb-1 text-xs font-medium text-[#d8f0ff]">{{ card.title }}</div>
              <div class="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-[#9fc3dc]">
                <span v-if="card.mean != null">均值 {{ card.mean }}{{ card.unit ? ` ${card.unit}` : '' }}</span>
                <span v-if="card.min != null">最小 {{ card.min }}</span>
                <span v-if="card.max != null">最大 {{ card.max }}</span>
              </div>
            </div>
          </div>
        </section>

        <section v-if="qualityRows.length" class="summary-section">
          <h4 class="summary-section__title">质量追踪</h4>
          <div class="summary-rows space-y-1.5">
            <div v-for="row in qualityRows" :key="row.label" class="summary-row">
              <span class="summary-row__label">{{ row.label }}</span>
              <span class="summary-row__value">{{ row.value }}</span>
            </div>
          </div>
        </section>

        <el-empty v-if="!hasSummaryContent" class="summary-empty" :image-size="56" description="暂无可展示的摘要指标" />
      </div>

      <div
        v-show="activeTab === 'legend'"
        class="result-summary-scroll screen-panel-scroll min-h-0 flex-1 space-y-3 overflow-y-auto pr-1"
      >
        <section class="summary-section">
          <div class="mb-2 flex items-center justify-between gap-2 border-b border-[rgba(47,98,126,0.55)] pb-1.5">
            <h4 class="m-0 text-[13px] font-semibold text-[#d8f0ff]">地图图层</h4>
            <el-button
              size="small"
              class="field-action-btn shrink-0"
              :disabled="!canLocate"
              @click="emit('locate')"
            >
              自动定位
            </el-button>
          </div>
          <div
            v-if="mapUnavailable"
            class="rounded border border-[#a86666]/70 bg-[rgba(92,35,35,0.32)] px-2 py-2 text-xs text-[#f0b2b2]"
            data-testid="layer-unavailable-state"
          >
            历史结果仍可查看，但地图图层当前不可用（{{ mapUnavailableReason }}）。
          </div>
          <div v-else-if="mapServices.length" class="space-y-1.5">
            <label
              v-for="svc in mapServices"
              :key="svc.layerKind"
              class="flex cursor-pointer items-center gap-2 text-xs text-[#d8f0ff]"
            >
              <el-checkbox
                :model-value="Boolean(layerVisibility[svc.layerKind])"
                @update:model-value="(val: boolean | string | number) => handleMapServiceToggle(svc.layerKind, Boolean(val))"
              />
              <span>{{ svc.title }}</span>
            </label>
          </div>
          <el-checkbox
            v-else-if="!mapUnavailable"
            v-model="layerVisible"
            @change="handleLayerVisibleChange"
          >
            显示处方 WMS 图层
          </el-checkbox>
          <p v-if="wmsLayerName && !mapUnavailable" class="mt-2 break-all text-[11px] leading-relaxed text-[#7ea8c4]">
            主 WMS：{{ wmsLayerName }}
          </p>
          <p v-else-if="!mapUnavailable" class="mt-2 text-xs text-[#f0a8a8]">未找到 WMS 发布信息，将尝试本地瓦片渲染。</p>
        </section>

        <section v-if="activeLegendZones.length || activeLegendRamp" class="summary-section">
          <h4 class="summary-section__title">{{ activeLegendTitle }}</h4>
          <p class="mb-2 text-[11px] text-[#7ea8c4]">{{ activeLegendHint }}</p>

          <!-- 连续色带：色条 + 两端数值 -->
          <div v-if="activeLegendRamp" class="space-y-2">
            <div
              class="h-3 w-full overflow-hidden rounded-sm border border-white/15"
              :style="{ backgroundImage: activeLegendRamp.gradient }"
            />
            <div class="flex items-center justify-between gap-2 text-[11px] text-[#d8f0ff]">
              <span class="truncate">{{ activeLegendRamp.minLabel }}</span>
              <span class="truncate text-right">{{ activeLegendRamp.maxLabel }}</span>
            </div>
          </div>

          <!-- 离散分区：色块列表 -->
          <div v-else class="space-y-2">
            <div
              v-for="zone in activeLegendZones"
              :key="String(zone.id ?? zone.name ?? zone.label)"
              class="flex items-center gap-2 rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] px-2 py-1.5"
            >
              <span
                class="inline-block h-3.5 w-3.5 shrink-0 rounded-sm border border-white/20"
                :style="{ backgroundColor: zone.color || '#888' }"
              />
              <div class="min-w-0 flex-1">
                <div class="text-xs text-[#e6f7ff]">{{ zone.label || zone.name || zone.id }}</div>
                <div v-if="zone.percent != null" class="text-[11px] text-[#7ea8c4]">
                  占比 {{ Number(zone.percent).toFixed(1) }}%
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>

      <div
        v-show="showThematicTab && activeTab === 'views'"
        class="result-summary-scroll screen-panel-scroll min-h-0 flex-1 space-y-3 overflow-y-auto pr-1"
      >
        <p v-if="thematicLoading" class="text-[11px] text-[#7ea8c4]">正在加载专题图…</p>
        <div v-if="thematicItems.length" class="space-y-3">
          <div
            v-for="item in thematicItems"
            :key="item.key"
            class="overflow-hidden rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)]"
          >
            <div class="flex items-center justify-between gap-2 border-b border-[#2f627e]/50 px-2 py-1.5">
              <span class="min-w-0 truncate text-xs text-[#d8f0ff]">{{ item.title }}</span>
              <el-button
                link
                size="small"
                class="thematic-download-btn shrink-0"
                :disabled="!thematicUrls[item.key] || thematicDownloading[item.key]"
                :loading="thematicDownloading[item.key]"
                :title="`下载${item.title}`"
                @click.stop="downloadThematicImage(item)"
              >
                <el-icon :size="14"><Download /></el-icon>
              </el-button>
            </div>
            <div class="thematic-preview-wrap flex min-h-[220px] items-center justify-center p-2">
              <el-image
                v-if="thematicUrls[item.key]"
                :src="thematicUrls[item.key]"
                :alt="item.title"
                :preview-src-list="thematicPreviewSrcList"
                :initial-index="thematicPreviewIndex(item.key)"
                fit="contain"
                preview-teleported
                hide-on-click-modal
                class="thematic-preview-image"
              />
              <span v-else class="text-[11px] text-[#7ea8c4]">{{ thematicErrors[item.key] || '暂无预览' }}</span>
            </div>
          </div>
        </div>
        <el-empty
          v-else-if="!thematicLoading"
          class="summary-empty"
          :image-size="56"
          description="暂无专题图（完成分析后可在此查看）"
        />
      </div>

      <div
        v-show="showReportTab && activeTab === 'report'"
        class="pdf-preview-wrap min-h-0 flex flex-1 flex-col overflow-hidden"
      >        <div
          class="pdf-toolbar mb-2 flex shrink-0 items-center justify-between gap-2 rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] px-2 py-1.5"
        >
          <span class="text-xs text-[#9fc3dc]">分析报告 PDF</span>
          <div class="flex shrink-0 items-center gap-1">
            <el-button
              v-if="pdfUrl"
              link
              size="small"
              class="pdf-open-btn"
              @click="openPdfInNewTab"
            >
              新窗口打开
            </el-button>
            <el-button
              link
              size="small"
              class="pdf-open-btn"
              :loading="reportLoading"
              :disabled="!taskId"
              @click="emit('download-pdf')"
            >
              下载
            </el-button>
          </div>
        </div>
        <div v-if="pdfLoading" class="pdf-state flex flex-1 items-center justify-center text-sm text-[#9fc3dc]">
          <span>正在加载 PDF…</span>
        </div>
        <div
          v-else-if="pdfError"
          class="pdf-state flex flex-1 flex-col items-center justify-center gap-2 px-3 text-center"
        >
          <p class="text-sm text-[#f0a8a8]">{{ pdfError }}</p>
          <el-button size="small" class="field-action-btn" @click="loadPdfPreview">重试</el-button>
        </div>
        <iframe
          v-else-if="pdfUrl"
          :src="pdfUrl"
          type="application/pdf"
          class="pdf-frame min-h-0 w-full flex-1 rounded border border-[#2f627e]/50 bg-[#525659]"
          title="处方分析报告 PDF 预览"
        />
        <el-empty v-else class="pdf-state flex-1" :image-size="56" description="暂无 PDF 报告" />
      </div>

      <!-- 面板级导出：任意 Tab 可见，与图层勾选解耦 -->
      <div class="result-export-bar shrink-0 border-t border-[rgba(47,98,126,0.55)] pt-2.5 mt-2">
        <div class="mb-1.5 flex items-center justify-between gap-2">
          <span class="text-[12px] font-medium text-[#d8f0ff]">导出结果</span>
          <span class="truncate text-[10px] text-[#7ea8c4]">ZIP 整包 · TIF 主处方栅格</span>
        </div>
        <div class="flex flex-wrap gap-2">
          <el-button
            size="small"
            class="field-action-btn field-action-btn--success flex-1"
            :loading="downloading"
            :disabled="!taskId"
            @click="emit('download-zip')"
          >
            下载 ZIP
          </el-button>
          <el-button
            size="small"
            class="field-action-btn flex-1"
            :loading="downloading"
            :disabled="!taskId"
            @click="emit('download-tif')"
          >
            下载 TIF
          </el-button>
        </div>
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Close, Download } from '@element-plus/icons-vue'
import to from 'await-to-js'
import { ElMessage } from 'element-plus'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import { downloadBusiPrescriptionArtifact, downloadBusiPrescriptionPdf } from '@/api/business/prescription-task/busi-api'
import {
  getBasicSummaryRows,
  getCandidateSceneRows,
  getIndexStatCards,
  getLegendZones,
  getNitrogenStatisticsRows,
  getQualityTraceRows,
  getSceneMetadataRows,
  getStatisticsRows,
  getThematicItems,
  getZoneDistributionRows
} from '../utils/result-summary.util'
import { extractMapServices, extractWmsBounds, extractWmsLayerName } from '../utils/wms.util'
import type { PrescriptionArtifactManifest, PrescriptionInputPreview } from '@/api/business/prescription-task/types'
import type { LegendZone, SummaryRow, ThematicItem } from '../utils/result-summary.util'

const props = withDefaults(
  defineProps<{
    panelTitle?: string
    summary?: Record<string, unknown> | null
    manifest?: PrescriptionArtifactManifest | null
    /** 由各算法详情面板自行组装；传入（含空数组）则显示「基本参数」Tab */
    configParamRows?: SummaryRow[] | null
    taskName?: string
    taskId?: string | null
    executionMode?: string
    selectedSceneId?: string
    totalArea?: number
    fieldCount?: number
    downloading?: boolean
    reportLoading?: boolean
    layerVisible?: boolean
    placeholderTip?: string
    /** RGB 输入影像预览（元数据 + COG 转换状态 + 范围） */
    inputPreview?: PrescriptionInputPreview | null
    inputTileVisible?: boolean
    inputExtentVisible?: boolean
    /** 是否展示「专题图」Tab（卫星暂无专题产物时关闭） */
    showThematicTab?: boolean
    /** 是否展示「分析报告」Tab（卫星暂无 PDF 时关闭） */
    showReportTab?: boolean
  }>(),
  {
    panelTitle: '处方结果',
    configParamRows: undefined,
    inputPreview: null,
    inputTileVisible: true,
    inputExtentVisible: true,
    showThematicTab: true,
    showReportTab: true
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
  (e: 'update:layerVisible', value: boolean): void
  (e: 'layer-toggle', payload: { layerKind: string; visible: boolean }): void
  (e: 'toggle-input-layer', visible: boolean): void
  (e: 'toggle-input-extent', visible: boolean): void
}>()

const activeTab = ref<'config' | 'summary' | 'legend' | 'views' | 'report'>('summary')
const layerVisible = ref(props.layerVisible ?? true)
const layerVisibility = ref<Record<string, boolean>>({})
const activeLegendLayerKind = ref('prescription_map')
const thematicLoading = ref(false)
const thematicUrls = ref<Record<string, string>>({})
const thematicErrors = ref<Record<string, string>>({})
const thematicDownloading = ref<Record<string, boolean>>({})
const pdfUrl = ref('')
const pdfLoading = ref(false)
const pdfError = ref('')
const loadedPdfTaskId = ref<string | null>(null)
let pdfBlobUrl: string | null = null

const showConfigTab = computed(() => props.configParamRows != null)
const configParamRows = computed(() => props.configParamRows || [])

watch(
  showConfigTab,
  (show) => {
    if (show && activeTab.value === 'summary') {
      // 有配置 Tab 时默认落在基本参数
      activeTab.value = 'config'
    }
    if (!show && activeTab.value === 'config') {
      activeTab.value = 'summary'
    }
  },
  { immediate: true }
)

watch(
  () => [props.showThematicTab, props.showReportTab] as const,
  ([showThematic, showReport]) => {
    if ((!showThematic && activeTab.value === 'views') || (!showReport && activeTab.value === 'report')) {
      activeTab.value = showConfigTab.value ? 'config' : 'summary'
    }
  },
  { immediate: true }
)

watch(
  () => props.layerVisible,
  (value) => {
    if (value !== undefined) layerVisible.value = value
  }
)

const basicRows = computed(() =>
  getBasicSummaryRows(props.summary, {
    executionMode: props.executionMode,
    selectedSceneId: props.selectedSceneId,
    totalArea: props.totalArea,
    fieldCount: props.fieldCount
  })
)

const sceneRows = computed(() => {
  const rows = getSceneMetadataRows(props.summary)
  return rows.length ? rows : getCandidateSceneRows(props.summary)
})

const inputFileRows = computed<SummaryRow[]>(() => {
  const preview = props.inputPreview
  if (!preview?.inputFile) return []
  const rows: SummaryRow[] = []
  const file = preview.inputFile
  if (file.fileName) rows.push({ label: '文件名', value: file.fileName })
  if (file.fileSize != null) rows.push({ label: '文件大小', value: formatBytes(Number(file.fileSize)) })
  if (file.mimeType) rows.push({ label: '格式', value: file.mimeType })
  if (file.uploadedAt) rows.push({ label: '上传时间', value: formatDateTime(file.uploadedAt) })
  if (file.storageType) rows.push({ label: '存储', value: file.storageType === 'local' ? '服务端本地' : '对象存储' })
  const meta = preview.cogMeta
  if (meta) {
    if (meta.width != null && meta.height != null) rows.push({ label: '像素尺寸', value: `${meta.width} × ${meta.height}` })
    if (meta.crs) rows.push({ label: '坐标系', value: String(meta.crs) })
    if (meta.cogSize != null) rows.push({ label: 'COG 大小', value: formatBytes(Number(meta.cogSize)) })
  }
  if (meta?.bbox && meta.bbox.length >= 4) {
    rows.push({
      label: '空间范围',
      value: `[${meta.bbox[0]}, ${meta.bbox[1]}, ${meta.bbox[2]}, ${meta.bbox[3]}]`
    })
  }
  return rows
})

const cogStatusText = computed(() => {
  const s = props.inputPreview?.cogStatus
  if (s === 'running' || s === 'pending') {
    return `COG 转换中… ${props.inputPreview?.cogProgress ?? 0}%`
  }
  if (s === 'failed') {
    return `COG 转换失败：${props.inputPreview?.cogError || '请到运维页面重试'}`
  }
  if (s === 'success') {
    return '已生成 COG，可动态切片预览'
  }
  return '等待 COG 转换'
})

const cogReady = computed(() => props.inputPreview?.cogStatus === 'success')

function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

function formatDateTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const statisticsRows = computed(() => getStatisticsRows(props.summary))
const nitrogenRows = computed(() => getNitrogenStatisticsRows(props.summary))
const qualityRows = computed(() => getQualityTraceRows(props.summary))
const zoneRows = computed(() => getZoneDistributionRows(props.summary))
const indexCards = computed(() => getIndexStatCards(props.summary))
const legendZones = computed(() => getLegendZones(props.summary, props.manifest))
const mapServices = computed(() => extractMapServices(props.manifest))
const mapLifecycle = computed(() => {
  const raw = props.manifest?.mapLifecycle
  return raw && typeof raw === 'object' ? (raw as Record<string, unknown>) : null
})
const mapUnavailable = computed(() => mapLifecycle.value?.layerAvailable === false)
const mapUnavailableReason = computed(() => {
  const code = String(mapLifecycle.value?.reasonCode || mapLifecycle.value?.state || 'LAYER_MISSING')
  if (code === 'LOCAL_SOURCE_ARTIFACT_MISSING' || code === 'SOURCE_MISSING') return '本地源产物缺失，无法重建'
  if (code === 'NO_LAYER_REFERENCE') return '该任务未产生地图图层'
  if (code === 'REPUBLISH_FAILED' || code === 'PUBLISH_FAILED') return '地图发布失败'
  return 'GeoServer 图层缺失'
})
const thematicItems = computed(() => getThematicItems(props.summary, props.manifest))
const thematicPreviewSrcList = computed(() =>
  thematicItems.value.map((item) => thematicUrls.value[item.key]).filter((url): url is string => Boolean(url))
)
const thematicPreviewIndex = (key: string) => {
  const url = thematicUrls.value[key]
  if (!url) return 0
  const idx = thematicPreviewSrcList.value.indexOf(url)
  return idx >= 0 ? idx : 0
}
const wmsLayerName = computed(() => extractWmsLayerName(props.manifest))
const canLocate = computed(() =>
  Boolean(extractWmsBounds(props.manifest, props.summary, null))
)

const canLocateInput = computed(() => {
  const bbox = props.inputPreview?.cogMeta?.bbox
  return Boolean(bbox && bbox.length >= 4)
})

const zonesFromSnapshot = (snapshot?: Record<string, unknown> | null): LegendZone[] => {
  if (!snapshot || !Array.isArray(snapshot.zones)) return []
  return (snapshot.zones as LegendZone[]).map((z, idx) => ({
    id: z.id ?? idx + 1,
    name: z.name,
    label: z.label || z.name || `等级${idx + 1}`,
    color: z.color || '#888',
    percent: z.percent,
    rate: z.rate,
    unit: z.unit
  }))
}

const activeLegendSnapshot = computed(() => {
  const svc = mapServices.value.find((s) => s.layerKind === activeLegendLayerKind.value)
  return (svc?.legendSnapshot || null) as Record<string, unknown> | null
})

const activeLegendZones = computed(() => {
  // 处方图：走 getLegendZones（含 snapshot + summary 剂量兜底）
  if (activeLegendLayerKind.value === 'prescription_map') return legendZones.value
  const fromSnap = zonesFromSnapshot(activeLegendSnapshot.value)
  if (fromSnap.length) return fromSnap
  return []
})

const activeLegendRamp = computed(() => {
  const snap = activeLegendSnapshot.value
  if (!snap) return null
  const kind = String(snap.kind || '')
  const continuousKinds = new Set(['continuous_ramp', 'continuous', 'ramp'])
  const isContinuousLayer = [
    'thematic_nni',
    'thematic_pnc',
    'thematic_agb',
    'nitrogen_requirement'
  ].includes(activeLegendLayerKind.value)
  if (!continuousKinds.has(kind) && !isContinuousLayer) return null
  const zones = zonesFromSnapshot(snap)
  if (zones.length < 2) return null
  const colors = zones.map((z) => z.color || '#888')
  const gradient = `linear-gradient(90deg, ${colors.join(', ')})`
  const thresholds = (snap.thresholds || {}) as Record<string, unknown>
  const vmin = thresholds.vmin != null ? Number(thresholds.vmin) : NaN
  const vmax = thresholds.vmax != null ? Number(thresholds.vmax) : NaN
  // 色条两端优先用 vmin/vmax；区间文案留给列表场景
  const unitHint = (() => {
    const sample = String(zones[zones.length - 1]?.label || '')
    const m = sample.match(/\s(NNI|%|kg(?:\s*N)?\/ha)\s*$/i)
    return m ? m[1] : ''
  })()
  const fmt = (v: number) => {
    if (!Number.isFinite(v)) return ''
    const span = Math.abs(vmax - vmin)
    const step = span / Math.max(1, zones.length - 1)
    let d = 2
    if (step >= 10) d = 0
    else if (step >= 1) d = 1
    else if (step >= 0.1) d = 2
    else if (step >= 0.01) d = 3
    else if (step >= 0.001) d = 4
    else d = 5
    return unitHint ? `${v.toFixed(d)} ${unitHint}` : v.toFixed(d)
  }
  const minLabel = Number.isFinite(vmin) ? fmt(vmin) : String(zones[0]?.label || '')
  const maxLabel = Number.isFinite(vmax) ? fmt(vmax) : String(zones[zones.length - 1]?.label || '')
  return { gradient, minLabel, maxLabel, midLabel: '' }
})

const activeLegendTitle = computed(() => {
  const svc = mapServices.value.find((s) => s.layerKind === activeLegendLayerKind.value)
  return svc ? `${svc.title}图例` : '处方图例'
})

const activeLegendHint = computed(() => {
  if (activeLegendLayerKind.value === 'prescription_map') {
    return '色块对应分级施肥量（单位 kg/ha）'
  }
  if (activeLegendLayerKind.value === 'thematic_cluster') {
    return '色块对应聚类施肥分区（与处方分级一致）'
  }
  if (activeLegendRamp.value) {
    if (activeLegendLayerKind.value === 'thematic_nni') {
      return '色带对应 NNI 连续取值（低→高）'
    }
    if (activeLegendLayerKind.value === 'thematic_pnc') {
      return '色带对应植株含氮量连续取值（低→高）'
    }
    if (activeLegendLayerKind.value === 'thematic_agb') {
      return '色带对应地上部生物量连续取值（低→高）'
    }
    if (activeLegendLayerKind.value === 'nitrogen_requirement') {
      return '色带对应需氮量连续取值（低→高）'
    }
    return '色带对应连续栅格取值（低→高）'
  }
  return '色带对应连续栅格取值'
})

watch(
  mapServices,
  (services) => {
    const next: Record<string, boolean> = { ...layerVisibility.value }
    for (const svc of services) {
      if (next[svc.layerKind] === undefined) {
        next[svc.layerKind] =
          svc.layerKind === 'prescription_map' ? true : Boolean(svc.defaultVisible)
      }
    }
    layerVisibility.value = next
    if (
      services.length &&
      !services.some((s) => s.layerKind === activeLegendLayerKind.value)
    ) {
      activeLegendLayerKind.value = services[0].layerKind
    }
  },
  { immediate: true }
)

const hasSummaryContent = computed(
  () =>
    basicRows.value.length ||
    sceneRows.value.length ||
    statisticsRows.value.length ||
    nitrogenRows.value.length ||
    zoneRows.value.length ||
    indexCards.value.length ||
    qualityRows.value.length
)

const revokeThematicUrls = () => {
  Object.values(thematicUrls.value).forEach((url) => {
    try {
      URL.revokeObjectURL(url)
    } catch {
      /* ignore */
    }
  })
  thematicUrls.value = {}
  thematicErrors.value = {}
  thematicDownloading.value = {}
}

const triggerBlobDownload = (blob: Blob, filename: string) => {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.rel = 'noopener'
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000)
}

const downloadThematicImage = async (item: ThematicItem) => {
  const taskId = props.taskId
  if (!taskId) {
    ElMessage.warning('任务 ID 无效')
    return
  }
  if (thematicDownloading.value[item.key]) return
  thematicDownloading.value = { ...thematicDownloading.value, [item.key]: true }
  try {
    const cachedUrl = thematicUrls.value[item.key]
    if (cachedUrl) {
      const resp = await fetch(cachedUrl)
      const blob = await resp.blob()
      triggerBlobDownload(blob, item.artifactName)
      return
    }
    const [err, blob] = await to(downloadBusiPrescriptionArtifact(taskId, item.artifactName))
    if (err || !blob) {
      ElMessage.error('专题图下载失败')
      return
    }
    triggerBlobDownload(blob, item.artifactName)
  } catch {
    ElMessage.error('专题图下载失败')
  } finally {
    thematicDownloading.value = { ...thematicDownloading.value, [item.key]: false }
  }
}

const loadThematicPreviews = async () => {
  const taskId = props.taskId
  const items = thematicItems.value
  if (!taskId || !items.length) {
    revokeThematicUrls()
    return
  }
  thematicLoading.value = true
  revokeThematicUrls()
  const nextUrls: Record<string, string> = {}
  const nextErrors: Record<string, string> = {}
  await Promise.all(
    items.map(async (item) => {
      const [err, blob] = await to(downloadBusiPrescriptionArtifact(taskId, item.artifactName))
      if (err || !blob) {
        nextErrors[item.key] = '加载失败'
        return
      }
      nextUrls[item.key] = URL.createObjectURL(blob)
    })
  )
  thematicUrls.value = nextUrls
  thematicErrors.value = nextErrors
  thematicLoading.value = false
}

watch(
  () => [activeTab.value, props.taskId, props.showThematicTab, thematicItems.value.map((i) => i.artifactName).join('|')] as const,
  ([tab, , showThematic]) => {
    if (tab === 'views' && showThematic) {
      void loadThematicPreviews()
    }
  },
  { immediate: true }
)

const revokePdfBlob = () => {
  if (pdfBlobUrl) {
    URL.revokeObjectURL(pdfBlobUrl)
    pdfBlobUrl = null
  }
}

const resetPdfState = () => {
  revokePdfBlob()
  pdfUrl.value = ''
  pdfError.value = ''
  pdfLoading.value = false
  loadedPdfTaskId.value = null
}

const loadPdfPreview = async () => {
  const id = props.taskId
  if (!id) {
    pdfError.value = '任务 ID 无效'
    return
  }
  if (pdfLoading.value) return
  pdfLoading.value = true
  pdfError.value = ''
  const [err, blob] = await to(downloadBusiPrescriptionPdf(id))
  pdfLoading.value = false
  if (err || !blob) {
    pdfError.value = 'PDF 加载失败，请确认分析已完成'
    return
  }
  try {
    if (!(blob as Blob).size) {
      pdfError.value = 'PDF 内容为空'
      return
    }
    revokePdfBlob()
    pdfBlobUrl = URL.createObjectURL(blob as Blob)
    pdfUrl.value = pdfBlobUrl
    loadedPdfTaskId.value = id
    pdfError.value = ''
  } catch {
    pdfError.value = 'PDF 预览解析失败'
  }
}

const handleTabChange = (name: string | number) => {
  if (name === 'report' && props.showReportTab && props.taskId && loadedPdfTaskId.value !== props.taskId) {
    void loadPdfPreview()
  }
}

const openPdfInNewTab = () => {
  if (pdfUrl.value) window.open(pdfUrl.value, '_blank', 'noopener,noreferrer')
}

watch(
  () => props.taskId,
  (id, prev) => {
    if (id !== prev) resetPdfState()
    if (props.showReportTab && activeTab.value === 'report' && id) void loadPdfPreview()
  }
)

onBeforeUnmount(() => {
  revokeThematicUrls()
  revokePdfBlob()
})

const handleLayerVisibleChange = (value: boolean) => {
  emit('update:layerVisible', value)
}

const handleMapServiceToggle = (layerKind: string, visible: boolean) => {
  layerVisibility.value = { ...layerVisibility.value, [layerKind]: visible }
  if (visible) {
    activeLegendLayerKind.value = layerKind
  }
  if (layerKind === 'prescription_map') {
    layerVisible.value = visible
    emit('update:layerVisible', visible)
  }
  emit('layer-toggle', { layerKind, visible })
}
</script>

<style scoped lang="scss">
@import '../styles/screen-panel.scss';

.panel-icon-btn {
  --el-button-bg-color: rgba(20, 46, 63, 0.6);
  --el-button-border-color: rgba(38, 85, 111, 0.5);
  --el-button-hover-bg-color: rgba(35, 74, 98, 0.8);
  --el-button-hover-border-color: rgba(124, 197, 235, 0.92);
  --el-button-hover-text-color: #eaf7ff;
  border-color: rgba(38, 85, 111, 0.5);
  background: rgba(20, 46, 63, 0.6);
  color: #9fc3dc;
  transition: color 0.2s ease, border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;

  &:hover,
  &:focus-visible {
    color: #eaf7ff;
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.8);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
  }
}

.result-tabs {
  :deep(.el-tabs__header) {
    margin-bottom: 8px;
  }

  :deep(.el-tabs__item) {
    color: #9fc3dc;
    font-size: 13px;
    padding: 0 10px;
  }

  :deep(.el-tabs__item.is-active) {
    color: #d8f0ff;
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
}

.result-summary-scroll {
  padding-right: 2px;
}

.thematic-preview-wrap {
  background: rgba(8, 22, 34, 0.45);
}

.thematic-download-btn {
  color: #9fc3dc !important;
  padding: 0 2px !important;
  height: auto !important;
  min-height: 0 !important;

  &:hover,
  &:focus {
    color: #e6f7ff !important;
  }

  &.is-disabled {
    color: #5a7a90 !important;
  }
}

.thematic-preview-image {
  width: 100%;
  min-height: 240px;
  max-height: 420px;
  cursor: zoom-in;

  :deep(.el-image__inner) {
    width: 100%;
    max-height: 420px;
    object-fit: contain;
  }

  :deep(.el-image__error),
  :deep(.el-image__placeholder) {
    min-height: 240px;
    background: transparent;
    color: #7ea8c4;
    font-size: 11px;
  }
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

.summary-empty {
  padding: 24px 0;
}

@media (max-width: 600px) {
  .result-summary-scroll {
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .panel-title {
    overflow-wrap: anywhere;
  }

  .summary-row__value {
    min-width: 0;
  }
}
</style>
