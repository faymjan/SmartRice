<template>
  <div
    class="add-field-root pointer-events-auto box-border flex h-full min-h-0 max-h-full w-[400px] max-w-full shrink-0 flex-col self-stretch p-3"
  >
    <ScreenSidePanelShell
      container-class="add-field-panel flex h-full min-h-0 max-h-full flex-1 flex-col overflow-hidden rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
      header-class="shrink-0 px-3 py-2"
      content-class="add-field-panel__content flex min-h-0 flex-1 flex-col overflow-hidden px-3 pb-3"
    >
      <template #header>
        <div class="flex items-center justify-between gap-2">
          <div class="panel-title flex min-w-0 items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
            <el-icon :size="16"><component :is="panelIcon" /></el-icon>
            <span>{{ panelTitle }}</span>
          </div>
          <el-tooltip content="收起" placement="bottom">
            <el-button
              circle
              size="small"
              class="panel-icon-btn"
              :icon="Close"
              @click="handleCloseButton"
            />
          </el-tooltip>
        </div>
      </template>

      <template #content>
        <div
          v-if="detailLoading"
          class="flex min-h-0 flex-1 items-center justify-center text-sm text-[#9fc3dc]"
        >
          田块信息加载中...
        </div>
        <template v-else>
        <div class="add-field-form flex min-h-0 flex-1 flex-col overflow-y-auto pr-1">
          <section class="form-section">
            <h3 class="form-section__title">基本信息</h3>
            <el-form label-position="top" class="add-field-el-form">
              <el-form-item label="田块名称：">
                <el-input v-model="form.name" clearable placeholder="请输入田块名称" />
              </el-form-item>
              <el-form-item label="田块编码：">
                <el-input v-model="form.code" clearable placeholder="请输入田块编码" />
              </el-form-item>
              <el-form-item label="田块范围：">
                <el-input
                  v-model="form.range"
                  type="textarea"
                  :rows="6"
                  resize="none"
                  placeholder="可填写 GeoJSON 或范围说明"
                />
                <div class="mt-2 flex shrink-0 w-full justify-end gap-2">
                  <el-button
                    size="small"
                    class="field-action-btn field-action-btn--primary"
                    @click="handleDrawFieldRange"
                  >
                    绘制范围
                  </el-button>
                  <el-button size="small" class="field-action-btn" @click="handleClearFieldRange">
                    清除范围
                  </el-button>
                </div>
              </el-form-item>
            </el-form>
          </section>

          <section class="form-section">
            <h3 class="form-section__title">养分信息</h3>
            <el-form label-position="top" class="add-field-el-form add-field-el-form--nutrient">
              <el-form-item class="nutrient-form-item--coords">
                <template #label>
                  <div class="nutrient-label-block">
                    <span>采样位置：</span>
                    <p class="nutrient-hint">经度、纬度（支持手动修改，默认为地块中心点）</p>
                  </div>
                </template>
                <div class="coords-row flex gap-2">
                  <el-input v-model="form.longitude" clearable placeholder="经度" class="min-w-0 flex-1" />
                  <el-input v-model="form.latitude" clearable placeholder="纬度" class="min-w-0 flex-1" />
                </div>
              </el-form-item>

              <el-form-item>
                <template #label>土壤 pH：</template>
                <el-input-number
                  v-model="form.ph"
                  class="nutrient-input-number w-full"
                  :controls="false"
                  :min="0"
                  :max="14"
                  :step="0.1"
                  :precision="2"
                  align="left"
                  placeholder="请输入"
                  :value-on-clear="null"
                >
                  <template #suffix>
                    <span class="nutrient-input-number__unit">pH</span>
                  </template>
                </el-input-number>
              </el-form-item>

              <el-form-item>
                <template #label>有机质：</template>
                <el-input-number
                  v-model="form.organicMatterGKg"
                  class="nutrient-input-number w-full"
                  :controls="false"
                  :min="0"
                  :step="0.01"
                  :precision="3"
                  align="left"
                  placeholder="请输入"
                  :value-on-clear="null"
                >
                  <template #suffix>
                    <span class="nutrient-input-number__unit">g/kg</span>
                  </template>
                </el-input-number>
              </el-form-item>

              <el-form-item>
                <template #label>速效钾：</template>
                <el-input-number
                  v-model="form.availableKMgKg"
                  class="nutrient-input-number w-full"
                  :controls="false"
                  :min="0"
                  :step="0.1"
                  :precision="2"
                  align="left"
                  placeholder="请输入"
                  :value-on-clear="null"
                >
                  <template #suffix>
                    <span class="nutrient-input-number__unit">mg/kg</span>
                  </template>
                </el-input-number>
              </el-form-item>

              <el-form-item>
                <template #label>有效磷含量：</template>
                <el-input-number
                  v-model="form.availablePMgKg"
                  class="nutrient-input-number w-full"
                  :controls="false"
                  :min="0"
                  :step="0.1"
                  :precision="2"
                  align="left"
                  placeholder="请输入"
                  :value-on-clear="null"
                >
                  <template #suffix>
                    <span class="nutrient-input-number__unit">mg/kg</span>
                  </template>
                </el-input-number>
              </el-form-item>

              <el-form-item>
                <template #label>全氮含量：</template>
                <el-input-number
                  v-model="form.totalNGKg"
                  class="nutrient-input-number w-full"
                  :controls="false"
                  :min="0"
                  :step="0.01"
                  :precision="3"
                  align="left"
                  placeholder="请输入"
                  :value-on-clear="null"
                >
                  <template #suffix>
                    <span class="nutrient-input-number__unit">g/kg</span>
                  </template>
                </el-input-number>
              </el-form-item>

              <el-form-item>
                <template #label>全钾含量：</template>
                <el-input-number
                  v-model="form.totalKGKg"
                  class="nutrient-input-number w-full"
                  :controls="false"
                  :min="0"
                  :step="0.01"
                  :precision="3"
                  align="left"
                  placeholder="请输入"
                  :value-on-clear="null"
                >
                  <template #suffix>
                    <span class="nutrient-input-number__unit">g/kg</span>
                  </template>
                </el-input-number>
              </el-form-item>
            </el-form>
          </section>
        </div>

        <div class="footer-actions mt-3 flex shrink-0 justify-end gap-2 border-t border-[#2f627e]/50 pt-3">
          <el-button size="small" class="field-action-btn" @click="handleReset">重置</el-button>
          <el-button
            size="small"
            class="field-action-btn field-action-btn--primary"
            :loading="submitting"
            @click="handleConfirm"
          >
            {{ isEditMode ? '保存' : '确认' }}
          </el-button>
        </div>
        </template>
      </template>
    </ScreenSidePanelShell>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { Close, Edit, Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import to from 'await-to-js'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import { createSoilField, getSoilFieldById, updateSoilField } from '@/api/business/soil-field'
import type { CreateSoilFieldParams, SoilField, SoilNutrient, UpdateSoilFieldParams } from '@/api/business/soil-field/types'
import { normalizeFieldId } from '@/utils/field-id'
import EventBus, {
  EventType,
  type DigitalPaddyFieldDrawResultPayload,
  type DigitalPaddyFieldVertexEditPayload
} from '@/utils/event-bus'

const props = defineProps<{
  /** 传入时为编辑模式 */
  fieldId?: string | null
}>()

const visible = defineModel<boolean>('visible', { default: true })

const emit = defineEmits<{
  (e: 'close'): void
}>()

const isEditMode = computed(() => Boolean(normalizeFieldId(props.fieldId)))
const panelTitle = computed(() => (isEditMode.value ? '编辑田块' : '新增田块'))
const panelIcon = computed(() => (isEditMode.value ? Edit : Plus))

function closePanel() {
  if (isEditMode.value) {
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP)
  }
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CANCEL)
  visible.value = false
  emit('close')
}

