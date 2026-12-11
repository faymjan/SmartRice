<template>
  <ScreenSidePanelShell
    container-class="history-panel flex h-full min-h-0 flex-col rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="shrink-0 px-3 py-2"
    content-class="flex min-h-0 flex-1 flex-col px-3 pb-3"
  >
    <template #header>
      <div class="history-panel-header flex flex-row items-center justify-between gap-2">
        <div class="panel-title flex min-w-0 items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
          <el-icon :size="16"><Calendar /></el-icon>
          <span>处方记录</span>
          <el-tooltip
            :content="sseOnline ? 'SSE通道正常' : 'SSE通道断开'"
            placement="bottom"
            :teleported="false"
          >
            <span
              class="sse-signal"
              :class="sseOnline ? 'sse-signal--online' : 'sse-signal--offline'"
              role="status"
              :aria-label="sseOnline ? 'SSE通道正常' : 'SSE通道断开'"
            />
          </el-tooltip>
        </div>
        <div class="flex shrink-0 items-center gap-1.5">
          <el-tooltip content="刷新列表" placement="bottom" :teleported="false">
            <el-button
              circle
              size="small"
              class="panel-icon-btn"
              :icon="Refresh"
              :loading="loading"
              @click="emit('refresh')"
            />
          </el-tooltip>
          <el-tooltip content="新增处方任务" placement="bottom" :teleported="false">
            <el-button
              circle
              size="small"
              class="panel-icon-btn"
              :icon="Plus"
              @click="emit('add-task')"
            />
          </el-tooltip>
        </div>
      </div>
    </template>
    <template #content>
      <div v-loading="loading" class="flex min-h-0 flex-1 flex-col">
        <div class="history-filter-bar plan-el-form mb-2 flex shrink-0 items-center gap-1.5">
          <el-input
            v-model="filterTaskName"
            size="small"
            clearable
            placeholder="任务名称"
            class="screen-field-input min-w-0 flex-1"
            @keyup.enter="emitSearch"
          />
          <el-select
            v-model="filterAlgorithmMode"
            size="small"
            clearable
            placeholder="来源"
            class="history-filter-select shrink-0"
            popper-class="screen-panel-select-popper"
          >
            <el-option
              v-for="item in historyAlgorithmOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-button size="small" class="field-action-btn shrink-0 px-2" @click="emitSearch">查询</el-button>
          <el-button size="small" class="field-action-btn shrink-0 px-2" @click="emitReset">重置</el-button>
        </div>

        <div class="history-list screen-panel-scroll min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
          <div
            v-for="item in list"
            :key="item.id"
            class="history-card cursor-pointer rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.88)] p-2.5 transition hover:border-[#60add6]/80"
            :class="{ 'is-active': String(activeId) === String(item.id) }"
            @click="emit('select', item)"
          >
            <div class="mb-1 flex items-start justify-between gap-2">
              <p class="line-clamp-1 text-sm font-semibold text-[#e6f7ff]">{{ item.taskName || '未命名任务' }}</p>
              <el-tag size="small" :type="statusMeta(item.status).type" effect="dark">
                {{ item.statusLabel || statusMeta(item.status).label }}
              </el-tag>
            </div>
            <p class="line-clamp-2 min-h-[34px] text-xs leading-relaxed text-[#9fc3dc]">
              {{ item.taskDesc || item.repLocation || '暂无描述' }}
            </p>
            <div class="mt-1 text-[11px] text-[#7ea8c4]">
              {{ historyModeLabel(item.algorithmMode) }}
              <el-tag
                v-if="layerUnavailable(item)"
                size="small"
                type="warning"
                effect="plain"
                class="ml-1"
              >
                地图不可用
              </el-tag>
              <el-tag
                v-if="scientificValidityLabel(item)"
                size="small"
                :type="item.scientificValidity?.status === 'INVALIDATED' ? 'danger' : 'warning'"
                effect="plain"
                class="ml-1"
              >
                {{ scientificValidityLabel(item) }}
              </el-tag>
            </div>
            <div class="mt-2 flex items-center justify-between gap-2 text-[11px] text-[#7ea8c4]">
              <span>{{ formatTime(item.createTime) }}</span>
              <div class="flex flex-wrap justify-end gap-1" @click.stop>
                <el-button link size="small" class="history-link-btn" @click="emit('detail', item)">详情</el-button>
                <el-button
                  link
                  size="small"
                  class="history-link-btn history-link-btn--accent"
                  :disabled="!canExecute(item) || isItemExecuting(item)"
                  :loading="isItemPolling(item)"
                  :title="canExecute(item) ? undefined : BUSI_UAV_DEFER_MESSAGE"
                  @click="emit('execute', item)"
                >
                  执行
                </el-button>
                <el-button
                  link
                  size="small"
                  class="history-link-btn history-link-btn--danger"
                  :disabled="item.status === 'running'"
                  @click="emit('delete', item)"
                >
                  删除
                </el-button>
              </div>
            </div>
          </div>
          <el-empty v-if="!loading && !list.length" class="history-empty" :image-size="56" description="暂无历史任务" />
        </div>
        <div
          class="pagination-wrap mt-2 flex shrink-0 items-center justify-between rounded border border-[#26556f]/65 bg-[rgba(11,27,40,0.9)] px-2 py-1.5 text-xs text-[#a9c8de]"
        >
          <el-pagination
            v-model:current-page="pageNum"
            v-model:page-size="pageSize"
            size="small"
            :background="false"
            :pager-count="5"
            layout="prev, pager, next, ->, jumper, total"
            :page-sizes="[10, 15, 20]"
            :total="total"
            @current-change="emit('page-change')"
            @size-change="emit('page-change')"
          />
        </div>
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Calendar, Plus, Refresh } from '@element-plus/icons-vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import type { PrescriptionAlgorithmMode, PrescriptionTask } from '@/api/business/prescription-task/types'
import {
  prescriptionSseLinkState
} from '@/api/business/prescription-task/sse-link-status'
import { BUSI_UAV_DEFER_MESSAGE, TASK_STATUS_MAP, isModeSupportedInP0 } from '../constants'
const historyAlgorithmOptions: Array<{ value: PrescriptionAlgorithmMode; label: string }> = [
  { value: 'rgb', label: '无人机 RGB' },
  { value: 'uav_multispectral', label: '无人机多光谱' },
  { value: 'satellite', label: '卫星' }
]
const historyModeLabel = (mode?: PrescriptionAlgorithmMode) =>
  historyAlgorithmOptions.find((item) => item.value === mode)?.label || mode || '-'
