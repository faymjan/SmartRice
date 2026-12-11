<template>
  <teleport to="body">
  <div
    ref="popupElRef"
    v-if="isVisible"
    class="map-popup pointer-events-auto"
    role="dialog"
    aria-labelledby="soil-field-map-popup-title"
    :data-field-id="String(props.id || '')"
    data-testid="soil-field-map-popup"
  >
    <span
      ref="popupArrowRef"
      class="popup-arrow"
    ></span>
    <button class="popup-close-btn" aria-label="关闭田块信息" type="button" @click.stop="handleClose">×</button>
    <div id="soil-field-map-popup-title" class="popup-header" ><span class="popup-title-icon" aria-hidden="true">⌖</span><span data-testid="field-display-number">田块 {{ fieldDisplayNumber(detail) }}</span><span v-if="cropTypeLabel !== '--'" class="crop-badge">{{ cropTypeLabel }}</span></div>

    <dl class="popup-main-grid">
      <div v-if="areaMuText !== '--'" class="main-item">
        <dt class="item-label">面积</dt>
        <dd class="item-value item-value--num">{{ areaMuText }}<small>亩</small></dd>
      </div>
      <div v-if="meaningfulFieldName" class="main-item">
        <dt class="item-label">田块名称</dt>
        <dd class="item-value">{{ meaningfulFieldName }}</dd>
      </div>
    </dl>

    <div class="popup-bottom-grid">
      <div class="metrics-column">
        <div v-if="nutrientOptions.length" class="nutrient-select-row">
          <span class="nutrient-select-label">采样点</span>
          <el-select
            v-model="selectedNutrientId"
            class="nutrient-select"
            placeholder="请选择采样点"
            :disabled="!nutrientOptions.length"
            size="small"
            :options="nutrientOptions"
            :props="nutrientOptionProps"
            popper-class="soil-nutrient-select-popper"
            fit-input-width
            effect="dark"
          >
          </el-select>
        </div>
        <div class="nutrient-metrics-body">
          <div v-if="selectedNutrient?.primarySample" class="nutrient-provenance" data-testid="primary-soil-provenance" :data-assignment-type="selectedNutrient.assignmentType" :data-sample-id="selectedNutrient.id">
            {{ selectedNutrient.assignmentType === 'IN_FIELD_MEASURED' ? '田块内实测' : '真实样本再分配' }}
          </div>
          <div v-if="showNutrientEmptyHint" class="nutrient-empty-hint">
            该田块暂无已绑定土壤采样点
          </div>
          <template v-else-if="selectedNutrient">
            <div v-if="nutrientInfo.k" class="metric-row"><span class="metric-key">K</span><span class="metric-text">速效钾含量 {{ nutrientInfo.k }}</span></div>
            <div v-if="nutrientInfo.p" class="metric-row"><span class="metric-key">P</span><span class="metric-text">有效磷含量 {{ nutrientInfo.p }}</span></div>
            <div v-if="nutrientInfo.ph" class="metric-row"><span class="metric-key">pH</span><span class="metric-text">pH 值 {{ nutrientInfo.ph }}</span></div>
            <div v-if="nutrientInfo.n" class="metric-row"><span class="metric-key">N</span><span class="metric-text">全氮含量 {{ nutrientInfo.n }}</span></div>
          </template>
        </div>
      </div>
      <div class="geo-column">
        <div v-if="lngLatText !== '--/--'" class="geo-title">采样点经纬度</div>
        <div v-if="lngLatText !== '--/--'" class="geo-value"><span v-for="coordinate in lngLatText.split('/')" :key="coordinate">{{ coordinate }}</span></div>
        <div v-if="detail?.detailPageUrl" class="qr-box">
          <img
            v-if="qrDataUrl"
            class="qr-image"
            :src="qrDataUrl"
            alt="田块详情二维码"
          />
          <div v-else class="qr-placeholder">{{ qrPlaceholderText }}</div>
        </div>
      </div>
    </div>

    <div class="prescription-actions">
      <span class="prescription-actions__label">生成处方</span>
      <button type="button" data-testid="field-to-uav-prescription" @click.stop="openPrescription('uav')">
        无人机影像处方
      </button>
      <button type="button" data-testid="field-to-satellite-prescription" @click.stop="openPrescription('satellite')">
        卫星遥感处方
      </button>
    </div>

    <div class="map-popup-loading" :class="{ 'is-visible': loading }">详情加载中...</div>
  </div>
  </teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Cartesian2,
  Cartesian3,
  Color,
  HeightReference,
  HorizontalOrigin,
  LabelStyle,
  VerticalOrigin
} from 'cesium'
import to from 'await-to-js'
import QRCode from 'qrcode'
import { getScreenFieldDetail } from '@/api/business/screen'
import type { ScreenFieldDetail, ScreenSoilNutrient } from '@/api/business/screen/types'
import { appLogger } from '@/utils/logger'
import { normalizeFieldId } from '@/utils/field-id'
import { fieldDisplayNumber } from '@/utils/field-display'
import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer'
import { useRouter } from 'vue-router'

