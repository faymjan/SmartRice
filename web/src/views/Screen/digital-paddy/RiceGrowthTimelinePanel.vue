<template>
  <ScreenSidePanelShell
    container-class="phenology-panel flex flex-col h-[236px] shrink-0 rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="px-3 py-2"
    content-class="min-h-0 px-3 pb-2 flex-1"
  >
    <template #header>
      <div class="flex items-center justify-between">
        <div class="panel-title flex items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
          <el-icon :size="16"><Promotion /></el-icon>
          <span>水稻生育期</span>
        </div>
        <div class="rounded border border-[#3d7a9a]/70 bg-[rgba(20,46,63,0.68)] px-2 py-0.5 text-xs text-[#ffe15d]">
          当前：{{ currentStageLabel }}
          <span v-if="phenologySourceLabel" class="ml-1 text-[#9fc3dc]">({{ phenologySourceLabel }})</span>
        </div>
      </div>
    </template>

    <template #content>
      <div v-if="loading" class="flex h-full items-center justify-center text-xs text-[#9fc3dc]">
        加载中…
      </div>
      <div v-else ref="timelineWrapRef" class="timeline-wrap h-full min-h-0 overflow-y-auto pr-1">
        <div class="custom-timeline flex min-h-0 flex-col gap-2 pb-1">
          <div
            v-for="(item, index) in stages"
            :key="item.key"
            class="timeline-item relative pl-6"
            :data-stage-key="item.key"
          >
            <span
              class="timeline-dot absolute left-0 top-[8px] h-[10px] w-[10px] rounded-full border-2"
              :class="{
                'is-current': item.key === currentStage,
                'is-passed': index < currentIndex
              }"
            />
            <span
              class="timeline-line absolute left-[4px] top-[20px] w-[2px]"
              :class="{ 'is-last': index === stages.length - 1 }"
            />

            <div
              class="timeline-node rounded border px-2 py-1.5"
              :class="{
                'is-current': item.key === currentStage,
                'is-passed': index < currentIndex
              }"
            >
              <div class="mb-1 text-[11px] text-[#9fc3dc]">{{ item.duration }}</div>
              <div class="flex items-center justify-between gap-2">
                <span class="timeline-node-title text-sm font-semibold">{{ item.label }}</span>
                <span class="timeline-node-type text-[11px]">{{ item.stageType }}</span>
              </div>
              <p class="timeline-node-desc mt-1 text-xs leading-[1.35]">
                {{ item.desc }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Promotion } from '@element-plus/icons-vue'
import to from 'await-to-js'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import { getScreenFieldDetail, getScreenGrowthPhenology } from '@/api/business/screen'
import { normalizeFieldId } from '@/utils/field-id'
import logger from '@/plugins/logger'
import EventBus, { EventType, type DigitalPaddyFieldMapSelectPayload } from '@/utils/event-bus'
import {
  FALLBACK_CURRENT_STAGE,
  FALLBACK_GROWTH_STAGES,
  mapProfileGrowthStagesToStages,
  mapTemplateItemsToStages,
  resolveStageKeyByIndex,
  type StageItem,
  type StageKey
} from './growth-stage-fallback'

const loading = ref(true)
const stages = ref<StageItem[]>([...FALLBACK_GROWTH_STAGES])
const currentStage = ref<StageKey>(FALLBACK_CURRENT_STAGE)
const globalTemplateStages = ref<StageItem[]>([...FALLBACK_GROWTH_STAGES])
const globalCurrentStage = ref<StageKey>(FALLBACK_CURRENT_STAGE)
const selectedFieldId = ref<string | null>(null)
const phenologySource = ref<'global' | 'field'>('global')
let profileLoadSeq = 0

const phenologySourceLabel = computed(() => {
  if (phenologySource.value === 'field' && selectedFieldId.value != null) {
    return `地块#${selectedFieldId.value}`
  }
  return ''
})

const currentIndex = computed(() => stages.value.findIndex((item) => item.key === currentStage.value))
const currentStageLabel = computed(() => stages.value[currentIndex.value]?.label ?? '未知')
const timelineWrapRef = ref<HTMLElement | null>(null)

const applyStageView = (nextStages: StageItem[], nextCurrent: StageKey) => {
  stages.value = nextStages.length ? nextStages : [...globalTemplateStages.value]
  const resolved =
    nextCurrent && stages.value.some((item) => item.key === nextCurrent)
      ? nextCurrent
      : stages.value[0]?.key ?? FALLBACK_CURRENT_STAGE
  currentStage.value = resolved
}

const loadGlobalGrowthPhenology = async () => {
  const [err, res] = await to(getScreenGrowthPhenology('1'))
  const ok = res && (res.code === 200 || String(res.code) === '200')
  if (err || !ok || !res.data?.stages?.length) {
    logger.warn('数字稻田::水稻生育期::使用本地兜底', err || res?.msg)
    globalTemplateStages.value = [...FALLBACK_GROWTH_STAGES]
    globalCurrentStage.value = FALLBACK_CURRENT_STAGE
    return
  }
  globalTemplateStages.value = mapTemplateItemsToStages(res.data.stages)
  const code = String(res.data.currentStageCode ?? '').trim()
  globalCurrentStage.value =
    code && globalTemplateStages.value.some((item) => item.key === code)
      ? code
      : globalTemplateStages.value[0]?.key ?? FALLBACK_CURRENT_STAGE
}

const resetToGlobalTemplate = () => {
  selectedFieldId.value = null
  phenologySource.value = 'global'
  applyStageView(globalTemplateStages.value, globalCurrentStage.value)
}