/** 收起面板：编辑模式下同步取消地图/侧栏田块选中 */
function handleCloseButton() {
  if (isEditMode.value) {
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
  }
  closePanel()
}

/** 地图绘制田块多边形范围 */
const handleDrawFieldRange = () => {
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_START, { mode: 'polygon' })
}

/** 清除已绘制预览与表单范围 */
const handleClearFieldRange = () => {
  form.range = ''
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR)
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP)
}

const startVertexEditFromForm = () => {
  if (!isEditMode.value) return
  const geojson = form.range.trim()
  if (!geojson) {
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP)
    return
  }
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_START, { geojson })
}

const onFieldDrawResult = (payload: DigitalPaddyFieldDrawResultPayload) => {
  if (!payload?.geojson) return
  form.range = payload.geojson
  startVertexEditFromForm()
}

const onVertexEditChange = (payload: DigitalPaddyFieldVertexEditPayload) => {
  if (!payload?.geojson) return
  form.range = payload.geojson
}

onMounted(() => {
  EventBus.on(EventType.DIGITAL_PADDY_FIELD_DRAW_RESULT, onFieldDrawResult)
  EventBus.on(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_CHANGE, onVertexEditChange)
})

onUnmounted(() => {
  EventBus.off(EventType.DIGITAL_PADDY_FIELD_DRAW_RESULT, onFieldDrawResult)
  EventBus.off(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_CHANGE, onVertexEditChange)
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP)
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CANCEL)
})