const props = defineProps<{
  id?: number | string | null
}>()
const emit = defineEmits<{
  (e: 'close'): void
}>()

const { getScreenViewer, getFieldPopupAnchor } = useScreenCesiumViewer()
const router = useRouter()

const loading = ref(false)
const detail = ref<ScreenFieldDetail | null>(null)
const qrDataUrl = ref('')
const qrError = ref(false)
const popupElRef = ref<HTMLElement | null>(null)
const popupArrowRef = ref<HTMLElement | null>(null)
const popupPositionScratch = new Cartesian2()
let preRenderHandler: (() => void) | null = null
const isVisible = computed(() => Boolean(props.id))
const requestSeq = ref(0)
const selectedNutrientId = ref<string | null>(null)
const nutrientMarkerIdsRef = ref<string[]>([])
const markerBlinkTimerRef = ref<number | null>(null)
const markerStopTimerRef = ref<number | null>(null)
const highlightedMarkerIdRef = ref<string | null>(null)

const markerBasePixelSize = 10
const markerHighlightPixelSize = 18
const markerBaseColor = Color.fromCssColorString('#34E2FF').withAlpha(0.95)
const markerHighlightColor = Color.fromCssColorString('#7EF8FF').withAlpha(1)

const fetchDetail = async (id: number | string | null | undefined) => {
  requestSeq.value += 1
  const currentSeq = requestSeq.value
  if (!id) {
    detail.value = null
    loading.value = false
    return
  }
  loading.value = true
  qrDataUrl.value = ''
  qrError.value = false
  const [err, res] = await to(getScreenFieldDetail(id, { withNutrient: true, withGeom: false }))
  if (currentSeq !== requestSeq.value) return
  loading.value = false
  if (err || !res || String(res.code) !== '200') {
    appLogger.error('SoilFieldMapPopup getScreenFieldDetail failed::', err || res?.msg)
    detail.value = {
      id: normalizeFieldId(id) ?? undefined,
      name: '田块详情获取失败'
    }
    return
  }
  detail.value = (res.data || null) as ScreenFieldDetail | null
}

const generateQrCode = async (url: string) => {
  qrDataUrl.value = ''
  qrError.value = false
  if (!url) {
    qrError.value = true
    return
  }
  const [err, dataUrl] = await to(
    QRCode.toDataURL(url, {
      width: 86,
      margin: 1,
      color: {
        dark: '#0a2238',
        light: '#e8f8ff'
      }
    })
  )
  if (err || !dataUrl) {
    appLogger.error('SoilFieldMapPopup QR generate failed::', err)
    qrError.value = true
    return
  }
  qrDataUrl.value = dataUrl
}

