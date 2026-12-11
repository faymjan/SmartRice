<template>
  <aside class="m3m-map-legend pointer-events-auto" aria-label="M3M 处方地图图例">
    <div class="m3m-map-legend__heading">
      <div><strong>处方施肥量</strong><span class="m3m-map-legend__sub">M3M · 主处方栅格</span></div>
      <select v-model="unit" aria-label="施肥量单位" :disabled="!legend?.kgMuAvailable">
        <option value="kg/亩">kg/亩</option><option value="kg/ha">kg/ha</option>
      </select>
    </div>
    <div v-if="legend" class="m3m-map-legend__levels">
      <div v-for="level in legend.levels" :key="level.id" class="m3m-map-legend__level">
        <span class="m3m-map-legend__swatch" :style="{ backgroundColor: level.color }" />
        <span class="m3m-map-legend__label">{{ level.label }}</span>
        <span class="m3m-map-legend__rate">{{ format(rateForUnit(level, unit)) }}</span>
      </div>
    </div>
    <div v-else class="m3m-map-legend__error">真实分级或有效栅格范围尚未发布；不展示模拟图例。</div>
    <p class="m3m-map-legend__inspect" role="status">{{ inspectText }}</p>
    <details class="m3m-map-legend__layers">
      <summary>图层控制</summary>
      <label><input type="checkbox" :checked="prescriptionVisible" @change="toggle('prescription', $event)" />处方结果</label>
      <label><input type="checkbox" :checked="sourceVisible" @change="toggle('source', $event)" />输入影像预览（波段 1 · 黑白）</label>
      <label><input type="checkbox" :checked="boundariesVisible" @change="toggle('boundaries', $event)" />田块边界</label>
      <label><input type="checkbox" :checked="labelsVisible" @change="toggle('labels', $event)" />田块标签</label>
      <label><input type="checkbox" :checked="basemapVisible" @change="toggle('basemap', $event)" />底图</label>
    </details>
  </aside>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import EventBus, { EventType, type PrescriptionRateInspectPayload } from '@/utils/event-bus'
import {
  extractM3MRateLegend, interpretM3MPixelRate, rateForUnit,
  type M3MRateUnit
} from '../utils/m3m-rate-legend.util'

const props = defineProps<{
  taskId: string
  summary?: Record<string, unknown> | null
  manifest?: Record<string, unknown> | null
  prescriptionVisible: boolean
  sourceVisible: boolean
}>()
const emit = defineEmits<{
  (event: 'toggle-prescription', visible: boolean): void
  (event: 'toggle-source', visible: boolean): void
}>()
const legend = computed(() => extractM3MRateLegend(props.summary, props.manifest))
const unit = ref<M3MRateUnit>('kg/亩')
const boundariesVisible = ref(true)
const labelsVisible = ref(false)
const basemapVisible = ref(true)
const inspection = ref<PrescriptionRateInspectPayload | null>(null)
const format = (rate: number | null) => rate === null ? '—' : rate.toFixed(2)

const inspectText = computed(() => {
  if (!legend.value?.validBounds) return '点击读值需已发布的真实有效栅格范围。'
  if (!inspection.value || inspection.value.taskId !== props.taskId) return '点击地图查看该位置的处方施肥量。'
  if (inspection.value.status === 'error') return '读值失败；未把错误当成零施肥。'
  if (inspection.value.status === 'nodata') return '此处无处方数据。'
  const interpreted = interpretM3MPixelRate(inspection.value.rawKgHa, legend.value)
  if (interpreted.kind !== 'rate') return '此处无处方数据。'
  const value = unit.value === 'kg/ha' ? interpreted.kgHa : interpreted.kgMu
  return value === null ? '当前位置的真实亩单位施肥量未发布。'
    : `当前位置处方施肥量：${format(value)} ${unit.value}`
})

const toggle = (kind: string, event: Event) => {
  const visible = (event.target as HTMLInputElement).checked
  if (kind === 'prescription') emit('toggle-prescription', visible)
  else if (kind === 'source') emit('toggle-source', visible)
  else if (kind === 'boundaries' || kind === 'labels') {
    if (kind === 'boundaries') boundariesVisible.value = visible
    else labelsVisible.value = visible
    EventBus.emit(EventType.PRESCRIPTION_FIELD_PRESENTATION,
      { boundariesVisible: boundariesVisible.value, labelsVisible: labelsVisible.value })
  } else if (kind === 'basemap') {
    basemapVisible.value = visible
    EventBus.emit(EventType.PRESCRIPTION_BASEMAP_VISIBLE, { visible })
  }
}
const onInspection = (payload: PrescriptionRateInspectPayload) => {
  if (payload.taskId === props.taskId) inspection.value = payload
}
EventBus.on(EventType.PRESCRIPTION_RATE_INSPECT, onInspection)
watch(() => props.taskId, () => { inspection.value = null; boundariesVisible.value = true; labelsVisible.value = false })
watch(legend, (published) => { unit.value = published?.kgMuAvailable ? 'kg/亩' : 'kg/ha' }, { immediate: true })
onBeforeUnmount(() => EventBus.off(EventType.PRESCRIPTION_RATE_INSPECT, onInspection))
</script>

<style scoped>
.m3m-map-legend { position:absolute;right:12px;bottom:68px;z-index:14;width:min(250px,calc(100% - 20px));max-height:calc(100% - 88px);overflow:auto;padding:12px;color:#ecf7ff;background:rgba(12,29,47,.94);border:1px solid #5a9dbd;border-radius:10px;box-shadow:0 10px 24px rgba(0,0,0,.32);font-size:12px;line-height:1.35; }
.m3m-map-legend__heading { display:flex;align-items:flex-start;justify-content:space-between;gap:8px;border-bottom:1px solid #4a7187;padding-bottom:8px; }
.m3m-map-legend__heading strong { display:block;font-size:14px; }
.m3m-map-legend__sub { display:block;color:#a5c6d9;font-size:11px;margin-top:2px; }
.m3m-map-legend__heading select { color:#e8f7ff;background:#1d4057;border:1px solid #678ba0;border-radius:4px;padding:2px; }
.m3m-map-legend__levels { display:grid;gap:5px;margin:10px 0; }
.m3m-map-legend__level { display:grid;grid-template-columns:18px 1fr auto;align-items:center;gap:8px; }
.m3m-map-legend__swatch { width:18px;height:13px;border:1px solid rgba(255,255,255,.3);border-radius:2px; }
.m3m-map-legend__label { min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap; }
.m3m-map-legend__rate { font-variant-numeric:tabular-nums;font-weight:600; }
.m3m-map-legend__inspect { min-height:30px;margin:9px 0;color:#e7d9a6; }
.m3m-map-legend__error { color:#f4b6a6;margin:10px 0; }
.m3m-map-legend__layers { border-top:1px solid #4a7187;padding-top:7px; }
.m3m-map-legend__layers summary { cursor:pointer;color:#b9dcf1; }
.m3m-map-legend__layers label { display:flex;align-items:center;gap:7px;margin-top:7px;cursor:pointer; }
.m3m-map-legend__layers input { accent-color:#35b9cf; }
@media (min-width:600px) and (max-width:1279px) { .m3m-map-legend { right:12px;bottom:16px;max-height:46%; } }
@media (max-width:599px) { .m3m-map-legend { top:12px;right:8px;bottom:auto;width:min(205px,calc(100% - 16px));max-height:min(38vh,320px);padding:8px;font-size:11px; } .m3m-map-legend__heading strong { font-size:12px; } .m3m-map-legend__inspect { min-height:24px; } }
</style>
