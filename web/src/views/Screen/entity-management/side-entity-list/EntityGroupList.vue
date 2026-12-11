<template>
  <div class="panel blue-panel flex h-full flex-col overflow-hidden rounded border border-[#26556f]/70 bg-[rgba(12,28,42,0.85)] p-4">
    <div v-if="!isMenuCollapsed" class="panel-header blue-header relative border-b border-b-[#26556f]/45 pb-3">
      <h3 class="m-0 text-center font-mono text-lg font-semibold tracking-[1px] [text-shadow:0_0_10px_rgba(0,122,255,0.5)]">
        {{ PANEL_TITLE }}
      </h3>
    </div>

    <div v-if="!isMenuCollapsed" class="entity-types relative flex-1 overflow-hidden overflow-y-auto pr-2">
      <div class="inner-wrapper absolute w-full pb-5">
        <div v-for="item in entityGroupCount" :key="item.weaponId" class="mb-3">
          <div
            :class="[
              'entity-type-header flex cursor-pointer items-center rounded border border-transparent bg-[rgba(18,42,58,0.58)] px-4 py-3 transition-all duration-300 hover:border-[#7cc5eb]/65 hover:bg-[rgba(30,66,88,0.72)] hover:shadow-[inset_0_0_12px_rgba(104,183,224,0.18)]',
              selectedMilitaryEntityType === item.weaponId
                ? 'border-[#7cc5eb]/85 bg-[rgba(38,85,111,0.58)] shadow-[inset_0_0_14px_rgba(104,183,224,0.28),0_0_10px_rgba(84,164,206,0.28)]'
                : ''
            ]"
            @click="selectMilitaryEntityType(item)"
          >
            <span class="flex-1 font-mono text-sm font-semibold text-white">{{ item.weaponAlias }}</span>
            <span class="mr-2 text-xs text-white/70">({{ item.count || 0 }})</span>
            <span class="text-[10px] text-white/70">{{ selectedMilitaryEntityType === item.weaponId ? '▼' : '▶' }}</span>
          </div>

          <div v-if="selectedMilitaryEntityType === item.weaponId" class="entity-list-sub ml-5 mt-1">
            <div
              v-if="selectedMilitaryEntityList.length > 0"
              v-for="entity in selectedMilitaryEntityList"
              :key="entity.id"
              :class="[
                'entity-sub-item mb-1 flex cursor-pointer items-center justify-between rounded border border-transparent bg-[rgba(18,42,58,0.52)] px-4 py-2.5 transition-all duration-300 hover:border-[#7cc5eb]/60 hover:bg-[rgba(28,61,81,0.68)]',
                selectedEntity?.id === entity.id
                  ? 'border-[#7cc5eb]/80 bg-[rgba(38,85,111,0.48)] shadow-[inset_0_0_10px_rgba(104,183,224,0.24),0_0_8px_rgba(84,164,206,0.22)]'
                  : ''
              ]"
              @click="setSelectEntity(entity)"
            >
              <span class="font-mono text-[13px] text-white">{{ entity.name }}</span>
              <span class="text-xs text-white/70">{{ entity.status }}</span>
            </div>
            <el-empty v-else description="暂无数据" :image-size="36" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import type { EntitySelectedEmit, EntityVO, MilitaryEntityCount } from './types'

const emit = defineEmits<EntitySelectedEmit>()

const PANEL_TITLE = '🔵 军事实体资源'
const FIXED_SIDE = 'blue'

const isMenuCollapsed = ref(false)
const selectedMilitaryEntityType = ref<string | null>(null)
const selectedMilitaryEntityList = ref<EntityVO[]>([])
const selectedEntity = ref<EntityVO | null>(null)
const entityGroupCount = ref<MilitaryEntityCount[]>([])

const buildMockGroups = (): MilitaryEntityCount[] => {
  return [
    { weaponId: 'fighter', weaponAlias: '战斗机', count: 7 },
    { weaponId: 'missile', weaponAlias: '导弹', count: 11 },
    { weaponId: 'airdef', weaponAlias: '防空雷达', count: 6 }
  ]
}

const buildMockEntities = (typeId: string): EntityVO[] => {
  const prefix = 'B'
  return [
    { id: `${prefix}-${typeId}-01`, typeId, name: `${prefix}方-${typeId}-01`, code: `${prefix}-${typeId}-01`, status: '在位' },
    { id: `${prefix}-${typeId}-02`, typeId, name: `${prefix}方-${typeId}-02`, code: `${prefix}-${typeId}-02`, status: '待命' }
  ]
}

const setSelectEntity = (entity: EntityVO | null) => {
  selectedEntity.value = entity
  // 兼容父组件现有回调签名，固定传入 blue
  emit('entity-selected', FIXED_SIDE, entity || undefined)
}

const clearTypeSelection = () => {
  selectedMilitaryEntityType.value = null
  selectedMilitaryEntityList.value = []
  setSelectEntity(null)
}

const applyTypeSelection = (typeId: string) => {
  selectedMilitaryEntityList.value = buildMockEntities(typeId)
  setSelectEntity(selectedMilitaryEntityList.value[0] || null)
}

const toggleTypeId = (weaponId: string): string | null => {
  return selectedMilitaryEntityType.value === weaponId ? null : weaponId
}

const selectMilitaryEntityType = (item: MilitaryEntityCount) => {
  const nextTypeId = toggleTypeId(item.weaponId)
  selectedMilitaryEntityType.value = nextTypeId
  if (!nextTypeId) {
    clearTypeSelection()
    return
  }
  applyTypeSelection(nextTypeId)
}

const clearAll = () => {
  entityGroupCount.value = []
  clearTypeSelection()
}

const initData = async () => {
  entityGroupCount.value = buildMockGroups()
}

defineExpose({
  async reloadEntityList(_params?: Record<string, any>) {
    clearAll()
    await initData()
  },
  clearSelectEntity() {
    setSelectEntity(null)
  }
})
</script>

<style scoped lang="scss">
.panel {
  position: relative;
  backdrop-filter: blur(10px);
  box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.2), 0 6px 20px rgba(0, 0, 0, 0.24);
  transition: box-shadow 0.2s ease, border-color 0.2s ease;

  &:hover {
    box-shadow: inset 0 0 22px rgba(104, 183, 224, 0.26), 0 8px 24px rgba(0, 0, 0, 0.28);
  }

  &::before,
  &::after {
    content: '';
    position: absolute;
    width: 20px;
    height: 20px;
    border: 2px solid;
    z-index: 1;
  }

  &::before {
    top: 0;
    left: 0;
    border-right: none;
    border-bottom: none;
  }

  &::after {
    bottom: 0;
    right: 0;
    border-left: none;
    border-top: none;
  }
}

.blue-panel {
  &::before,
  &::after {
    border-color: rgba(124, 197, 235, 0.82);
  }
}

.panel-header {
  &::after {
    content: '';
    position: absolute;
    bottom: 0;
    left: 0;
    width: 100%;
    height: 1px;
  }
}

.blue-header {
  &::after {
    background: linear-gradient(90deg, transparent 0%, rgba(124, 197, 235, 0.85) 30%, rgba(124, 197, 235, 0.85) 70%, transparent 100%);
  }
}

.entity-types {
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

