<template>
  <ScreenSidePanelShell
    container-class="overview-panel rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="px-3 py-2"
    content-class="px-3 pb-3"
  >
    <template #header>
      <div class="panel-title text-[15px] font-semibold text-[#d8f0ff]">概览信息</div>
    </template>
    <template #content>
      <div class="field-multi-selector mb-2">
        <p class="mb-1.5 text-xs text-[#9fc3dc]">田块选择（可多选）</p>
        <el-select
          :model-value="selectedFieldIds"
          class="screen-field-select w-full"
          size="small"
          multiple
          filterable
          collapse-tags
          :max-collapse-tags="2"
          :loading="fieldOptionsLoading"
          :disabled="readOnly || areaSelectActive"
          placeholder="请选择一个或多个真实田块"
          data-testid="cultivation-field-multi-select"
          :data-field-option-count="fieldOptions.length"
          popper-class="screen-panel-select-popper cultivation-field-select-popper"
          @update:model-value="handleFieldSelectionChange"
        >
          <el-option
            v-for="field in sortedFieldOptions"
            :key="field.id"
            :label="resolveFieldLabel(field)"
            :value="String(field.id)"
          />
        </el-select>
        <p class="mt-1 text-[11px] leading-relaxed text-[#78a9c4]">
          共 {{ fieldOptions.length }} 个真实业务田块；土壤数据不完整不会隐藏田块，执行前将逐田块校验。
        </p>
      </div>

      <div class="overview-grid grid grid-cols-1 gap-2 text-sm">
        <div class="overview-item flex justify-between gap-2 border-b border-[#2f627e]/50 pb-2">
          <span class="text-[#9fc3dc]">田块数量</span>
          <span class="font-semibold text-[#e6f7ff]">{{ fieldCount }}</span>
        </div>
        <div class="overview-item flex justify-between gap-2 border-b border-[#2f627e]/50 pb-2">
          <span class="text-[#9fc3dc]">选中田块面积</span>
          <span class="font-semibold text-[#9df58d]">{{ formattedArea }}</span>
        </div>
        <div class="overview-item flex justify-between gap-2 border-b border-[#2f627e]/50 pb-2">
          <span class="text-[#9fc3dc]">当前作物</span>
          <span class="font-semibold text-[#ffe15d]">{{ cropLabel }}</span>
        </div>
      </div>

      <div v-if="selectedFields.length" class="selected-field-tags mt-2">
        <p class="mb-1.5 text-xs text-[#9fc3dc]">已选田块</p>
        <div class="selected-field-tags__list flex max-h-[88px] flex-wrap gap-1.5 overflow-y-auto pr-0.5">
          <el-tag
            v-for="field in selectedFields"
            :key="field.id"
            size="small"
            :closable="!readOnly"
            effect="dark"
            class="selected-field-tag"
            @close="handleRemoveField(field.id)"
          >
            {{ resolveFieldLabel(field) }}
          </el-tag>
        </div>
      </div>

      <div
        v-if="selectionGeom"
        class="selection-area mt-2 rounded border border-[#2f627e]/60 bg-[rgba(14,34,48,0.55)] px-2.5 py-2"
      >
        <p class="mb-1 text-xs font-medium text-[#9fc3dc]">选区范围</p>
        <p class="text-xs leading-relaxed text-[#d7ebfb]">
          多边形选区，共 <span class="font-semibold text-[#9df58d]">{{ selectionVertexCount }}</span> 个顶点
        </p>
      </div>

      <div class="area-select-actions mt-2 flex gap-2">
        <el-button
          size="small"
          class="field-action-btn field-action-btn--accent flex-1"
          :disabled="readOnly || areaSelectActive"
          @click="emit('area-select')"
        >
          绘制选区
        </el-button>
        <el-button
          size="small"
          class="field-action-btn flex-1"
          :disabled="readOnly || areaSelectActive || !hasSelection"
          @click="emit('clear-selection')"
        >
          清除选区
        </el-button>
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { fieldDisplayNumber } from '@/utils/field-display'
import { computed } from 'vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import type { ScreenSoilField } from '@/api/business/screen/types'

const props = defineProps<{
  fieldCount: number
  totalArea: number
  cropLabel: string
  selectedFields: ScreenSoilField[]
  fieldOptions: ScreenSoilField[]
  fieldOptionsLoading?: boolean
  areaSelectActive?: boolean
  selectionGeom?: string | null
  readOnly?: boolean
}>()

const emit = defineEmits<{
  (e: 'area-select'): void
  (e: 'clear-selection'): void
  (e: 'remove-field', fieldId: string): void
  (e: 'update-field-selection', fieldIds: string[]): void
}>()

const selectedFieldIds = computed(() => props.selectedFields
  .map((field) => field.id ? String(field.id) : '')
  .filter(Boolean))

const sortedFieldOptions = computed(() => [...props.fieldOptions].sort((a, b) => {
  const aNumber = Number(fieldDisplayNumber(a))
  const bNumber = Number(fieldDisplayNumber(b))
  if (Number.isFinite(aNumber) && Number.isFinite(bNumber)) return aNumber - bNumber
  return fieldDisplayNumber(a).localeCompare(fieldDisplayNumber(b), 'zh-CN', { numeric: true })
}))

const hasSelection = computed(
  () => Boolean(props.selectionGeom) || props.selectedFields.length > 0
)

const selectionVertexCount = computed(() => {
  if (!props.selectionGeom) return 0
  try {
    const geom = JSON.parse(props.selectionGeom) as { coordinates?: number[][][] }
    const ring = geom.coordinates?.[0]
    if (!ring?.length) return 0
    const [firstLng, firstLat] = ring[0]
    const [lastLng, lastLat] = ring[ring.length - 1]
    const closed = firstLng === lastLng && firstLat === lastLat
    return closed ? ring.length - 1 : ring.length
  } catch {
    return 0
  }
})

const formattedArea = computed(() => {
  if (!props.totalArea) return '0 m²'
  return `${props.totalArea.toFixed(2)} m²`
})

const resolveFieldLabel = (field: ScreenSoilField) => {
  return `田块 ${fieldDisplayNumber(field)}`
}

const handleRemoveField = (fieldId?: string) => {
  if (props.readOnly || !fieldId) return
  emit('remove-field', fieldId)
}

const handleFieldSelectionChange = (fieldIds: string[]) => {
  if (props.readOnly || props.areaSelectActive) return
  emit('update-field-selection', fieldIds.map(String))
}
</script>

<style scoped lang="scss">
@import '../styles/screen-panel.scss';

.selected-field-tags__list {
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 197, 235, 0.7) rgba(20, 46, 63, 0.45);

  &::-webkit-scrollbar {
    width: 6px;
  }

  &::-webkit-scrollbar-track {
    background: linear-gradient(180deg, rgba(20, 46, 63, 0.42), rgba(14, 34, 48, 0.62));
    border-radius: 9999px;
  }

  &::-webkit-scrollbar-thumb {
    background: linear-gradient(180deg, rgba(150, 218, 252, 0.82), rgba(76, 148, 187, 0.92));
    border-radius: 9999px;
  }
}

:deep(.selected-field-tag.el-tag) {
  border-color: rgba(96, 173, 214, 0.55);
  background: rgba(20, 46, 63, 0.85);
  color: #d7ebfb;

  .el-tag__close {
    color: #8cc7e8;

    &:hover {
      color: #ffd4c4;
      background: rgba(255, 120, 90, 0.18);
    }
  }
}
</style>
