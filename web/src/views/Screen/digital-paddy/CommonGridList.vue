<template>
  <div class="common-grid-list flex min-h-0 flex-1 flex-col overflow-hidden">
    <div
      class="common-grid-list-header grid items-center rounded border border-[#26556f]/60 px-2 py-2 text-xs font-semibold text-[#9fc3dc]"
      :style="{ gridTemplateColumns: gridTemplate }"
    >
      <span v-if="showIndex" class="text-center">
        <slot name="header-index">{{ indexLabel }}</slot>
      </span>
      <span
        v-for="col in columns"
        :key="col.key"
        class="text-center"
        :class="col.headerClass || ''"
      >
        <slot :name="`header-${col.key}`" :column="col">
          {{ col.label }}
        </slot>
      </span>
    </div>

    <RecycleScrollerComp
      v-if="rows.length > 0"
      v-slot="{ item }"
      class="common-grid-list-scroll mt-1 min-h-0 flex-1 overflow-hidden overflow-y-auto pr-1"
      :items="scrollerItems"
      :item-size="itemSize"
      key-field="__rowKey"
    >
      <div
        class="common-grid-list-row mb-1 grid items-center rounded border border-[#26556f]/40 px-2 py-1.5 text-xs text-[#d8e9f6]"
        :class="{
          'is-highlighted': highlightCurrentRow && activeRowKey === item.__rowKey,
          'is-row-select-disabled': !highlightCurrentRow,
          'is-row-disabled': isRowDisabled(item.__rowData, item.__rowIndex)
        }"
        :aria-disabled="isRowDisabled(item.__rowData, item.__rowIndex)"
        :title="resolveDisabledRowTitle(item.__rowData, item.__rowIndex)"
        :style="{ gridTemplateColumns: gridTemplate }"
        @click="handleRowClick(item)"
      >
        <div v-if="showIndex" class="text-center font-mono text-[13px] font-semibold text-[#bde2f8]">
          <slot
            name="cell-index"
            :row="item.__rowData"
            :index="item.__rowIndex"
            :display-index="startIndex + item.__rowIndex + 1"
          >
            {{ startIndex + item.__rowIndex + 1 }}
          </slot>
        </div>
        <div
          v-for="col in columns"
          :key="col.key"
          class="truncate text-center font-medium"
          :class="col.cellClass || ''"
        >
          <slot
            :name="`cell-${col.key}`"
            :row="item.__rowData"
            :column="col"
            :index="item.__rowIndex"
            :value="col.formatter ? col.formatter(item.__rowData, item.__rowIndex) : (item.__rowData as Record<string, unknown>)[col.key]"
          >
            {{ col.formatter ? col.formatter(item.__rowData, item.__rowIndex) : (item.__rowData as Record<string, unknown>)[col.key] }}
          </slot>
        </div>
      </div>
    </RecycleScrollerComp>

    <div v-else class="mt-1 rounded border border-[#26556f]/40 py-6 text-center text-xs text-[#9fc3dc]">
      {{ emptyText }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RecycleScroller } from 'vue-virtual-scroller'
import 'vue-virtual-scroller/dist/vue-virtual-scroller.css'

type GridRow = object

interface ColumnConfig {
  key: string
  label: string
  headerClass?: string
  cellClass?: string
  formatter?: (row: GridRow, index: number) => string | number
}

interface Props {
  columns: ColumnConfig[]
  rows: GridRow[]
  gridTemplate: string
  rowKey?: string | ((row: GridRow, index: number) => string)
  itemSize?: number
  highlightCurrentRow?: boolean
  showIndex?: boolean
  indexLabel?: string
  startIndex?: number
  emptyText?: string
  rowDisabled?: (row: GridRow, index: number) => boolean
  disabledRowTitle?: string | ((row: GridRow, index: number) => string)
}

const props = withDefaults(defineProps<Props>(), {
  showIndex: true,
  indexLabel: '序号',
  startIndex: 0,
  itemSize: 34,
  highlightCurrentRow: false,
  emptyText: '暂无数据',
  rowKey: 'id'
})

const emit = defineEmits<{
  (e: 'row-click', payload: { row: GridRow; index: number; rowKey: string }): void
  (e: 'disabled-row-click', payload: { row: GridRow; index: number; rowKey: string }): void
  (e: 'highlight-change', payload: { row: GridRow | null; index: number | null; rowKey: string | null }): void
}>()

const activeRowKey = ref<string | null>(null)

const resolveRowKey = (row: GridRow, index: number) => {
  if (typeof props.rowKey === 'function') return props.rowKey(row, index)
  return String((row as Record<string, unknown>)[props.rowKey] ?? index)
}

