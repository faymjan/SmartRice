<template>
  <ScreenSidePanelShell
    container-class="field-panel rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.82)] flex flex-col"
    header-class="px-3 py-2" content-class="flex min-h-0 flex-1 flex-col gap-2 px-2 pb-2">
    <template #header>
      <div class="flex items-center justify-between ">
        <div class="flex min-w-0 items-center gap-2">
          <div class="panel-title flex items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
            <el-icon :size="16">
              <Grid />
            </el-icon>
            <span>田块信息</span>
          </div>
          <el-tooltip content="新增田块" placement="bottom" :teleported="false">
            <el-button
              circle
              size="small"
              class="panel-icon-btn"
              :icon="Plus"
              @click="handleAddFieldClick"
            />
          </el-tooltip>
        </div>
        <div class="flex items-center gap-2">
          <el-tooltip content="清除行高亮" placement="bottom" :teleported="false">
            <el-button
              circle
              size="small"
              class="panel-icon-btn panel-icon-btn--clear"
              :icon="CircleClose"
              @click="handleClearRowHighlight"
            />
          </el-tooltip>
          <el-tooltip
            :content="isFieldPanelVisible ? '隐藏田块' : '显示田块'"
            placement="bottom"
            :teleported="false"
          >
            <el-button
              circle
              size="small"
              class="panel-icon-btn"
              :icon="isFieldPanelVisible ? Hide : View"
              @click="handleToggleFieldPanelVisible"
            />
          </el-tooltip>
        </div>
      </div>
    </template>

    <template #content>
      <div class="flex min-h-0 flex-1 flex-col gap-2">
      <div
        class="table-action-bar flex items-center gap-2 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.9)] px-2 py-1">
        <el-input v-model="pageQuery.name" type="text" size="small" clearable word-limit-position="inside"
          :prefix-icon="Search" placeholder="查找范围：地块编号、地块名称、种植类型" class="table-filter-input flex-1"
          @keydown.enter="handleSearch" @clear="handleReset" />
        <div class="flex items-center gap-2">
          <el-button size="small" class="field-action-btn field-action-btn--primary" @click="handleSearch">
            查找
          </el-button>
          <el-button size="small" class="field-action-btn" @click="handleReset">清空</el-button>
        </div>
      </div>

      <div class="field-list-wrap relative flex min-h-0 flex-1 flex-col gap-1">
        <div v-if="listLoading"
          class="field-list-loading pointer-events-none absolute inset-0 z-[1] flex items-center justify-center rounded border border-[#26556f]/40 bg-[rgba(8,22,36,0.45)] text-xs text-[#9fc3dc]">
          加载中…
        </div>
        <CommonGridList
          ref="fieldGridListRef"
          :columns="gridColumns"
          :rows="displayRows"
          :start-index="listStartIndex"
          :grid-template="gridTemplate"
          :highlight-current-row="isFieldPanelVisible"
          :empty-text="listLoading ? '加载中…' : '暂无田块数据'"
          :row-key="resolveRowKey"
          :item-size="42"
          :row-disabled="isFieldRowSpatialIssue"
          disabled-row-title="空间信息待完善，暂不可在地图定位"
          @highlight-change="handleCommonGridListHighlightChange"
          @disabled-row-click="handleSpatialIssueRowClick"
        />
        <div
          class="pagination-wrap mt-2 flex shrink-0 items-center justify-between rounded border border-[#26556f]/65 bg-[rgba(11,27,40,0.9)] px-2 py-1.5 text-xs text-[#a9c8de]">
          <el-pagination size="small" :background="false" :pager-count="5" layout="prev, pager, next, ->, jumper, total"
            :total="total" v-model:page-size="pageQuery.pageSize" v-model:current-page="pageQuery.pageNum"
            :page-sizes="[10, 15, 20, 30, 50]" @current-change="getSoilFieldPageData"
            @size-change="handlePageSizeChange" />
        </div>
      </div>
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { fieldDisplayNumber } from '@/utils/field-display'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { CircleClose, Grid, Hide, Plus, Search, View } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import CommonGridList from './CommonGridList.vue'
import to from 'await-to-js'
import { getSoilFieldPageList } from '@/api/business/soil-field'
import logger from '@/plugins/logger'
import type { SoilField, SoilFieldPageQueryParams } from '@/api/business/soil-field/types'
import EventBus, { EventType } from '@/utils/event-bus'
import { normalizeFieldId } from '@/utils/field-id'