watch(
  () => detail.value?.detailPageUrl,
  (url) => {
    if (!url) {
      qrDataUrl.value = ''
      qrError.value = false
      return
    }
    generateQrCode(url)
  }
)

const qrPlaceholderText = computed(() => {
  if (loading.value) return '生成中…'
  if (qrError.value) return '二维码生成失败'
  if (!detail.value?.detailPageUrl) return '暂无链接'
  return '二维码'
})

watch(
  () => props.id,
  (id) => {
    fetchDetail(id)
  },
  { immediate: true }
)

const updatePopupPosition = () => {
  const viewer = getScreenViewer()
  const anchor = getFieldPopupAnchor()
  const popupEl = popupElRef.value
  const arrowEl = popupArrowRef.value
  if (!viewer || !anchor || !popupEl || !props.id) return

  const canvasPosition = viewer.scene.cartesianToCanvasCoordinates(anchor, popupPositionScratch)
  if (!canvasPosition) return
  const rect = viewer.scene.canvas.getBoundingClientRect()
  const popupWidth = popupEl.offsetWidth || 330
  const popupHeight = popupEl.offsetHeight || 230
  const margin = 12

  let left = rect.left + canvasPosition.x - popupWidth / 2
  left = Math.max(margin, Math.min(left, window.innerWidth - popupWidth - margin))

  let top = rect.top + canvasPosition.y - popupHeight - margin
  let isBelowAnchor = false
  if (top < margin) {
    top = rect.top + canvasPosition.y + margin
    isBelowAnchor = true
  }
  top = Math.max(margin, Math.min(top, window.innerHeight - popupHeight - margin))

  const anchorX = rect.left + canvasPosition.x
  const anchorY = rect.top + canvasPosition.y
  // If vertical clamping covers the target, prefer the free side of the map.
  if (anchorY >= top && anchorY <= top + popupHeight) {
    if (anchorX + margin + popupWidth <= window.innerWidth - margin) left = anchorX + margin
    else if (anchorX - margin - popupWidth >= margin) left = anchorX - margin - popupWidth
  }
  popupEl.dataset.anchorX = String(anchorX)
  popupEl.dataset.anchorY = String(anchorY)
  const rawArrowLeft = anchorX - left
  const arrowLeftPx = Math.max(18, Math.min(rawArrowLeft, popupWidth - 18))

  popupEl.style.left = `${left}px`
  popupEl.style.top = `${top}px`
  if (arrowEl) {
    arrowEl.style.left = `${arrowLeftPx}px`
    arrowEl.classList.toggle('popup-arrow--top', isBelowAnchor)
  }
}

const unbindPreRender = () => {
  const viewer = getScreenViewer()
  if (viewer && preRenderHandler) {
    viewer.scene.preRender.removeEventListener(preRenderHandler)
  }
  preRenderHandler = null
}

const bindPreRender = () => {
  unbindPreRender()
  const viewer = getScreenViewer()
  if (!viewer) return
  preRenderHandler = updatePopupPosition
  viewer.scene.preRender.addEventListener(preRenderHandler)
  nextTick(() => updatePopupPosition())
}

onMounted(() => {
  bindPreRender()
})

watch(
  () => props.id,
  () => {
    nextTick(() => {
      bindPreRender()
      updatePopupPosition()
    })
  }
)

const cropTypeLabel = computed(() => {
  const label = String(detail.value?.cropTypeLabel ?? '').trim()
  if (label) return label
  const value = String(detail.value?.cropType ?? '')
  const labelMap: Record<string, string> = {
    '1': '水稻',
    '2': '小麦',
    '3': '玉米'
  }
  return labelMap[value] || (value || '--')
})

const meaningfulFieldName = computed(() => {
  const name = String(detail.value?.name || '').trim()
  const display = fieldDisplayNumber(detail.value)
  // Imported location-prefixed identifiers (e.g. 崇明区-0010) add no name information.
  const identifier = name.replace(/^(?:田块|编号)[：:\s]*/, '').replace(/^.*[-_－](?=\d+$)/, '').replace(/^0+(?=\d)/, '')
  if (!name || identifier === display) return ''
  return name
})