const loadFieldGrowthPhenology = async (fieldId: string) => {
  const seq = ++profileLoadSeq
  selectedFieldId.value = fieldId
  const [err, res] = await to(
    getScreenFieldDetail(fieldId, { withNutrient: false, withGeom: false })
  )
  if (seq !== profileLoadSeq) return

  const ok = res && (res.code === 200 || String(res.code) === '200')
  const profileStages = res?.data?.growthStages
  if (err || !ok || !profileStages?.length) {
    phenologySource.value = 'global'
    applyStageView(globalTemplateStages.value, globalCurrentStage.value)
    return
  }

  phenologySource.value = 'field'
  const mergedStages = mapProfileGrowthStagesToStages(profileStages, globalTemplateStages.value)
  const profileCurrent = resolveStageKeyByIndex(mergedStages, res.data?.currentGrowthStageIndex)
  applyStageView(mergedStages, profileCurrent ?? mergedStages[0]?.key ?? globalCurrentStage.value)
}

const handleFieldMapSelect = (payload: DigitalPaddyFieldMapSelectPayload) => {
  const fieldId = normalizeFieldId(payload?.fieldId)
  if (!fieldId) {
    resetToGlobalTemplate()
    return
  }
  void loadFieldGrowthPhenology(fieldId)
}

const handleFieldMapClear = () => {
  profileLoadSeq += 1
  resetToGlobalTemplate()
}

const loadGrowthPhenology = async () => {
  loading.value = true
  try {
    await loadGlobalGrowthPhenology()
    if (selectedFieldId.value == null) {
      resetToGlobalTemplate()
    }
  } finally {
    loading.value = false
  }
}

const smoothScrollTo = (container: HTMLElement, targetTop: number, duration = 520) => {
  const startTop = container.scrollTop
  const distance = targetTop - startTop
  const startTime = performance.now()
  const easeInOutCubic = (t: number) =>
    t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2

  const frame = (now: number) => {
    const elapsed = now - startTime
    const progress = Math.min(1, elapsed / duration)
    const eased = easeInOutCubic(progress)
    container.scrollTop = startTop + distance * eased
    if (progress < 1) requestAnimationFrame(frame)
  }

  requestAnimationFrame(frame)
}

const scrollToCurrentStage = async (smooth = true) => {
  await nextTick()
  const wrap = timelineWrapRef.value
  if (!wrap) return false
  const target = wrap.querySelector<HTMLElement>(`[data-stage-key="${currentStage.value}"]`)
  if (!target) return false

  const top = target.offsetTop - wrap.clientHeight / 2 + target.clientHeight / 2
  const targetTop = Math.max(0, top)
  if (smooth) {
    smoothScrollTo(wrap, targetTop)
    return true
  }
  wrap.scrollTop = targetTop
  return true
}

watch(currentStageLabel, () => {
  if (!loading.value) {
    scrollToCurrentStage(true)
  }
})

const scrollToCurrentStageWhenReady = async (attempt = 0) => {
  const wrap = timelineWrapRef.value
  const done = await scrollToCurrentStage(false)
  if (!wrap || done === false) {
    if (attempt < 10) {
      setTimeout(() => scrollToCurrentStageWhenReady(attempt + 1), 80)
    }
    return
  }

  const hasOverflow = wrap.scrollHeight > wrap.clientHeight + 1
  if (!hasOverflow && attempt < 10) {
    setTimeout(() => scrollToCurrentStageWhenReady(attempt + 1), 80)
    return
  }

  requestAnimationFrame(() => {
    scrollToCurrentStage(true)
  })
}

onMounted(async () => {
  EventBus.on(EventType.DIGITAL_PADDY_FIELD_MAP_SELECT, handleFieldMapSelect)
  EventBus.on(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR, handleFieldMapClear)
  await loadGrowthPhenology()
  scrollToCurrentStageWhenReady()
})

onBeforeUnmount(() => {
  EventBus.off(EventType.DIGITAL_PADDY_FIELD_MAP_SELECT, handleFieldMapSelect)
  EventBus.off(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR, handleFieldMapClear)
})
</script>

<style scoped lang="scss">
.panel-title {
  text-shadow: 0 0 8px rgba(124, 197, 235, 0.4);
}

.timeline-wrap {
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
  }
}

.timeline-node {
  border-color: rgba(38, 85, 111, 0.55);
  background: rgba(16, 37, 52, 0.55);
  transition: all 0.2s ease;
  color: #e6f3ff;

  &.is-passed {
    border-color: rgba(104, 183, 224, 0.68);
    background: rgba(24, 54, 74, 0.68);
  }

  &.is-current {
    border-color: rgba(255, 225, 93, 0.78);
    background: rgba(56, 84, 48, 0.4);
    box-shadow: inset 0 0 12px rgba(255, 225, 93, 0.22), 0 0 10px rgba(255, 225, 93, 0.18);
  }
}

.timeline-item {
  min-height: 62px;
}

.timeline-dot {
  border-color: rgba(124, 197, 235, 0.72);
  background: rgba(16, 37, 52, 0.9);

  &.is-passed {
    border-color: rgba(104, 183, 224, 0.9);
    background: rgba(104, 183, 224, 0.9);
  }

  &.is-current {
    border-color: rgba(255, 225, 93, 0.95);
    background: rgba(255, 225, 93, 0.95);
    box-shadow: 0 0 8px rgba(255, 225, 93, 0.5);
  }
}

.timeline-line {
  bottom: -2px;
  background: linear-gradient(180deg, rgba(124, 197, 235, 0.65), rgba(124, 197, 235, 0.18));

  &.is-last {
    display: none;
  }
}

.timeline-node-title {
  color: #eaf7ff;
}

.timeline-node-type {
  color: #9fc3dc;
}

.timeline-node-desc {
  color: #cfe7f7;
}
</style>