const sseOnline = computed(() => prescriptionSseLinkState.value === 'online')

const props = defineProps<{
  list: PrescriptionTask[]
  loading: boolean
  total: number
  activeId?: string | null
  analyzingIds?: string[]
}>()

const pageNum = defineModel<number>('pageNum', { default: 1 })
const pageSize = defineModel<number>('pageSize', { default: 10 })

const filterTaskName = defineModel<string>('filterTaskName', { default: '' })
const filterAlgorithmMode = defineModel<PrescriptionAlgorithmMode | ''>('filterAlgorithmMode', { default: '' })

const emit = defineEmits<{
  (e: 'select', item: PrescriptionTask): void
  (e: 'detail', item: PrescriptionTask): void
  (e: 'execute', item: PrescriptionTask): void
  (e: 'delete', item: PrescriptionTask): void
  (e: 'page-change'): void
  (e: 'refresh'): void
  (e: 'add-task'): void
  (e: 'search'): void
  (e: 'reset-filters'): void
}>()

const emitSearch = () => {
  pageNum.value = 1
  emit('search')
}

const emitReset = () => {
  filterTaskName.value = ''
  filterAlgorithmMode.value = ''
  pageNum.value = 1
  emit('reset-filters')
}

const analyzingSet = computed(() => new Set((props.analyzingIds || []).map(String)))

const canExecute = (item: PrescriptionTask) =>
  isModeSupportedInP0((item.algorithmMode || '') as PrescriptionAlgorithmMode) &&
  (item.recomputeRequired === true || ['draft', 'scene_ready', 'failed', 'cancelled'].includes(item.status || ''))

const isItemExecuting = (item: PrescriptionTask) =>
  item.status === 'running' || analyzingSet.value.has(String(item.id))