const areaMuText = computed(() => {
  const areaMu = String(detail.value?.areaMu ?? '').trim()
  if (areaMu) return areaMu
  const areaM2 = Number(detail.value?.area ?? 0)
  if (!Number.isFinite(areaM2) || areaM2 <= 0) return '--'
  return (areaM2 / 666.6667).toFixed(2)
})

const nutrientList = computed<ScreenSoilNutrient[]>(() => {
  const list = detail.value?.nutrientList
  return Array.isArray(list) ? list : []
})

/** 仅在详情已加载且无已绑定采样点时显示真实业务提示；加载中不渲染空指标行。 */
const showNutrientEmptyHint = computed(
  () => !loading.value && nutrientList.value.length === 0 && detail.value != null
)

const clearNutrientMarkers = () => {
  stopMarkerHighlight()
  const viewer = getScreenViewer()
  if (!viewer || !nutrientMarkerIdsRef.value.length) {
    nutrientMarkerIdsRef.value = []
    return
  }
  nutrientMarkerIdsRef.value.forEach((entityId) => {
    const entity = viewer.entities.getById(entityId)
    if (entity) {
      viewer.entities.remove(entity)
    }
  })
  nutrientMarkerIdsRef.value = []
}

const buildNutrientMarkerId = (item: ScreenSoilNutrient, index: number) => {
  const fieldId = detail.value?.id ?? 'unknown'
  const pointId = item.id ?? item.rawNo ?? index
  return `soil-field-nutrient-${fieldId}-${pointId}`
}

const stopMarkerHighlight = () => {
  if (markerBlinkTimerRef.value != null) {
    window.clearInterval(markerBlinkTimerRef.value)
    markerBlinkTimerRef.value = null
  }
  if (markerStopTimerRef.value != null) {
    window.clearTimeout(markerStopTimerRef.value)
    markerStopTimerRef.value = null
  }
  const viewer = getScreenViewer()
  const markerId = highlightedMarkerIdRef.value
  if (viewer && markerId) {
    const entity = viewer.entities.getById(markerId)
    if (entity?.point) {
      entity.point.pixelSize = markerBasePixelSize as any
      entity.point.color = markerBaseColor as any
    }
  }
  highlightedMarkerIdRef.value = null
}

const highlightMarkerOnce = (entityId: string) => {
  const viewer = getScreenViewer()
  if (!viewer) return
  const entity = viewer.entities.getById(entityId)
  if (!entity?.point) return

  stopMarkerHighlight()
  highlightedMarkerIdRef.value = entityId
  let bright = true
  entity.point.pixelSize = markerHighlightPixelSize as any
  entity.point.color = markerHighlightColor as any

  markerBlinkTimerRef.value = window.setInterval(() => {
    const currentEntity = viewer.entities.getById(entityId)
    if (!currentEntity?.point) return
    bright = !bright
    currentEntity.point.pixelSize = (bright ? markerHighlightPixelSize : markerBasePixelSize + 2) as any
    currentEntity.point.color = (bright
      ? markerHighlightColor
      : Color.fromCssColorString('#34E2FF').withAlpha(0.45)) as any
  }, 150)

  markerStopTimerRef.value = window.setTimeout(() => {
    stopMarkerHighlight()
  }, 1000)
}

