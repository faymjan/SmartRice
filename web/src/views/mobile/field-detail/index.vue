<template>
  <div class="mobile-field-detail min-h-screen bg-[#0a1630] text-white overflow-y-auto">
    <div v-if="loading" class="state-panel">加载中…</div>
    <div v-else-if="errorText" class="state-panel">
      <p>{{ errorText }}</p>
      <button type="button" class="retry-btn" @click="loadDetail">重新加载</button>
    </div>

    <div v-else-if="detail" class="field-single-component p-4 pb-8 sm:p-6">
      <!-- 标题区域（对标旧版 detail.vue） -->
      <header class="detail-top mb-6 flex items-center justify-between">
        <h2 class="detail-title">{{ detail.name || `地块${detail.id}号` }}</h2>
        <div class="detail-code text-sm text-[#6b8cff]">ID:{{ displayCode }}</div>
      </header>

      <!-- 生长阶段指示器 -->
      <section v-if="growthStageLabels.length" class="stage-row mb-6 flex gap-3">
        <div
          v-for="(stage, index) in growthStageLabels"
          :key="`${stage}-${index}`"
          class="stage-item"
          :class="{ active: currentStageIndex === index }"
        >
          {{ stage }}
        </div>
      </section>
      <div v-else class="empty-hint mb-6 rounded-lg border border-[#2f627e]/70 bg-[#182a4d] p-4 text-sm text-[#9fc3dc]">
        暂无已发布的生育期档案
      </div>

      <!-- 性状信息：没有公开档案时不展示空卡片。 -->
      <section v-if="hasProfileTrait" class="info-card mb-3">
        <header class="card-header">
          <span class="card-title">性状信息</span>
          <span v-if="!hasProfileTrait" class="data-state-tag">暂无档案</span>
        </header>
        <hr class="card-divider" />
        <main class="trait-grid mb-3">
          <div class="metric-cell">
            <span class="metric-label">光谱指数</span>
            <span class="metric-value">{{ traitInformation.spectralIndex }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">LNA</span>
            <span class="metric-value">{{ traitInformation.lna }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">LAI</span>
            <span class="metric-value">{{ traitInformation.lai }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">叶龄</span>
            <span class="metric-value">{{ traitInformation.leafAge }}</span>
          </div>
        </main>
        <footer>
          <el-image
            v-if="traitImageUrl"
            class="trait-image"
            :src="traitImageUrl"
            fit="cover"
          />
          <div v-else class="trait-image-placeholder">
            <span>暂无性状影像</span>
          </div>
        </footer>
      </section>

      <!-- 农艺措施：没有公开档案时不展示空卡片。 -->
      <section v-if="hasProfileAgronomy" class="info-card mb-3">
        <header class="card-header">
          <span class="card-title">农艺措施</span>
          <span v-if="!hasProfileAgronomy" class="data-state-tag">暂无档案</span>
        </header>
        <hr class="card-divider" />
        <main class="agronomy-desc text-xs leading-relaxed text-[#c8d8f0]">
          {{ agronomicMeasures.description }}
        </main>
      </section>

      <!-- 处方信息：没有公开档案时不展示空卡片。 -->
      <section v-if="hasProfilePrescription" class="info-card mb-3">
        <header class="card-header">
          <span class="card-title">处方信息</span>
          <span v-if="!hasProfilePrescription" class="data-state-tag">暂无档案</span>
        </header>
        <hr class="card-divider" />
        <main class="prescription-grid mb-2">
          <div class="metric-cell">
            <span class="metric-label">施氮量</span>
            <span class="metric-value">{{ prescribingInformation.nitrogen ?? '--' }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">喷药量</span>
            <span class="metric-value">{{ prescribingInformation.medicine ?? '--' }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">灌溉量</span>
            <span class="metric-value">{{ prescribingInformation.irrigation ?? '--' }}</span>
          </div>
        </main>
      </section>

      <!-- 田间作业只对已登录用户展示；匿名扫码页不出现登录提示。 -->
      <section v-if="canViewOperations" class="info-card mb-3">
        <header class="card-header">
          <span class="card-title">田间作业</span>
          <span class="data-state-tag">本地业务记录</span>
        </header>
        <hr class="card-divider" />
        <div v-if="operationsLoading" class="empty-hint">作业记录加载中…</div>
        <div v-else-if="operationsError" class="empty-hint">{{ operationsError }}</div>
        <div v-else-if="!operations.length" class="empty-hint">该地块暂无田间作业记录</div>
        <div v-else class="operation-list">
          <article v-for="operation in operations" :key="String(operation.id)" class="operation-item">
            <div class="operation-title-row">
              <strong>{{ operation.title || operation.activityType || '田间作业' }}</strong>
              <span>{{ formatOperationDate(operation.activityDate) }}</span>
            </div>
            <p>{{ operation.description || '无补充说明' }}</p>
            <div class="operation-meta">
              <span>类型：{{ operation.activityType || '--' }}</span>
              <span>执行人：{{ operation.executor || '--' }}</span>
              <span>来源：{{ operation.source || '--' }}</span>
            </div>
          </article>
        </div>
      </section>

      <!-- 土壤信息（真实 API，与弹窗一致） -->
      <section class="info-card mb-3">
        <header class="card-header">
          <span class="card-title">土壤信息</span>
        </header>
        <hr class="card-divider" />

        <div v-if="nutrientOptions.length" class="mb-3">
          <label class="mb-1 block text-xs text-[#9fc3dc]">采样点</label>
          <el-select
            v-model="selectedNutrientId"
            size="small"
            class="w-full nutrient-select"
            placeholder="请选择采样点"
            :options="nutrientOptions"
            :props="{ value: 'value', label: 'label' }"
          />
        </div>

        <div v-if="showNutrientEmpty" class="empty-hint text-sm text-[#9fc3dc]">
          该田块暂无已绑定土壤采样点
        </div>
        <main v-else class="soil-grid mb-2">
          <div v-if="selectedNutrient?.primarySample" class="metric-cell" data-testid="primary-soil-provenance">
            <span class="metric-label">样本来源</span>
            <span class="metric-value">{{ selectedNutrient.assignmentType === 'IN_FIELD_MEASURED' ? '田块内实测' : '真实样本再分配' }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">全氮含量</span>
            <span class="metric-value">{{ formatValue(selectedNutrient?.totalNGKg, 'g/kg') }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">速效磷含量</span>
            <span class="metric-value">{{ formatValue(selectedNutrient?.availablePMgKg, 'mg/kg') }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">速效钾含量</span>
            <span class="metric-value">{{ formatValue(selectedNutrient?.availableKMgKg, 'mg/kg') }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">有机质含量</span>
            <span class="metric-value">{{ formatValue(selectedNutrient?.organicMatterGKg, 'g/kg') }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">PH</span>
            <span class="metric-value">{{ formatValue(selectedNutrient?.ph) }}</span>
          </div>
        </main>
      </section>

      <!-- 历史分析 -->
      <section class="info-card mb-3">
        <header class="card-header">
          <span class="card-title">历史分析</span>
          <span class="data-state-tag">{{ historyStateLabel }}</span>
        </header>
        <hr class="card-divider" />
        <div class="history-btn-row mb-3 flex flex-wrap gap-2">
          <button
            v-for="btn in historyBtnList"
            :key="btn.id"
            type="button"
            class="history-btn"
            :class="{ active: activeHistoryBtnId === btn.id }"
            @click="handleHistoryBtnClick(btn)"
          >
            {{ btn.name }}
          </button>
        </div>
        <main>
          <div v-if="historyLoading" class="history-state">指标历史加载中…</div>
          <div v-else-if="historyError" class="history-state">{{ historyError }}</div>
          <div v-else-if="!hasProfileHistory" class="history-state">该指标暂无历史观测数据</div>
          <div v-show="hasProfileHistory" ref="chartContainerRef" class="chart-container" />
          <p v-if="historyProvenance" class="history-provenance">{{ historyProvenance }}</p>
        </main>
      </section>

      <!-- 页脚元数据 -->
      <section class="footer-meta mt-4 grid grid-cols-3 gap-3 rounded-lg border border-[#2f627e]/70 bg-[#182a4d] p-3 text-center">
        <div>
          <span class="meta-label">面积(亩)</span>
          <span class="meta-value text-[#45d8ff]">{{ detail.areaMu || '--' }}</span>
        </div>
        <div>
          <span class="meta-label">作物</span>
          <span class="meta-value text-[#9df58d]">{{ detail.cropTypeLabel || '--' }}</span>
        </div>
        <div>
          <span class="meta-label">经纬度</span>
          <span class="meta-value text-xs text-[#9fc3dc]">{{ lngLatText }}</span>
        </div>
      </section>

      <p class="footer-tip mt-5 text-center text-xs text-[#7ea8c4]">扫码查看田块公开信息 · 智慧水稻云平台</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { fieldDisplayNumber } from '@/utils/field-display'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import to from 'await-to-js'
import * as echarts from 'echarts'
import type { EChartsType } from 'echarts'
import { getPublicScreenFieldDetail, getPublicScreenFieldHistory, getScreenFieldOperations } from '@/api/business/screen'
import { getToken } from '@/utils/auth'
import type {
  FieldMetricHistoryPoint,
  ScreenFieldDetail,
  ScreenFieldOperation,
  ScreenSoilNutrient
} from '@/api/business/screen/types'

const historyBtnList = [
  { id: 1, name: '叶龄', metric: 'leaf_age' },
  { id: 2, name: 'LAI', metric: 'lai' },
  { id: 3, name: 'LNI', metric: 'lni' },
  { id: 4, name: '光谱指数', metric: 'spectral_index' }
]

const route = useRoute()
const loading = ref(false)
const errorText = ref('')
const detail = ref<ScreenFieldDetail | null>(null)
const selectedNutrientId = ref<string | null>(null)
const activeHistoryBtnId = ref(1)
const hasProfileHistory = ref(false)
const historyLoading = ref(false)
const historyError = ref('')
const historyPoints = ref<FieldMetricHistoryPoint[]>([])
const operationsLoading = ref(false)
const operationsError = ref('')
const operations = ref<ScreenFieldOperation[]>([])
const canViewOperations = computed(() => Boolean(getToken()))
const chartContainerRef = ref<HTMLElement | null>(null)
let chartInstance: EChartsType | undefined

const fieldId = computed(() => {
  const raw = route.query.fieldId
  const id = Array.isArray(raw) ? raw[0] : raw
  return id ? String(id) : null
})

const displayCode = computed(() => fieldDisplayNumber(detail.value))

const hasProfileGrowthStages = computed(() => (detail.value?.growthStages?.length ?? 0) > 0)
const growthStageLabels = computed(() => {
  const stages = detail.value?.growthStages
  if (stages?.length) {
    return stages.map((item) => item.label || item.code || '--')
  }
  return []
})
const currentStageIndex = computed(() => {
  if (hasProfileGrowthStages.value && detail.value?.currentGrowthStageIndex != null) {
    return detail.value.currentGrowthStageIndex
  }
  return -1
})

const hasProfileTrait = computed(() => Boolean(detail.value?.traitSummary))
const traitInformation = computed(() => {
  const trait = detail.value?.traitSummary
  if (trait) {
    return {
      spectralIndex: trait.spectralIndex ?? '--',
      lna: trait.lna ?? '--',
      lai: trait.lai ?? '--',
      leafAge: trait.leafAge ?? '--'
    }
  }
  return { spectralIndex: '--', lna: '--', lai: '--', leafAge: '--' }
})
const traitImageUrl = computed(() => detail.value?.traitSummary?.imageUrl || '')

const hasProfileAgronomy = computed(() => Boolean(detail.value?.agronomySummary?.description))
const agronomicMeasures = computed(() => ({
  description: detail.value?.agronomySummary?.description || '暂无农艺措施档案'
}))

const hasProfilePrescription = computed(() => Boolean(detail.value?.prescriptionSummary))
const prescribingInformation = computed(() => {
  const rx = detail.value?.prescriptionSummary
  if (rx) {
    return {
      nitrogen: rx.nitrogenKg ?? '--',
      medicine: rx.medicineL ?? '--',
      irrigation: rx.irrigationMm ?? '--'
    }
  }
  return { nitrogen: '--', medicine: '--', irrigation: '--' }
})

const historyStateLabel = computed(() => {
  if (historyLoading.value) return '加载中'
  if (historyError.value) return '加载失败'
  return hasProfileHistory.value ? '真实观测' : '暂无数据'
})

const historyProvenance = computed(() => {
  const first = historyPoints.value[0]
  if (!first || !hasProfileHistory.value) return ''
  const unit = first.unit || '未标注单位'
  const source = first.source || '未标注来源'
  const sourceRef = first.sourceRefId ? ` · 来源引用 ${first.sourceRefId}` : ''
  return `单位：${unit} · 数据来源：${source}${sourceRef}`
})

const nutrientList = computed<ScreenSoilNutrient[]>(() => {
  const list = detail.value?.nutrientList
  return Array.isArray(list) ? list : []
})

const nutrientOptions = computed(() =>
  nutrientList.value.map((item, index) => ({
    value: item.id ?? String(item.rawNo ?? index + 1),
    label: item.rawNo != null ? `点位${item.rawNo}` : `点位${index + 1}`
  }))
)

const selectedNutrient = computed(() => {
  const id = selectedNutrientId.value
  if (id == null) return nutrientList.value[0] ?? null
  return nutrientList.value.find((item) => item.id === id) ?? nutrientList.value[0] ?? null
})

const showNutrientEmpty = computed(() => nutrientList.value.length === 0)

const lngLatText = computed(() => {
  const nutrient = selectedNutrient.value
  const lng = Number(nutrient?.longitude ?? detail.value?.repLongitude)
  const lat = Number(nutrient?.latitude ?? detail.value?.repLatitude)
  if (Number.isFinite(lng) && Number.isFinite(lat)) {
    return `${lng.toFixed(5)}/${lat.toFixed(5)}`
  }
  return '--/--'
})

const formatValue = (value: unknown, unit = '') => {
  const num = Number(value)
  if (!Number.isFinite(num)) return '--'
  return unit ? `${num}${unit}` : String(num)
}

const formatOperationDate = (value?: string) => value ? String(value).slice(0, 10) : '--'

const formatChartDate = (dateStr?: string) => {
  if (!dateStr) return ''
  const parts = dateStr.split('-')
  if (parts.length >= 3) {
    return `${parts[1]}-${parts[2]}`
  }
  return dateStr
}

const getLineChartOption = (xdata: string[], ydata: number[]) => ({
  backgroundColor: '#182a4d',
  color: ['#6b8cff'],
  grid: { left: 36, right: 16, top: 24, bottom: 28 },
  xAxis: {
    type: 'category',
    data: xdata,
    axisLabel: {
      show: true,
      color: '#fff',
      fontSize: 10
    },
    axisTick: { show: false }
  },
  yAxis: {
    type: 'value',
    axisLabel: {
      show: true,
      color: '#fff'
    },
    axisTick: { show: false },
    axisLine: { show: false },
    splitLine: {
      show: true,
      lineStyle: { color: 'rgba(61, 60, 60, 0.64)' }
    }
  },
  series: [
    {
      type: 'line',
      smooth: true,
      symbol: 'circle',
      symbolSize: 9,
      itemStyle: {
        borderWidth: 1,
        borderColor: '#fff',
        color: '#0075fe'
      },
      data: ydata,
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(107, 140, 255, 0.6)' },
          { offset: 1, color: 'rgba(107, 140, 255, 0)' }
        ])
      },
      label: {
        show: true,
        position: 'top',
        color: '#d8e6ff',
        fontSize: 11
      }
    }
  ]
})

const renderChart = (xdata: string[], ydata: number[]) => {
  if (!chartContainerRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartContainerRef.value)
  }
  chartInstance.setOption(getLineChartOption(xdata, ydata))
}

const loadHistoryChart = async () => {
  if (!fieldId.value) return
  historyLoading.value = true
  historyError.value = ''
  historyPoints.value = []
  hasProfileHistory.value = false
  const btn = historyBtnList.find((item) => item.id === activeHistoryBtnId.value) ?? historyBtnList[0]
  const [err, res] = await to(
    getPublicScreenFieldHistory(fieldId.value, { metric: btn.metric })
  )
  if (!err && res && String(res.code) === '200' && Array.isArray(res.data) && res.data.length) {
    historyLoading.value = false
    historyPoints.value = res.data
    hasProfileHistory.value = true
    await nextTick()
    renderChart(
      res.data.map((item) => formatChartDate(item.date)),
      res.data.map((item) => Number(item.value))
    )
    return
  }
  historyLoading.value = false
  if (err || !res || String(res.code) !== '200') {
    historyError.value = res?.msg || '指标历史加载失败'
  }
  chartInstance?.clear()
}

const initChart = async () => {
  if (!chartContainerRef.value) return
  chartInstance?.dispose()
  chartInstance = undefined
  await loadHistoryChart()
}

const handleHistoryBtnClick = async (btn: { id: number; name: string; metric: string }) => {
  activeHistoryBtnId.value = btn.id
  await loadHistoryChart()
}

const handleResize = () => {
  chartInstance?.resize()
}

const loadDetail = async () => {
  if (!fieldId.value) {
    errorText.value = '缺少地块参数 fieldId'
    detail.value = null
    return
  }
  loading.value = true
  errorText.value = ''
  const [err, res] = await to(
    getPublicScreenFieldDetail(fieldId.value, { withNutrient: true, withGeom: false })
  )
  loading.value = false
  if (err || !res || String(res.code) !== '200') {
    errorText.value = res?.msg || '地块详情加载失败'
    detail.value = null
    return
  }
  if (!res.data) {
    errorText.value = '地块不存在或已删除'
    detail.value = null
    return
  }
  detail.value = res.data
  await loadOperations()
}

const loadOperations = async () => {
  if (!fieldId.value) return
  if (!getToken()) {
    operationsLoading.value = false
    operationsError.value = '登录后查看田间作业记录'
    operations.value = []
    return
  }
  operationsLoading.value = true
  operationsError.value = ''
  operations.value = []
  const [err, res] = await to(getScreenFieldOperations(fieldId.value))
  operationsLoading.value = false
  if (err || !res || String(res.code) !== '200') {
    operationsError.value = res?.msg || '请登录后查看田间作业记录'
    return
  }
  operations.value = Array.isArray(res.data) ? res.data : []
}

watch(
  nutrientList,
  (list) => {
    if (!list.length) {
      selectedNutrientId.value = null
      return
    }
    const exists = list.some((item) => item.id === selectedNutrientId.value)
    if (!exists) {
      selectedNutrientId.value = list[0].id ?? null
    }
  },
  { immediate: true }
)

watch(
  () => detail.value,
  async (val) => {
    if (!val) return
    await nextTick()
    await initChart()
  }
)

onMounted(() => {
  void loadDetail()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance?.dispose()
  chartInstance = undefined
})
</script>

<style scoped lang="scss">
.mobile-field-detail {
  width: 100%;
  max-width: 100%;
  min-width: 0;
  min-height: 100vh;
  overflow-x: hidden;
  overflow-y: auto;
  font-family: 'Helvetica Neue', 'Microsoft YaHei', Arial, sans-serif;
}

.field-single-component {
  width: 100%;
  max-width: 720px;
  min-width: 0;
  margin: 0 auto;
}

.state-panel {
  display: flex;
  min-height: 100vh;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: #9fc3dc;
}

.retry-btn {
  border-radius: 6px;
  border: 1px solid rgba(111, 201, 255, 0.45);
  background: rgba(24, 42, 77, 0.9);
  padding: 6px 14px;
  color: #d8f0ff;
}

.detail-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 20px;
  font-weight: 700;
  color: #e8f4ff;
}

.detail-code {
  min-width: 0;
  margin-left: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.info-card {
  width: 100%;
  min-width: 0;
  background: #182a4d;
  padding: 16px;
  border-radius: 8px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.card-title {
  font-size: 18px;
  font-weight: 700;
  color: #6b8cff;
}

.data-state-tag {
  font-size: 11px;
  color: #8ea8d8;
  border: 1px solid rgba(107, 140, 255, 0.35);
  border-radius: 4px;
  padding: 1px 6px;
}

.operation-list {
  display: grid;
  gap: 10px;
}

.operation-item {
  border: 1px solid rgba(107, 140, 255, 0.28);
  border-radius: 6px;
  padding: 10px;
  color: #c8d8f0;
  font-size: 12px;
}

.operation-title-row,
.operation-meta {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.operation-title-row > *,
.operation-meta > * {
  min-width: 0;
  overflow-wrap: anywhere;
}

.operation-title-row strong {
  color: #e8f4ff;
}

.operation-item p {
  margin: 8px 0;
}

.operation-meta {
  flex-wrap: wrap;
  color: #9fc3dc;
}

.history-state {
  display: flex;
  min-height: 180px;
  align-items: center;
  justify-content: center;
  color: #9fc3dc;
}

.history-provenance {
  margin-top: 8px;
  color: #7ea8c4;
  font-size: 11px;
}

.card-divider {
  border: none;
  border-top: 1px solid #2d4a7d;
  margin: 0 0 12px;
}

.stage-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  min-width: 0;
}

.stage-item {
  min-width: 0;
  overflow: hidden;
  flex: 1;
  padding: 8px 4px;
  text-align: center;
  background: #182a4d;
  border-radius: 4px;
  font-size: 12px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #c8d8f0;
  transition: all 0.3s;

  &:hover {
    box-shadow: 0 2px 8px rgba(74, 144, 226, 0.3);
    background: #2d4a7d;
  }

  &.active {
    background: #2d4a7d;
    box-shadow: 0 2px 8px rgba(74, 144, 226, 0.3);
    color: #fff;
  }
}

.trait-grid,
.prescription-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.soil-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.metric-cell {
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  text-align: center;
}

.metric-label {
  max-width: 100%;
  overflow-wrap: anywhere;
  font-size: 12px;
  color: #9fc3dc;
}

.metric-value {
  max-width: 100%;
  overflow-wrap: anywhere;
  word-break: break-word;
  font-size: 13px;
  font-weight: 600;
  color: #6b8cff;
}

.trait-image,
.trait-image-placeholder {
  width: 100%;
  min-height: 140px;
  border-radius: 6px;
}

.trait-image-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px dashed rgba(107, 140, 255, 0.45);
  background: linear-gradient(135deg, rgba(24, 42, 77, 0.9), rgba(45, 74, 125, 0.55));
  color: #8ea8d8;
  font-size: 13px;
}

.agronomy-desc {
  text-indent: 2em;
}

.history-btn {
  border: 1px solid rgba(107, 140, 255, 0.35);
  border-radius: 4px;
  background: transparent;
  color: #c8d8f0;
  font-size: 12px;
  padding: 4px 10px;
  cursor: pointer;
  transition: all 0.2s ease;

  &.active {
    background: #0155b9;
    color: #fff;
    border-color: rgba(255, 255, 255, 0.65);
  }
}

.chart-container {
  width: 100%;
  height: 300px;
  background: #182a4d;
  border-radius: 8px;
}

.meta-label {
  overflow-wrap: anywhere;
  display: block;
  font-size: 12px;
  color: #9fc3dc;
}

.meta-value {
  overflow-wrap: anywhere;
  word-break: break-word;
  display: block;
  margin-top: 4px;
  font-weight: 600;
}

.nutrient-select {
  :deep(.el-select__wrapper) {
    background: rgba(10, 34, 49, 0.92);
    box-shadow: inset 0 0 0 1px rgba(77, 214, 255, 0.35);
  }

  :deep(.el-select__selected-item),
  :deep(.el-select__placeholder) {
    color: #d5efff;
    font-size: 12px;
  }
}

@media (max-width: 380px) {
  .field-single-component {
    padding: 12px !important;
  }

  .stage-row {
    gap: 6px;
  }

  .stage-item {
    font-size: 11px;
    padding: 7px 3px;
  }

  .trait-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .prescription-grid,
  .soil-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