const isItemPolling = (item: PrescriptionTask) => analyzingSet.value.has(String(item.id))

const layerUnavailable = (item: PrescriptionTask) =>
  item.artifactManifest?.mapLifecycle?.layerAvailable === false

const scientificValidityLabel = (item: PrescriptionTask) => {
  if (item.scientificValidity?.status === 'INVALIDATED') return '科学失效·需重算'
  if (item.scientificValidity?.status === 'VALIDITY_REVIEW_REQUIRED') return '有效性待复核'
  return ''
}

const statusMeta = (status?: string) => TASK_STATUS_MAP[status || 'draft'] || TASK_STATUS_MAP.draft

const formatTime = (value?: string) => {
  if (!value) return '-'
  return value.replace('T', ' ').slice(0, 16)
}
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
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
  }
}

.history-card.is-active {
  border-color: rgba(96, 173, 214, 0.95);
  box-shadow: 0 0 12px rgba(96, 173, 214, 0.25);
}

.history-filter-bar {
  flex-wrap: nowrap;

  :deep(.screen-field-input .el-input__wrapper) {
    min-height: 30px;
    background: rgba(12, 28, 42, 0.88);
    box-shadow: 0 0 0 1px rgba(47, 98, 126, 0.72) inset;
    transition: box-shadow 0.2s ease, background 0.2s ease;
  }

  :deep(.screen-field-input .el-input__wrapper:hover) {
    background: rgba(16, 36, 53, 0.92);
    box-shadow: 0 0 0 1px rgba(92, 170, 212, 0.72) inset;
  }

  :deep(.screen-field-input .el-input__wrapper.is-focus) {
    background: rgba(16, 36, 53, 0.94);
    box-shadow: 0 0 0 1px rgba(124, 197, 235, 0.95) inset, 0 0 10px rgba(104, 183, 224, 0.28);
  }

  :deep(.screen-field-input .el-input__inner) {
    color: #d7ebfb;
    font-size: 12px;
  }

  :deep(.screen-field-input .el-input__inner::placeholder) {
    color: #7ea8c4;
  }

  :deep(.screen-field-input .el-input__clear) {
    color: #8cc7e8;
  }

  :deep(.history-filter-select) {
    width: 96px;
  }

  :deep(.history-filter-select .el-select__wrapper) {
    min-height: 30px;
    padding-left: 8px;
    padding-right: 8px;
    background: rgba(12, 28, 42, 0.88);
    box-shadow: 0 0 0 1px rgba(47, 98, 126, 0.72) inset;
    transition: box-shadow 0.2s ease, background 0.2s ease;
  }

  :deep(.history-filter-select .el-select__wrapper:hover) {
    background: rgba(16, 36, 53, 0.92);
    box-shadow: 0 0 0 1px rgba(92, 170, 212, 0.72) inset;
  }

  :deep(.history-filter-select .el-select__wrapper.is-focused) {
    background: rgba(16, 36, 53, 0.94);
    box-shadow: 0 0 0 1px rgba(124, 197, 235, 0.95) inset, 0 0 10px rgba(104, 183, 224, 0.28);
  }

  :deep(.history-filter-select .el-select__placeholder),
  :deep(.history-filter-select .el-select__selected-item) {
    color: #d7ebfb;
    font-size: 12px;
  }

  :deep(.history-filter-select .el-select__placeholder) {
    color: #7ea8c4;
  }
}

.sse-signal {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  cursor: default;
  vertical-align: middle;

  &--online {
    background: #52c41a;
    box-shadow: 0 0 7px rgba(82, 196, 26, 0.95);
    animation: sse-lamp-blink-green 1.1s ease-in-out infinite;
  }

  &--offline {
    background: #ff4d4f;
    box-shadow: 0 0 7px rgba(255, 77, 79, 0.9);
    animation: sse-lamp-blink-red 1.1s ease-in-out infinite;
  }
}

@keyframes sse-lamp-blink-green {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.35;
    transform: scale(0.85);
  }
}

@keyframes sse-lamp-blink-red {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.3;
    transform: scale(0.85);
  }
}
</style>