const renderNutrientMarkers = () => {
  const viewer = getScreenViewer()
  clearNutrientMarkers()
  if (!viewer || !isVisible.value || !nutrientList.value.length) return

  nutrientList.value.forEach((item, index) => {
    const lng = Number(item.longitude)
    const lat = Number(item.latitude)
    if (!Number.isFinite(lng) || !Number.isFinite(lat)) return

    const entityId = buildNutrientMarkerId(item, index)
    const pointLabel =
      item.rawNo != null && String(item.rawNo).trim() !== ''
        ? `采样点${String(item.rawNo).trim()}`
        : `采样点${index + 1}`
    viewer.entities.add({
      id: entityId,
      position: Cartesian3.fromDegrees(lng, lat),
      point: {
        pixelSize: 10,
        color: Color.fromCssColorString('#34E2FF').withAlpha(0.95),
        outlineColor: Color.fromCssColorString('#E9FBFF').withAlpha(0.96),
        outlineWidth: 2,
        heightReference: HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      },
      label: {
        text: pointLabel,
        font: 'bold 13px "Microsoft YaHei",sans-serif',
        fillColor: Color.fromCssColorString('#D8F4FF'),
        style: LabelStyle.FILL_AND_OUTLINE,
        outlineColor: Color.fromCssColorString('#083047').withAlpha(0.96),
        outlineWidth: 2,
        horizontalOrigin: HorizontalOrigin.CENTER,
        verticalOrigin: VerticalOrigin.BOTTOM,
        pixelOffset: new Cartesian2(0, -24),
        showBackground: true,
        backgroundColor: Color.fromCssColorString('#0D3147').withAlpha(0.72),
        heightReference: HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      }
    })
    nutrientMarkerIdsRef.value.push(entityId)
  })
}

const nutrientOptionProps = {
  value: 'value',
  label: 'label',
  disabled: 'disabled'
}

const nutrientOptions = computed(() => {
  return nutrientList.value.map((item, index) => {
    const pointCode = item.rawNo ?? item.id ?? index + 1
    const lng = Number(item.longitude)
    const lat = Number(item.latitude)
    const hasLngLat = Number.isFinite(lng) && Number.isFinite(lat)
    return {
      value: item.id ?? String(item.rawNo ?? index + 1),
      label: hasLngLat
        ? `点位${pointCode}（${lng.toFixed(5)}, ${lat.toFixed(5)}）`
        : `点位${pointCode}`
    }
  })
})

const selectedNutrient = computed<ScreenSoilNutrient | null>(() => {
  const id = selectedNutrientId.value
  if (id == null) return nutrientList.value[0] || null
  return nutrientList.value.find((item) => item.id === id) || nutrientList.value[0] || null
})

const getSelectedNutrientMarkerId = () => {
  const nutrient = selectedNutrient.value
  if (!nutrient) return null
  const index = nutrientList.value.findIndex((item) => item.id === nutrient.id)
  if (index < 0) return null
  return buildNutrientMarkerId(nutrient, index)
}

watch(
  nutrientList,
  (list) => {
    if (!list.length) {
      selectedNutrientId.value = null
      return
    }
    const currentExists = list.some((item) => item.id === selectedNutrientId.value)
    if (!currentExists) {
      selectedNutrientId.value = list[0].id ?? null
    }
  },
  { immediate: true }
)

watch(
  () => [props.id, isVisible.value, nutrientList.value.length],
  () => {
    renderNutrientMarkers()
  },
  { immediate: true }
)

watch(
  () => [selectedNutrientId.value, nutrientList.value.length, isVisible.value],
  () => {
    if (!isVisible.value) return
    const markerId = getSelectedNutrientMarkerId()
    if (!markerId) return
    nextTick(() => {
      highlightMarkerOnce(markerId)
    })
  }
)

const formatNutrientValue = (value: unknown, unit = '') => {
  if (value == null || String(value).trim() === '') return ''
  const num = Number(value)
  if (!Number.isFinite(num)) return ''
  return `${num}${unit}`
}

const nutrientInfo = computed(() => {
  const nutrient = selectedNutrient.value
  if (!nutrient) {
    return {
      k: '--',
      p: '--',
      ph: '--',
      n: '--'
    }
  }
  return {
    k: formatNutrientValue(nutrient.availableKMgKg, 'mg/kg'),
    p: formatNutrientValue(nutrient.availablePMgKg, 'mg/kg'),
    ph: formatNutrientValue(nutrient.ph),
    n: formatNutrientValue(nutrient.totalNGKg, 'g/kg')
  }
})

