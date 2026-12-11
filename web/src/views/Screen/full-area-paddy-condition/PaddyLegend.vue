<template>
  <ScreenSidePanelShell
    class="paddy-legend"
    container-class="rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.82)]"
    header-class="px-3 py-2"
    content-class="px-3 pb-3 pt-2"
    data-testid="paddy-legend"
    :data-product="productKey"
    aria-label="当前专题图例"
  >
    <template #header><h3 class="legend-heading">图例</h3></template>
    <template #content>
      <template v-if="classes.length === 4 && legend?.legend_title">
        <div class="legend-caption">
          <strong data-testid="paddy-legend-title">{{ legend.legend_title }}</strong>
          <span v-if="legend.legend_unit" data-testid="paddy-legend-unit">{{ legend.legend_unit }}</span>
        </div>
        <ol class="legend-classes" aria-label="数值由低到高">
          <li v-for="item in classes" :key="item.order" data-testid="paddy-legend-class" :data-order="item.order">
            <span class="legend-swatch" :style="{ backgroundColor: item.color }" :data-color="item.color" aria-hidden="true"></span>
            <span class="legend-range">{{ item.label }}</span>
          </li>
        </ol>
        <div v-if="legend.nodata_label && legend.nodata_color" class="legend-nodata" data-testid="paddy-legend-nodata">
          <span class="legend-swatch legend-swatch--nodata" :data-color="legend.nodata_color" aria-hidden="true"></span>
          <span class="legend-range">{{ PADDY_NODATA_PRODUCT_LABEL }}</span>
          <span class="legend-help-wrap">
            <button
              ref="nodataHelpTrigger"
              type="button"
              class="legend-help"
              :aria-expanded="nodataHelpOpen"
              :aria-describedby="nodataHelpOpen ? 'paddy-nodata-help' : undefined"
              aria-label="查看无数据区域说明"
              aria-controls="paddy-nodata-help"
              @click="toggleNodataHelp"
              @mouseenter="openNodataHelpFromHover"
              @mouseleave="scheduleNodataHelpClose"
              @keydown.esc.stop="closeNodataHelp(true)"
            >?</button>
          </span>
        </div>
        <p v-if="serviceError" class="legend-service-error" role="status">{{ serviceError }}</p>
      </template>
      <p v-else class="legend-status" role="status">{{ emptyText }}</p>
    </template>
  </ScreenSidePanelShell>
  <Teleport to="body">
    <span
      v-if="nodataHelpOpen"
      id="paddy-nodata-help"
      ref="nodataHelpPopover"
      class="legend-help-popover"
      role="tooltip"
      :style="nodataHelpPopoverStyle"
      @mouseenter="cancelNodataHelpClose"
      @mouseleave="scheduleNodataHelpClose"
    >
      {{ PADDY_NODATA_PRODUCT_HELP }}
    </span>
  </Teleport>
</template>

<script setup lang="ts">
import type { CSSProperties } from 'vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import type { PaddyConditionLegendMetadata } from '@/api/paddy-condition'
import { PADDY_NODATA_PRODUCT_HELP, PADDY_NODATA_PRODUCT_LABEL } from './paddy-ui-copy'

const props = defineProps<{
  legend?: PaddyConditionLegendMetadata | null
  productKey: string
  emptyText: string
  serviceError: string
}>()
const nodataHelpOpen = ref(false)
const nodataHelpTrigger = ref<HTMLButtonElement | null>(null)
const nodataHelpPopover = ref<HTMLElement | null>(null)
const nodataHelpPosition = ref({ left: 0, top: 0, ready: false })
let nodataHelpCloseTimer: ReturnType<typeof setTimeout> | undefined

const nodataHelpPopoverStyle = computed<CSSProperties>(() => ({
  left: `${nodataHelpPosition.value.left}px`,
  top: `${nodataHelpPosition.value.top}px`,
  visibility: nodataHelpPosition.value.ready ? 'visible' : 'hidden'
}))

const updateNodataHelpPosition = () => {
  if (!nodataHelpOpen.value || !nodataHelpTrigger.value || !nodataHelpPopover.value) return
  const viewportMargin = 12
  const gap = 8
  const triggerRect = nodataHelpTrigger.value.getBoundingClientRect()
  const popoverRect = nodataHelpPopover.value.getBoundingClientRect()
  const left = Math.min(
    Math.max(viewportMargin, triggerRect.left + (triggerRect.width - popoverRect.width) / 2),
    window.innerWidth - popoverRect.width - viewportMargin
  )
  const availableBelow = window.innerHeight - triggerRect.bottom - viewportMargin
  const preferredTop = availableBelow >= popoverRect.height + gap
    ? triggerRect.bottom + gap
    : triggerRect.top - popoverRect.height - gap
  const top = Math.min(
    Math.max(viewportMargin, preferredTop),
    window.innerHeight - popoverRect.height - viewportMargin
  )
  nodataHelpPosition.value = { left, top, ready: true }
}

const cancelNodataHelpClose = () => {
  if (nodataHelpCloseTimer) clearTimeout(nodataHelpCloseTimer)
  nodataHelpCloseTimer = undefined
}

