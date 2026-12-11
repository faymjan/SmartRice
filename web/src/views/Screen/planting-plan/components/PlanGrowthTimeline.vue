<template>
  <div class="plan-growth-timeline">
    <div class="mb-2 flex items-center justify-between gap-2">
      <h4 class="summary-section__title mb-0 border-0 pb-0">生育期时间轴</h4>
      <div
        v-if="currentLabel"
        class="rounded border border-[#3d7a9a]/70 bg-[rgba(20,46,63,0.68)] px-2 py-0.5 text-[11px] text-[#ffe15d]"
      >
        当前：{{ currentLabel }}
      </div>
    </div>

    <div ref="timelineWrapRef" class="timeline-wrap max-h-[220px] min-h-0 overflow-y-auto pr-1">
      <div class="custom-timeline flex flex-col gap-2 pb-1">
        <div
          v-for="(item, index) in items"
          :key="item.key"
          class="timeline-item relative pl-6"
          :data-stage-key="item.key"
        >
          <span
            class="timeline-dot absolute left-0 top-[8px] h-[10px] w-[10px] rounded-full border-2"
            :class="{
              'is-current': item.isCurrent,
              'is-passed': item.isPassed && !item.isCurrent
            }"
          />
          <span
            class="timeline-line absolute left-[4px] top-[20px] w-[2px]"
            :class="{ 'is-last': index === items.length - 1 }"
          />

          <div
            class="timeline-node rounded border px-2 py-1.5"
            :class="{
              'is-current': item.isCurrent,
              'is-passed': item.isPassed && !item.isCurrent
            }"
          >
            <div class="mb-1 text-[11px] text-[#9fc3dc]">{{ item.duration }}</div>
            <div class="flex items-center justify-between gap-2">
              <span class="timeline-node-title text-sm font-semibold">{{ item.label }}</span>
              <span class="timeline-node-type text-[11px]">{{ item.stageType }}</span>
            </div>
            <p v-if="item.desc && item.desc !== '—'" class="timeline-node-desc mt-1 text-xs leading-[1.35]">
              {{ item.desc }}
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { GrowthTimelineItem } from '../utils/result-summary.util'

const props = defineProps<{
  items: GrowthTimelineItem[]
}>()

const timelineWrapRef = ref<HTMLElement | null>(null)

const currentLabel = computed(() => props.items.find((item) => item.isCurrent)?.label || '')

const scrollToCurrentStage = async () => {
  await nextTick()
  const wrap = timelineWrapRef.value
  if (!wrap) return
  const current = props.items.find((item) => item.isCurrent)
  if (!current) return
  const target = wrap.querySelector<HTMLElement>(`[data-stage-key="${current.key}"]`)
  if (!target) return
  const top = target.offsetTop - wrap.clientHeight / 2 + target.clientHeight / 2
  wrap.scrollTop = Math.max(0, top)
}

watch(
  () => props.items,
  () => {
    scrollToCurrentStage()
  },
  { immediate: true, deep: true }
)
</script>

<style scoped lang="scss">
.summary-section__title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: #d8f0ff;
}

.timeline-wrap {
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 197, 235, 0.7) rgba(20, 46, 63, 0.45);

  &::-webkit-scrollbar {
    width: 6px;
  }

  &::-webkit-scrollbar-thumb {
    background: rgba(124, 197, 235, 0.75);
    border-radius: 9999px;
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
  min-height: 58px;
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