const submitting = ref(false)
const detailLoading = ref(false)
const cropType = ref('1')
let loadedSnapshot: ReturnType<typeof createEmptyForm> | null = null

const createEmptyForm = () => ({
  name: '',
  code: '',
  range: '',
  /** 采样位置（养分），与 SoilNutrient.longitude / latitude 对应 */
  longitude: '',
  latitude: '',
  ph: null as number | null,
  organicMatterGKg: null as number | null,
  availableKMgKg: null as number | null,
  availablePMgKg: null as number | null,
  totalNGKg: null as number | null,
  totalKGKg: null as number | null
})

const form = reactive(createEmptyForm())

const resetForm = () => {
  Object.assign(form, createEmptyForm())
  cropType.value = '1'
  loadedSnapshot = null
}

const cloneFormSnapshot = () => ({ ...form, ...createEmptyForm(), ...form })

const normalizeGeomText = (geom?: string): string => {
  if (!geom) return ''
  const text = geom.trim()
  if (!text) return ''
  try {
    const parsed = JSON.parse(text) as { type?: string; geometry?: unknown; coordinates?: unknown }
    if (parsed?.type === 'Feature' && parsed.geometry) {
      return JSON.stringify(parsed.geometry, null, 2)
    }
    if (parsed?.type && parsed.coordinates != null) {
      return JSON.stringify(parsed, null, 2)
    }
  } catch {
    // 非 JSON 原文保留
  }
  return text
}

const applyNutrientToForm = (nutrient?: SoilNutrient) => {
  if (!nutrient) return
  if (nutrient.longitude != null) form.longitude = String(nutrient.longitude)
  if (nutrient.latitude != null) form.latitude = String(nutrient.latitude)
  form.ph = nutrient.ph ?? null
  form.organicMatterGKg = nutrient.organicMatterGKg ?? null
  form.availableKMgKg = nutrient.availableKMgKg ?? null
  form.availablePMgKg = nutrient.availablePMgKg ?? null
  form.totalNGKg = nutrient.totalNGKg ?? null
  form.totalKGKg = nutrient.totalKGKg ?? null
}

const applyDetailToForm = (detail: SoilField) => {
  resetForm()
  cropType.value = String(detail.cropType ?? '1')
  form.name = String(detail.name ?? '').trim()
  form.code = String(detail.code ?? '').trim()
  form.range = normalizeGeomText(detail.geom)
  applyNutrientToForm(detail.nutrientList?.[0])
  loadedSnapshot = cloneFormSnapshot()
}

const loadFieldForEdit = async (fieldId: string) => {
  detailLoading.value = true
  try {
    const [err, res] = await to(getSoilFieldById(fieldId, { withNutrient: true }))
    const ok = res && (res.code === 200 || String(res.code) === '200')
    if (err || !ok || !res?.data) {
      const msg =
        (res as { msg?: string } | undefined)?.msg ||
        (err instanceof Error ? err.message : String(err ?? '')) ||
        '加载田块详情失败'
      ElMessage.error(msg)
      closePanel()
      return
    }
    applyDetailToForm(res.data)
    startVertexEditFromForm()
  } finally {
    detailLoading.value = false
  }
}

watch(
  () => props.fieldId,
  (id) => {
    const normalized = normalizeFieldId(id)
    if (normalized) {
      void loadFieldForEdit(normalized)
      return
    }
    resetForm()
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR)
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP)
  },
  { immediate: true }
)

const parseOptionalNumber = (raw: string): number | undefined => {
  const t = raw.trim()
  if (!t) return undefined
  const n = Number(t)
  return Number.isFinite(n) ? n : undefined
}