const emit = defineEmits<{
  (e: 'add-field'): void
}>()

const handleAddFieldClick = () => {
  emit('add-field')
}

interface FieldRow {
  /** 田块主键（string），供详情接口与地图联动 */
  fieldId: string
  id: string
  name: string
  cropType: string
  area: string
  spatialStatus: string
  spatialReady: boolean
}

interface GridColumnConfig {
  key: keyof FieldRow
  label: string
  headerClass?: string
  cellClass?: string
}

/** 分页与筛选状态（与接口 `SoilFieldPageQueryParams` 一致；检索框绑定 `name`，请求前解析为 code/name/cropType） */
const createDefaultPageQuery = (): SoilFieldPageQueryParams => ({
  pageNum: 1,
  pageSize: 15,
  name: ''
})

const pageQuery = ref<SoilFieldPageQueryParams>(createDefaultPageQuery())

const listStartIndex = computed(
  () => ((pageQuery.value.pageNum ?? 1) - 1) * (pageQuery.value.pageSize ?? 15)
)

const isFieldPanelVisible = ref(true)
const listLoading = ref(false)
const soilFieldPageData = ref<SoilField[]>([])
const total = ref(0)

/** 与沙盘弹窗关闭联动：收到 CLEAR 时取消表格行高亮（CommonGridList 内部 activeRowKey 已为 null 时则为空操作） */
const fieldGridListRef = ref<{ clearHighlightRow: () => void } | null>(null)

const clearFieldGridRowHighlightFromMap = () => {
  fieldGridListRef.value?.clearHighlightRow?.()
}

/** 标题栏：主动清除表格行高亮（分页后仍保留高亮时便于复位），并与沙盘 `DIGITAL_PADDY_FIELD_MAP_CLEAR` 一致同步地图 */
const handleClearRowHighlight = () => {
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
}

/**
 * 隐藏/显示沙盘田块图层（`soilFiledDataSource.show`）。
 * 隐藏时：清除地图选中与高亮，并禁用列表行选（列表区域仍展示）。
 */
const handleToggleFieldPanelVisible = () => {
  const next = !isFieldPanelVisible.value
  if (!next) {
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
  }
  isFieldPanelVisible.value = next
  EventBus.emit(EventType.DIGITAL_PADDY_SOIL_FIELD_LAYER_VISIBLE, {
    visible: isFieldPanelVisible.value
  })
}

const gridTemplate = '40px 1.15fr 1fr 0.72fr 1.3fr'
const gridColumns: GridColumnConfig[] = [
  { key: 'id', label: '地块编号' },
  { key: 'name', label: '地块名称' },
  { key: 'area', label: '面积(亩)', cellClass: 'font-mono font-semibold text-[#8ed7ff]' },
  { key: 'spatialStatus', label: '空间状态', cellClass: 'text-[11px] text-[#9fc3dc]' }
]

const cropTypeLabelMap: Record<string, string> = {
  '1': '水稻',
  '2': '小麦',
  '3': '玉米'
}

const cropNameToCode: Record<string, string> = {
  水稻: '1',
  小麦: '2',
  玉米: '3',
  大豆: '4',
  油菜: '5'
}

const formatAreaMu = (area?: number) => {
  const m2 = Number(area)
  if (!Number.isFinite(m2) || m2 <= 0) return '--'
  return (m2 / 666.6667).toFixed(2)
}