const lngLatText = computed(() => {
  const nutrient = selectedNutrient.value
  const pointLng = Number(nutrient?.longitude)
  const pointLat = Number(nutrient?.latitude)
  if (Number.isFinite(pointLng) && Number.isFinite(pointLat)) {
    return `${pointLng.toFixed(5)}/${pointLat.toFixed(5)}`
  }
  const repLng = Number(detail.value?.repLongitude)
  const repLat = Number(detail.value?.repLatitude)
  if (Number.isFinite(repLng) && Number.isFinite(repLat)) {
    return `${repLng.toFixed(5)}/${repLat.toFixed(5)}`
  }
  return '--/--'
})

onBeforeUnmount(() => {
  stopMarkerHighlight()
  clearNutrientMarkers()
  unbindPreRender()
})

const handleClose = () => {
  stopMarkerHighlight()
  clearNutrientMarkers()
  emit('close')
}

const openPrescription = (workflow: 'uav' | 'satellite') => {
  const fieldId = detail.value?.id || props.id
  if (!fieldId) return
  const routeName = workflow === 'satellite' ? 'SatellitePrescription' : 'UavPrescription'
  void router.push({
    name: routeName,
    query: {
      fieldId: String(fieldId),
      fieldName: detail.value?.name || undefined
    }
  })
  handleClose()
}
</script>