/** GeoJSON Polygon / MultiPolygon / Feature 等：取外环顶点均值作为近似中心（WGS84 经度、纬度） */
function centroidFromGeoJsonText(raw: string): { lng: number; lat: number } | null {
  const t = raw.trim()
  if (!t) return null
  let parsed: unknown
  try {
    parsed = JSON.parse(t) as unknown
  } catch {
    return null
  }

  const ringCentroid = (ring: unknown): { lng: number; lat: number } | null => {
    if (!Array.isArray(ring) || ring.length === 0) return null
    let sx = 0
    let sy = 0
    let n = 0
    for (const p of ring) {
      if (Array.isArray(p) && p.length >= 2 && typeof p[0] === 'number' && typeof p[1] === 'number') {
        sx += p[0]
        sy += p[1]
        n += 1
      }
    }
    if (!n) return null
    return { lng: sx / n, lat: sy / n }
  }

  const fromGeometry = (geom: { type?: string; coordinates?: unknown }): { lng: number; lat: number } | null => {
    if (!geom?.type || geom.coordinates == null) return null
    if (geom.type === 'Point' && Array.isArray(geom.coordinates) && geom.coordinates.length >= 2) {
      const [lng, lat] = geom.coordinates as number[]
      if (typeof lng === 'number' && typeof lat === 'number') return { lng, lat }
    }
    if (geom.type === 'Polygon') {
      const rings = geom.coordinates as unknown[]
      const outer = rings[0]
      return ringCentroid(outer)
    }
    if (geom.type === 'MultiPolygon') {
      const polys = geom.coordinates as unknown[]
      const first = polys?.[0] as unknown[] | undefined
      const outer = first?.[0]
      return ringCentroid(outer)
    }
    return null
  }

  const walk = (node: unknown): { lng: number; lat: number } | null => {
    if (!node || typeof node !== 'object') return null
    const o = node as Record<string, unknown>
    if (o.type === 'Feature' && o.geometry && typeof o.geometry === 'object') {
      return fromGeometry(o.geometry as { type?: string; coordinates?: unknown }) ?? walk(o.geometry)
    }
    if (o.type === 'FeatureCollection' && Array.isArray(o.features)) {
      for (const f of o.features) {
        const c = walk(f)
        if (c) return c
      }
    }
    if (o.type === 'GeometryCollection' && Array.isArray(o.geometries)) {
      for (const g of o.geometries as unknown[]) {
        const c = walk(g)
        if (c) return c
      }
    }
    return fromGeometry(node as { type?: string; coordinates?: unknown })
  }

  return walk(parsed)
}

/** 「田块范围」变更且经纬度仍为空时，尝试用 GeoJSON 填充近似中心点 */
watch(
  () => form.range,
  () => {
    if (form.longitude.trim() || form.latitude.trim()) return
    const c = centroidFromGeoJsonText(form.range)
    if (!c) return
    form.longitude = String(Number(c.lng.toFixed(6)))
    form.latitude = String(Number(c.lat.toFixed(6)))
  }
)

const pickNutrient = (v: number | null | undefined): number | undefined =>
  v != null && Number.isFinite(v) ? v : undefined

const buildNutrientPayload = (): SoilNutrient[] | undefined => {
  const n: SoilNutrient = {}
  const longitude = parseOptionalNumber(form.longitude)
  const latitude = parseOptionalNumber(form.latitude)
  const ph = pickNutrient(form.ph)
  const organicMatterGKg = pickNutrient(form.organicMatterGKg)
  const availableKMgKg = pickNutrient(form.availableKMgKg)
  const availablePMgKg = pickNutrient(form.availablePMgKg)
  const totalNGKg = pickNutrient(form.totalNGKg)
  const totalKGKg = pickNutrient(form.totalKGKg)
  if (longitude != null) n.longitude = longitude
  if (latitude != null) n.latitude = latitude
  if (ph != null) n.ph = ph
  if (organicMatterGKg != null) n.organicMatterGKg = organicMatterGKg
  if (availableKMgKg != null) n.availableKMgKg = availableKMgKg
  if (availablePMgKg != null) n.availablePMgKg = availablePMgKg
  if (totalNGKg != null) n.totalNGKg = totalNGKg
  if (totalKGKg != null) n.totalKGKg = totalKGKg
  return Object.keys(n).length ? [n] : undefined
}

const handleReset = () => {
  if (isEditMode.value && loadedSnapshot) {
    Object.assign(form, { ...loadedSnapshot })
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR)
    startVertexEditFromForm()
    return
  }
  resetForm()
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR)
  EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP)
}