const closeNodataHelp = (restoreFocus = false) => {
  cancelNodataHelpClose()
  nodataHelpOpen.value = false
  nodataHelpPosition.value.ready = false
  if (restoreFocus) void nextTick(() => nodataHelpTrigger.value?.focus())
}

const openNodataHelp = async () => {
  cancelNodataHelpClose()
  nodataHelpOpen.value = true
  nodataHelpPosition.value.ready = false
  await nextTick()
  updateNodataHelpPosition()
}

const toggleNodataHelp = () => {
  if (nodataHelpOpen.value) closeNodataHelp()
  else void openNodataHelp()
}

const openNodataHelpFromHover = () => {
  if (window.matchMedia('(hover: hover) and (pointer: fine)').matches) void openNodataHelp()
}

const scheduleNodataHelpClose = () => {
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
  cancelNodataHelpClose()
  nodataHelpCloseTimer = setTimeout(() => closeNodataHelp(), 140)
}

const handleDocumentPointerDown = (event: PointerEvent) => {
  const target = event.target as Node | null
  if (!target || nodataHelpTrigger.value?.contains(target) || nodataHelpPopover.value?.contains(target)) return
  closeNodataHelp()
}

const handleDocumentKeydown = (event: KeyboardEvent) => {
  if (event.key !== 'Escape' || !nodataHelpOpen.value) return
  event.preventDefault()
  event.stopImmediatePropagation()
  closeNodataHelp(true)
}

watch(() => props.productKey, () => closeNodataHelp())
onMounted(() => {
  document.addEventListener('pointerdown', handleDocumentPointerDown)
  document.addEventListener('keydown', handleDocumentKeydown)
  window.addEventListener('resize', updateNodataHelpPosition)
  window.addEventListener('scroll', updateNodataHelpPosition, true)
})
onBeforeUnmount(() => {
  cancelNodataHelpClose()
  document.removeEventListener('pointerdown', handleDocumentPointerDown)
  document.removeEventListener('keydown', handleDocumentKeydown)
  window.removeEventListener('resize', updateNodataHelpPosition)
  window.removeEventListener('scroll', updateNodataHelpPosition, true)
})
const businessRange = /^(?:[<>]-?\d+(?:\.[1-9])?|-?\d+(?:\.[1-9])? - -?\d+(?:\.[1-9])?)$/
const classes = computed(() => [...(props.legend?.legend_classes ?? [])]
  .filter(item => businessRange.test(item.label))
  .sort((a, b) => a.order - b.order))
</script>

<style scoped lang="scss">
.paddy-legend { margin-top: 14px; }
.legend-heading { margin: 0; color: #d8f0ff; font-size: 16px; font-weight: 600; text-shadow: 0 0 8px rgba(124,197,235,.4); }
.legend-caption { display: flex; flex-wrap: wrap; align-items: baseline; gap: 5px 10px; margin-bottom: 10px; }
.legend-caption strong { color: #e7f5fc; font-size: 15px; font-weight: 600; }
.legend-caption span { color: #a9c9da; font-size: 13px; }
.legend-classes { display: grid; gap: 8px; list-style: none; padding: 0; margin: 0; }
.legend-classes li { display: flex; align-items: center; gap: 14px; min-height: 24px; }
.legend-nodata { display: flex; align-items: center; gap: 14px; min-height: 24px; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(216,240,255,.18); }
.legend-swatch { display: block; flex: 0 0 48px; width: 48px; height: 22px; border: 1px solid rgba(216,240,255,.4); border-radius: 0; }
.legend-swatch--nodata { background-color: #fff; background-image: linear-gradient(45deg, #d5dde2 25%, transparent 25%), linear-gradient(-45deg, #d5dde2 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #d5dde2 75%), linear-gradient(-45deg, transparent 75%, #d5dde2 75%); background-position: 0 0, 0 6px, 6px -6px, -6px 0; background-size: 12px 12px; }
.legend-range { color: #e2eff7; font-size: 14px; font-variant-numeric: tabular-nums; }
.legend-help-wrap { position: relative; display: inline-flex; }
.legend-help { display: inline-grid; width: 19px; height: 19px; place-items: center; padding: 0; border: 1px solid rgba(169,201,218,.62); border-radius: 50%; background: transparent; color: #c9e5f2; font-size: 11px; line-height: 1; cursor: pointer; }
.legend-help:focus-visible { outline: 1px solid #8fe0bd; outline-offset: 2px; }
.legend-help-popover { position: fixed; z-index: 2100; box-sizing: border-box; width: min(300px, calc(100vw - 24px)); padding: 9px 11px; border: 1px solid rgba(108,199,229,.56); border-radius: 5px; background: #0b2838; box-shadow: 0 8px 24px rgba(0,0,0,.28); color: #d8f0ff; font-size: 12px; line-height: 1.5; pointer-events: auto; }
.legend-status, .legend-service-error { margin: 8px 0 0; font-size: 12px; line-height: 1.5; color: #9fc3dc; }
.legend-service-error { color: #ffd09b; }
</style>