<style scoped lang="scss">
.map-popup {
  position: fixed;
  left: 0;
  top: 0;
  z-index: 1300;
  width: min(400px, calc(100vw - 24px));
  max-height: calc(100vh - 24px);
  box-sizing: border-box;
  overflow: auto;
  border-radius: 14px;
  border: 1px solid rgba(129, 195, 214, .34);
  background: rgba(10, 28, 40, .96);
  box-shadow: 0 12px 32px rgba(0, 10, 18, .36), 0 0 16px rgba(47, 184, 203, .08), inset 0 1px 0 rgba(207, 242, 250, .06);
  padding: 18px;
  color: #dcebf2;
  backdrop-filter: blur(12px);
  animation: field-popup-appear 180ms ease-out;

  .popup-header { display: flex; align-items: center; gap: 9px; padding-right: 26px; margin-bottom: 17px; font-size: 18px; font-weight: 600; line-height: 26px; font-variant-numeric: tabular-nums; }
  .popup-title-icon { color: #83cbd6; font-size: 22px; font-weight: 400; }
  .crop-badge { font-size: 11px; font-weight: 400; line-height: 22px; color: #b5dfce; margin-left: 3px; }
  .popup-close-btn { position: absolute; right: 12px; top: 12px; width: 28px; height: 28px; border: 0; border-radius: 6px; background: transparent; color: #abc6d2; font-size: 22px; cursor: pointer; }
  .popup-close-btn:hover, .popup-close-btn:focus-visible { color: #fff; background: rgba(150, 213, 230, .1); outline-color: #8dcbd7; }
  .popup-arrow { display: none; }
  .popup-main-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin: 0 0 16px; padding-bottom: 15px; border-bottom: 1px solid rgba(160, 204, 218, .14); }
  .main-item { min-width: 0; }
  .item-label { font-size: 12px; color: #afc4ce; line-height: 20px; }
  .item-value { margin: 4px 0 0; color: #e8f2f7; font-size: 15px; line-height: 24px; overflow-wrap: anywhere; }
  .item-value--num { font-size: 23px; font-weight: 600; font-variant-numeric: tabular-nums; }
  .item-value small { margin-left: 6px; font-size: 12px; font-weight: 400; color: #b6ced8; }
  .popup-bottom-grid { display: grid; grid-template-columns: minmax(0, 1fr) 108px; gap: 15px; }
  .metrics-column { min-width: 0; }
  .nutrient-select-row { display: flex; align-items: center; gap: 7px; margin-bottom: 8px; }
  .nutrient-select-label { flex: 0 0 auto; color: #afc4ce; font-size: 12px; }
  .nutrient-select { min-width: 0; flex: 1; }
  .nutrient-select :deep(.el-select__wrapper) { min-height: 28px; background: rgba(30, 58, 72, .75); box-shadow: inset 0 0 0 1px rgba(130, 185, 205, .25); border-radius: 6px; }
  .nutrient-select :deep(.el-select__selected-item), .nutrient-select :deep(.el-select__placeholder) { color: #dcebf2; font-size: 11px; }
  .nutrient-select :deep(.el-select__caret) { color: #a7c6d3; }
  .nutrient-metrics-body { display: flex; flex-direction: column; gap: 8px; }
  .nutrient-provenance { color: #a9d3c8; font-size: 11px; line-height: 18px; margin-bottom: 2px; }
  .nutrient-empty-hint { color: #afc4ce; font-size: 12px; line-height: 1.5; }
  .metric-row { display: flex; align-items: baseline; gap: 7px; min-height: 20px; }
  .metric-key { width: 19px; flex: 0 0 19px; font-size: 11px; color: #8fc0cb; }
  .metric-text { color: #d5e4ec; font-size: 12px; line-height: 20px; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
  .geo-column { display: flex; flex-direction: column; align-items: center; gap: 6px; border-left: 1px solid rgba(160, 204, 218, .12); padding-left: 12px; }
  .geo-title { color: #afc4ce; font-size: 11px; }
  .geo-value { color: #d5e4ec; font-size: 11px; line-height: 17px; text-align: center; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
  .geo-value span { display: block; white-space: nowrap; }
  .qr-box, .qr-image, .qr-placeholder { width: 78px; height: 78px; }
  .qr-box { margin-top: 3px; }
  .qr-image { object-fit: contain; border: 4px solid #e8f8ff; border-radius: 5px; box-sizing: border-box; }
  .qr-placeholder { display: grid; place-items: center; font-size: 11px; color: #afc4ce; }
  .prescription-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 16px; padding-top: 13px; border-top: 1px solid rgba(160, 204, 218, .14); }
  .prescription-actions__label { display: none; }
  .prescription-actions button { min-height: 32px; border: 1px solid rgba(119, 183, 202, .28); border-radius: 6px; background: rgba(37, 79, 94, .28); color: #d5e8f0; font-size: 12px; cursor: pointer; transition: background 160ms ease; }
  .prescription-actions button:hover { background: rgba(51, 108, 122, .42); }
  .map-popup-loading { display: none; color: #afc4ce; font-size: 12px; margin-top: 8px; }
  .map-popup-loading.is-visible { display: block; }
}
@keyframes field-popup-appear { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
@media (prefers-reduced-motion: reduce) { .map-popup { animation: none; } .map-popup button { transition: none; } }
@media (max-width: 420px) {
  .map-popup { padding: 15px; border-radius: 12px; }
  .map-popup .popup-header { margin-bottom: 11px; }
  .map-popup .popup-main-grid { margin-bottom: 12px; padding-bottom: 11px; }
  .map-popup .popup-bottom-grid { grid-template-columns: minmax(0, 1fr) 94px; gap: 10px; }
  .map-popup .nutrient-metrics-body { gap: 6px; }
  .map-popup .prescription-actions { margin-top: 12px; padding-top: 10px; }
}
@media (max-width: 340px) {
  .map-popup .popup-main-grid { grid-template-columns: 1fr; }
  .map-popup .popup-bottom-grid { grid-template-columns: 1fr; }
  .map-popup .geo-column { flex-direction: row; border-left: 0; padding: 0; }
}
</style>