const buildSubmitPayload = (): CreateSoilFieldParams => {
  const payload: CreateSoilFieldParams = {
    name: form.name.trim(),
    code: form.code.trim(),
    cropType: cropType.value,
    geom: form.range.trim() || undefined
  }
  const nutrientList = buildNutrientPayload()
  if (nutrientList?.length) {
    payload.nutrientList = nutrientList
  }
  return payload
}

const handleConfirm = async () => {
  const name = form.name.trim()
  const code = form.code.trim()
  if (!name) {
    ElMessage.warning('请填写田块名称')
    return
  }
  if (!code) {
    ElMessage.warning('请填写田块编码')
    return
  }

  const payload = buildSubmitPayload()
  const editId = normalizeFieldId(props.fieldId)

  submitting.value = true
  try {
    if (editId) {
      const [err, res] = await to(updateSoilField(editId, payload as UpdateSoilFieldParams))
      const ok = res && (res.code === 200 || String(res.code) === '200')
      if (err || !ok) {
        const msg =
          (res as { msg?: string } | undefined)?.msg ||
          (err instanceof Error ? err.message : String(err ?? '')) ||
          '更新失败'
        ElMessage.error(msg)
        return
      }
      ElMessage.success('田块已更新')
    } else {
      const [err, res] = await to(createSoilField(payload))
      const ok = res && (res.code === 200 || String(res.code) === '200')
      if (err || !ok) {
        const msg =
          (res as { msg?: string } | undefined)?.msg ||
          (err instanceof Error ? err.message : String(err ?? '')) ||
          '创建失败'
        ElMessage.error(msg)
        return
      }
      ElMessage.success('田块已创建')
    }
    EventBus.emit(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD)
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR)
    closePanel()
  } finally {
    submitting.value = false
  }
}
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

.form-section {
  & + & {
    margin-top: 14px;
    padding-top: 14px;
    border-top: 1px solid rgba(47, 98, 126, 0.45);
  }
}

.form-section__title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 600;
  color: #d8f0ff;
  letter-spacing: 0.3px;
  text-shadow: 0 0 8px rgba(124, 197, 235, 0.35);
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

.add-field-form {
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

  :deep(.add-field-el-form .el-form-item) {
    margin-bottom: 12px;
  }

  :deep(.add-field-el-form .el-form-item__label) {
    color: #d8f0ff;
    font-size: 13px;
    line-height: 1.35;
    margin-bottom: 4px;
  }

  :deep(.el-input__wrapper) {
    min-height: 34px;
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
    font-size: 13px;
  }

  :deep(.el-input__inner::placeholder) {
    color: #9fc3dc;
  }

  :deep(.el-textarea__inner) {
    min-height: 120px;
    background: rgba(12, 28, 42, 0.88);
    border: 1px solid rgba(47, 98, 126, 0.72);
    border-radius: var(--el-input-border-radius, 4px);
    color: #d7ebfb;
    font-size: 13px;
    box-shadow: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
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

  :deep(.el-textarea__inner:hover) {
    border-color: rgba(92, 170, 212, 0.72);
  }

  :deep(.el-textarea__inner:focus) {
    border-color: rgba(124, 197, 235, 0.95);
    box-shadow: 0 0 10px rgba(104, 183, 224, 0.22);
  }

  :deep(.el-textarea__inner::placeholder) {
    color: #9fc3dc;
  }

  :deep(.el-input__clear),
  :deep(.el-input__suffix-inner) {
    color: #8cc7e8;
  }

  :deep(.el-input__clear:hover) {
    color: #d7f0ff;
  }

  :deep(.nutrient-input-number) {
    width: 100%;
  }

  :deep(.nutrient-input-number .el-input__wrapper) {
    width: 100%;
  }

  :deep(.nutrient-input-number .el-input__inner) {
    text-align: left;
  }

  :deep(.nutrient-input-number .el-input__suffix-inner) {
    color: #9fc3dc;
    font-size: 12px;
    pointer-events: none;
  }
}

.nutrient-input-number__unit {
  font-size: 12px;
  color: #9fc3dc;
  white-space: nowrap;
}

.nutrient-label-block {
  display: flex;
  flex-direction: column;
  gap: 2px;
  line-height: 1.35;
}

.nutrient-hint {
  margin: 0;
  font-size: 11px;
  font-weight: 400;
  color: #9fc3dc;
  line-height: 1.4;
}

</style>