const toFieldRow = (row: SoilField): FieldRow => {
  const cropKey = String(row.cropType ?? '').trim()
  const fieldId = normalizeFieldId(row.id) ?? ''
  const spatialReady = String(row.scopeStatus ?? '').trim().toUpperCase() === 'VALID'
  return {
    fieldId,
    id: fieldDisplayNumber(row),
    name: String(row.name ?? '').trim() || '--',
    cropType: cropTypeLabelMap[cropKey] || cropKey || '--',
    area: formatAreaMu(row.area),
    spatialStatus: spatialReady ? '可定位' : '空间信息待完善',
    spatialReady
  }
}

const displayRows = computed<FieldRow[]>(() => soilFieldPageData.value.map(toFieldRow))

const isFieldRowSpatialIssue = (row: object) => !(row as FieldRow).spatialReady

const handleSpatialIssueRowClick = () => {
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
  ElMessage.warning('该田块空间信息待完善，暂不可在地图定位')
}

const resolveRowKey = (row: object, index: number) => {
  const r = row as FieldRow
  const raw = soilFieldPageData.value[index]
  if (raw?.id != null) return `soil-field-${raw.id}`
  return `soil-field-row-${r.id}-${index}`
}

const handleCommonGridListHighlightChange = (payload: {
  row: object | null
  index: number | null
  rowKey: string | null
}) => {
  const row = payload.row as FieldRow | null
  if (!row) {
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
    return
  }
  if (!row.spatialReady) {
    handleSpatialIssueRowClick()
    return
  }
  if (!row.fieldId) {
    logger.error('数字稻田::田块信息::地图联动::无效田块主键', row)
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
    return
  }
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_SELECT, { fieldId: row.fieldId })
}

/**
 * 与后端 SoilFieldQuery 对齐：code / name / cropType 为独立条件（AND）。
 * 单框检索时：作物中文名 -> cropType；纯编号样式 -> code；其余 -> name（模糊）。
 */
const buildPageQueryFilters = (keyword: string): Pick<SoilFieldPageQueryParams, 'code' | 'name' | 'cropType' | 'displaySequence'> => {
  const t = keyword.trim()
  if (!t) return {}
  const cropCode = cropNameToCode[t]
  if (cropCode) return { cropType: cropCode }
  if (/^\d+$/.test(t)) return { displaySequence: Number(t) }
  if (/^[A-Za-z0-9._-]+$/.test(t)) return { code: t }
  return { name: t }
}

/**
 * 组装接口参数：以 `name` 存检索框原文，按规则解析为 code / name / cropType 之一再请求，
 * 避免「作物名走 cropType」时仍带上原始 `name` 导致后端 AND 条件过严。
 */
const pickApiPageQuery = (q: SoilFieldPageQueryParams): SoilFieldPageQueryParams => {
  const filters = buildPageQueryFilters(String(q.name ?? ''))
  return {
    pageNum: q.pageNum ?? 1,
    pageSize: q.pageSize ?? 15,
    minArea: q.minArea,
    maxArea: q.maxArea,
    ...filters
  }
}

const getSoilFieldPageData = async () => {
  listLoading.value = true
  try {
    const [err, res] = await to(getSoilFieldPageList(pickApiPageQuery(pageQuery.value)))
    const ok = res && (res.code === 200 || String(res.code) === '200')
    if (err || !ok) {
      logger.error('数字稻田::田块信息::分页列表::', err || res?.msg)
      soilFieldPageData.value = []
      total.value = 0
      return
    }
    soilFieldPageData.value = Array.isArray(res.rows) ? res.rows : []
    total.value = Number(res.total ?? 0)
  } finally {
    listLoading.value = false
  }
}

const handleSearch = () => {
  pageQuery.value.pageNum = 1
  getSoilFieldPageData()
}

const handleReset = () => {
  pageQuery.value = createDefaultPageQuery()
  getSoilFieldPageData()
}

const handlePageSizeChange = () => {
  pageQuery.value.pageNum = 1
  getSoilFieldPageData()
}