const scrollerItems = computed(() =>
  props.rows.map((row, index) => ({
    __rowKey: resolveRowKey(row, index),
    __rowIndex: index,
    __rowData: row
  }))
)

const isRowDisabled = (row: GridRow, index: number) => Boolean(props.rowDisabled?.(row, index))

const resolveDisabledRowTitle = (row: GridRow, index: number) => {
  if (!isRowDisabled(row, index)) return undefined
  if (typeof props.disabledRowTitle === 'function') return props.disabledRowTitle(row, index)
  return props.disabledRowTitle || '当前记录不可执行地图定位'
}

const handleRowClick = (item: { __rowKey: string; __rowIndex: number; __rowData: GridRow }) => {
  if (!props.highlightCurrentRow) return

  if (isRowDisabled(item.__rowData, item.__rowIndex)) {
    emit('disabled-row-click', {
      row: item.__rowData,
      index: item.__rowIndex,
      rowKey: item.__rowKey
    })
    return
  }

  emit('row-click', { row: item.__rowData, index: item.__rowIndex, rowKey: item.__rowKey })

  const willClear = activeRowKey.value === item.__rowKey
  activeRowKey.value = willClear ? null : item.__rowKey

  emit('highlight-change', {
    row: willClear ? null : item.__rowData,
    index: willClear ? null : item.__rowIndex,
    rowKey: activeRowKey.value
  })
}

const clearHighlightRow = () => {
  if (activeRowKey.value === null) return
  activeRowKey.value = null
  emit('highlight-change', { row: null, index: null, rowKey: null })
}

/** 外部关闭行选能力时，仅清视觉状态，不向父级再抛 highlight-change（避免与总线 CLEAR 重复） */
watch(
  () => props.highlightCurrentRow,
  (enabled) => {
    if (!enabled && activeRowKey.value !== null) {
      activeRowKey.value = null
    }
  }
)

defineExpose({
  clearHighlightRow
})

const RecycleScrollerComp = RecycleScroller as any
</script>

<style scoped lang="scss">
.common-grid-list-row {
  background: rgba(16, 37, 52, 0.55);
  transition: all 0.2s ease;
  cursor: pointer;

  &.is-row-select-disabled {
    cursor: not-allowed;
    pointer-events: none;
  }

  &:hover {
    border-color: rgba(124, 197, 235, 0.86);
    background: rgba(24, 54, 74, 0.76);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.2);
  }

  &.is-highlighted {
    border-color: rgba(124, 197, 235, 0.95);
    background: rgba(35, 74, 98, 0.82);
    box-shadow: inset 0 0 14px rgba(104, 183, 224, 0.34), 0 0 10px rgba(104, 183, 224, 0.24);
  }

  &.is-row-disabled {
    cursor: not-allowed;
    border-color: rgba(255, 187, 92, 0.36);
    background: rgba(52, 43, 31, 0.48);

    &:hover {
      border-color: rgba(255, 196, 112, 0.62);
      background: rgba(60, 48, 32, 0.62);
      box-shadow: inset 0 0 10px rgba(255, 181, 82, 0.1);
    }

    > div:last-child {
      color: #ffd27a;
      font-size: 11px;
      white-space: normal;
    }
  }
}

.common-grid-list-header {
  background: rgba(17, 41, 57, 0.92);
}

.common-grid-list-scroll {
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 197, 235, 0.7) rgba(20, 46, 63, 0.45);

  &::-webkit-scrollbar {
    width: 8px;
  }

  &::-webkit-scrollbar-track {
    background: linear-gradient(180deg, rgba(20, 46, 63, 0.42), rgba(14, 34, 48, 0.62));
    border-radius: 9999px;
    border: 1px solid rgba(38, 85, 111, 0.38);
  }

  &::-webkit-scrollbar-thumb {
    background: linear-gradient(180deg, rgba(150, 218, 252, 0.82), rgba(76, 148, 187, 0.92));
    border-radius: 9999px;
    border: 1px solid rgba(170, 226, 255, 0.55);
    box-shadow: inset 0 0 6px rgba(208, 241, 255, 0.35), 0 0 8px rgba(84, 164, 206, 0.35);
  }

  &::-webkit-scrollbar-thumb:hover {
    background: linear-gradient(180deg, rgba(176, 229, 255, 0.95), rgba(92, 170, 212, 0.98));
    box-shadow: inset 0 0 8px rgba(220, 246, 255, 0.45), 0 0 10px rgba(106, 187, 228, 0.45);
  }
}
</style>