const reloadSoilFieldList = () => {
  getSoilFieldPageData()
}

onMounted(() => {
  getSoilFieldPageData()
  EventBus.on(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR, clearFieldGridRowHighlightFromMap)
  EventBus.on(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD, reloadSoilFieldList)
})

onBeforeUnmount(() => {
  EventBus.off(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR, clearFieldGridRowHighlightFromMap)
  EventBus.off(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD, reloadSoilFieldList)
})
</script>

<style lang="scss" scoped>
.panel-title {
  text-shadow: 0 0 8px rgba(124, 197, 235, 0.4);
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

.panel-icon-btn--clear:hover {
  color: #ffd4c4;
  border-color: rgba(255, 150, 120, 0.55);
  box-shadow: inset 0 0 10px rgba(255, 120, 90, 0.12), 0 0 8px rgba(255, 140, 100, 0.18);
}

.field-action-btn {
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

.field-action-btn--primary {
  color: #eaf7ff;
  border-color: rgba(124, 197, 235, 0.92);
  background: rgba(35, 74, 98, 0.8);
  box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
}

.table-filter-input {
  :deep(.el-input__wrapper) {
    min-height: 30px;
    background: rgba(12, 28, 42, 0.88);
    box-shadow: 0 0 0 1px rgba(47, 98, 126, 0.72) inset;
    transition: box-shadow 0.2s ease, background 0.2s ease;
  }

  :deep(.el-input__wrapper:hover) {
    background: rgba(16, 36, 53, 0.92);
    box-shadow: 0 0 0 1px rgba(92, 170, 212, 0.72) inset;
  }

  :deep(.el-input__wrapper.is-focus) {
    background: rgba(16, 36, 53, 0.94);
    box-shadow: 0 0 0 1px rgba(124, 197, 235, 0.95) inset, 0 0 10px rgba(104, 183, 224, 0.28);
  }

  :deep(.el-input__inner) {
    color: #d7ebfb;
    font-size: 12px;
  }

  :deep(.el-input__inner::placeholder) {
    color: #9fc3dc;
  }

  :deep(.el-input__prefix-inner) {
    color: #8cc7e8;
  }

  :deep(.el-input__count) {
    color: #9fc3dc;
    font-size: 11px;
    background: transparent;
  }

  :deep(.el-input__clear) {
    color: #8cc7e8;
  }

  :deep(.el-input__clear:hover) {
    color: #d7f0ff;
  }
}

.pagination-wrap {
  overflow: hidden;

  :deep(.el-pagination) {
    color: #a9c8de;
    width: 100%;
    min-width: 0;
    flex-wrap: nowrap;
  }

  :deep(.el-pagination button),
  :deep(.el-pager li) {
    border: 1px solid rgba(38, 85, 111, 0.5);
    background: rgba(20, 46, 63, 0.6);
    color: #9fc3dc;
    transition: all 0.2s ease;
  }

  :deep(.el-pagination button:hover),
  :deep(.el-pager li:hover),
  :deep(.el-pager li.is-active) {
    color: #eaf7ff;
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.8);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
  }

  :deep(.el-pagination__jump),
  :deep(.el-pagination__total) {
    color: #a9c8de;
    white-space: nowrap;
  }

  :deep(.el-pagination__jump) {
    margin-left: 6px;
    gap: 4px;
  }

  :deep(.el-pagination__jump .el-pagination__goto) {
    display: none;
  }

  :deep(.el-pagination__editor.el-input .el-input__wrapper) {
    min-height: 24px;
    background: rgba(12, 28, 42, 0.88);
    box-shadow: 0 0 0 1px rgba(47, 98, 126, 0.72) inset;
  }

  :deep(.el-pagination__editor) {
    width: 42px;
  }

  :deep(.el-pagination__editor .el-input__inner) {
    color: #d7ebfb;
    font-size: 12px;
    text-align: center;
  }
}
</style>
