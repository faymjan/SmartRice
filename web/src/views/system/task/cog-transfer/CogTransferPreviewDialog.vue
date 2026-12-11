<template>
  <el-dialog
    :model-value="visible"
    title="COG 预览"
    fullscreen
    destroy-on-close
    class="cog-preview-dialog"
    @update:model-value="emitVisible"
    @opened="onOpened"
    @closed="onClosed"
  >
    <div class="preview-layout">
      <aside class="preview-side">
        <section class="side-block">
          <h3 class="side-title">任务信息</h3>
          <dl class="meta-list">
            <div v-for="row in taskMetaRows" :key="row[0]" class="meta-row">
              <dt>{{ row[0] }}</dt>
              <dd :title="row[1]">{{ row[1] }}</dd>
            </div>
          </dl>
        </section>

        <section class="side-block">
          <h3 class="side-title">渲染设置</h3>
          <el-form label-position="top" size="small" class="render-form">
            <el-form-item label="渲染模式">
              <el-select v-model="renderMode" class="w-full" @change="onRenderSettingsChange">
                <el-option value="rgb" label="真彩 convertToRGB（前 3 波段）" />
                <el-option value="multi" label="多波段 RGB 组合" />
                <el-option value="single" label="单波段伪彩色" />
              </el-select>
            </el-form-item>

            <template v-if="renderMode === 'single'">
              <el-form-item label="波段">
                <el-input-number
                  v-model="singleBand"
                  :min="1"
                  :max="maxBand"
                  controls-position="right"
                  class="w-full"
                  @change="onRenderSettingsChange"
                />
              </el-form-item>
              <el-form-item label="色带">
                <el-select v-model="rampId" class="w-full" @change="onRenderSettingsChange">
                  <el-option v-for="r in rampPresets" :key="r.id" :value="r.id" :label="r.label" />
                </el-select>
              </el-form-item>
            </template>

            <template v-else-if="renderMode === 'multi'">
              <div class="band-row">
                <el-form-item label="R">
                  <el-input-number
                    v-model="bandR"
                    :min="1"
                    :max="maxBand"
                    controls-position="right"
                    @change="onRenderSettingsChange"
                  />
                </el-form-item>
                <el-form-item label="G">
                  <el-input-number
                    v-model="bandG"
                    :min="1"
                    :max="maxBand"
                    controls-position="right"
                    @change="onRenderSettingsChange"
                  />
                </el-form-item>
                <el-form-item label="B">
                  <el-input-number
                    v-model="bandB"
                    :min="1"
                    :max="maxBand"
                    controls-position="right"
                    @change="onRenderSettingsChange"
                  />
                </el-form-item>
              </div>
            </template>

            <el-form-item>
              <el-button type="primary" class="w-full" :loading="loading" @click="reload(true)">
                重新加载
              </el-button>
            </el-form-item>
          </el-form>
          <p class="hint">切换模式 / 波段 / 色带会重新 fromUrl（TIP 无热更新 API）</p>
          <p v-if="statusText" class="status" :data-kind="statusKind">{{ statusText }}</p>
        </section>

        <section class="side-block">
          <h3 class="side-title">图层元数据</h3>
          <dl class="meta-list">
            <div v-for="row in providerMetaRows" :key="row[0]" class="meta-row">
              <dt>{{ row[0] }}</dt>
              <dd :title="row[1]">{{ row[1] }}</dd>
            </div>
          </dl>
        </section>
      </aside>

      <main ref="mapHostRef" class="preview-map" />
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import {
  Ellipsoid,
  EllipsoidTerrainProvider,
  ImageryLayer,
  type ImageryProvider,
  Math as CesiumMath,
  Rectangle,
  SceneMode,
  Viewer
} from 'cesium'
import { TIFFImageryProvider } from '@/vendor/tiff-imagery-provider'
import { loadTdtLayers } from '@/components/ViewerMap/utils'
import type { CogTransferTask } from '@/api/business/prescription-task/types'
import { getToken } from '@/utils/auth'
import { appLogger } from '@/utils/logger'

type RenderMode = 'single' | 'multi' | 'rgb'

type RampPreset = {
  id: string
  label: string
  single: Record<string, unknown>
}

const props = defineProps<{
  visible: boolean
  task: CogTransferTask | null
}>()

const emit = defineEmits<{
  (e: 'update:visible', v: boolean): void
}>()

const mapHostRef = ref<HTMLElement | null>(null)
const loading = ref(false)
const statusText = ref('')
const statusKind = ref<'info' | 'loading' | 'error' | 'warn'>('info')

const renderMode = ref<RenderMode>('rgb')
const singleBand = ref(1)
const bandR = ref(1)
const bandG = ref(2)
const bandB = ref(3)
const rampId = ref('viridis')
const maxBand = ref(4)
const providerMetaRows = ref<Array<[string, string]>>([])

let viewer: Viewer | null = null
let tipLayer: ImageryLayer | null = null
let tipProvider: InstanceType<typeof TIFFImageryProvider> | null = null
let hasFlown = false

const rampPresets: RampPreset[] = [
  { id: 'greys', label: '灰度 greys', single: { colorScale: 'greys', type: 'continuous' } },
  { id: 'earth', label: '地形 earth', single: { colorScale: 'earth', type: 'continuous' } },
  { id: 'viridis', label: 'Viridis', single: { colorScale: 'viridis', type: 'continuous' } },
  { id: 'turbo', label: 'Turbo', single: { colorScale: 'turbo', type: 'continuous' } },
  { id: 'rainbow', label: 'Rainbow', single: { colorScale: 'rainbow', type: 'continuous' } }
]

const taskMetaRows = computed(() => {
  const t = props.task
  if (!t) return [] as Array<[string, string]>
  return [
    ['处方任务 ID', String(t.prescriptionTaskId ?? '-')],
    ['COG 任务 ID', String(t.id ?? '-')],
    ['状态', String(t.status ?? '-')],
    ['坐标系', String(t.crs ?? '-')],
    ['尺寸', t.width ? `${t.width} × ${t.height}` : '-'],
    ['COG 大小', formatBytes(t.cogSize)],
    ['bbox', String(t.bbox ?? '-')],
    ['源路径', String(t.sourcePath ?? '-')],
    ['COG 路径', String(t.cogPath ?? '-')]
  ]
})

function emitVisible(v: boolean) {
  emit('update:visible', v)
}

function formatBytes(n?: number) {
  if (n == null || !Number.isFinite(Number(n))) return '-'
  const v = Number(n)
  if (v < 1024) return `${v} B`
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB`
  if (v < 1024 * 1024 * 1024) return `${(v / 1024 / 1024).toFixed(1)} MB`
  return `${(v / 1024 / 1024 / 1024).toFixed(2)} GB`
}

function buildCogUrl(taskId: string) {
  const base = (import.meta.env.VITE_BASE_API || '/api').replace(/\/$/, '')
  return `${base}/business/busi/prescription-task/${taskId}/input/cog`
}

function buildRenderOptions(): { renderOptions: Record<string, unknown>; summary: string } {
  if (renderMode.value === 'rgb') {
    return {
      renderOptions: { convertToRGB: true, resampleMethod: 'nearest' },
      summary: '真彩 convertToRGB（波段 1/2/3）'
    }
  }
  if (renderMode.value === 'multi') {
    return {
      renderOptions: {
        multi: {
          r: { band: bandR.value },
          g: { band: bandG.value },
          b: { band: bandB.value }
        },
        resampleMethod: 'nearest'
      },
      summary: `多波段 RGB R${bandR.value}/G${bandG.value}/B${bandB.value}`
    }
  }
  const ramp = rampPresets.find((r) => r.id === rampId.value) ?? rampPresets[0]
  return {
    renderOptions: {
      single: {
        ...ramp.single,
        band: singleBand.value,
        clampLow: true,
        clampHigh: true
      },
      resampleMethod: 'nearest'
    },
    summary: `单波段 ${singleBand.value} · ${ramp.label}`
  }
}

function destroyTipLayer() {
  if (viewer && tipLayer) {
    try {
      viewer.imageryLayers.remove(tipLayer, false)
    } catch {
      /* ignore */
    }
  }
  tipLayer = null
  if (tipProvider && !tipProvider.isDestroyed) {
    try {
      tipProvider.destroy()
    } catch {
      /* ignore */
    }
  }
  tipProvider = null
}

function destroyViewer() {
  destroyTipLayer()
  if (viewer && !viewer.isDestroyed()) {
    try {
      viewer.destroy()
    } catch {
      /* ignore */
    }
  }
  viewer = null
  hasFlown = false
  providerMetaRows.value = []
}

function initViewer() {
  if (!mapHostRef.value) return
  destroyViewer()
  viewer = new Viewer(mapHostRef.value, {
    animation: false,
    baseLayerPicker: false,
    fullscreenButton: false,
    geocoder: false,
    homeButton: false,
    infoBox: false,
    sceneModePicker: false,
    selectionIndicator: false,
    timeline: false,
    navigationHelpButton: false,
    sceneMode: SceneMode.SCENE2D,
    baseLayer: false,
    terrainProvider: new EllipsoidTerrainProvider({ ellipsoid: Ellipsoid.WGS84 })
  } as ConstructorParameters<typeof Viewer>[1])
  // @ts-expect-error cesium private credit container
  viewer._cesiumWidget._creditContainer.style.display = 'none'
  try {
    const key = import.meta.env.VITE_TDT_ACCESS_KEY
    if (key) {
      loadTdtLayers(viewer, key, 'img')
    }
  } catch (e) {
    appLogger.warn('COG 预览::加载底图失败', e)
  }
}

function flyToProvider(provider: InstanceType<typeof TIFFImageryProvider>) {
  if (!viewer) return false
  try {
    const rect = provider.rectangle as Rectangle
    const west = CesiumMath.toDegrees(rect.west)
    const south = CesiumMath.toDegrees(rect.south)
    const east = CesiumMath.toDegrees(rect.east)
    const north = CesiumMath.toDegrees(rect.north)
    viewer.camera.flyTo({
      destination: Rectangle.fromDegrees(west, south, east, north),
      duration: 0.8
    })
    return true
  } catch {
    return false
  }
}

function fillProviderMeta(
  provider: InstanceType<typeof TIFFImageryProvider>,
  url: string,
  summary: string
) {
  const rect = provider.rectangle as Rectangle
  const west = CesiumMath.toDegrees(rect.west)
  const south = CesiumMath.toDegrees(rect.south)
  const east = CesiumMath.toDegrees(rect.east)
  const north = CesiumMath.toDegrees(rect.north)
  const modeLabel =
    renderMode.value === 'rgb'
      ? '真彩 convertToRGB'
      : renderMode.value === 'multi'
        ? '多波段 RGB'
        : '单波段伪彩色'
  if (provider.samples) {
    maxBand.value = Math.max(1, Number(provider.samples))
  }
  providerMetaRows.value = [
    ['URL', url],
    ['渲染模式', modeLabel],
    ['渲染参数', summary],
    ['波段数 samples', String(provider.samples ?? '-')],
    ['tileSize', `${provider.tileWidth} × ${provider.tileHeight}`],
    ['min/max level', `${provider.minimumLevel} / ${provider.maximumLevel}`],
    ['WGS84', [west, south, east, north].map((v) => v.toFixed(6)).join(', ')],
    ['noData', provider.noData == null ? '—' : String(provider.noData)]
  ]
}

async function reload(fly: boolean) {
  const taskId = props.task?.prescriptionTaskId
  if (!taskId || !viewer) return
  const url = buildCogUrl(String(taskId))
  const { renderOptions, summary } = buildRenderOptions()
  loading.value = true
  statusKind.value = 'loading'
  statusText.value = `正在加载… ${summary}`
  destroyTipLayer()
  try {
    const token = getToken()
    const provider = await TIFFImageryProvider.fromUrl(url, {
      renderOptions: renderOptions as never,
      workerPoolSize: 0,
      requestOptions: {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      }
    })
    if (!viewer || viewer.isDestroyed()) {
      provider.destroy()
      return
    }
    tipProvider = provider
    tipLayer = viewer.imageryLayers.addImageryProvider(provider as unknown as ImageryProvider)
    tipLayer.alpha = 0.92
    fillProviderMeta(provider, url, summary)
    if (fly || !hasFlown) {
      hasFlown = flyToProvider(provider)
      statusKind.value = hasFlown ? 'info' : 'warn'
      statusText.value = hasFlown
        ? `已叠加 · ${summary}`
        : `图层已添加，但未能飞到范围 · ${summary}`
    } else {
      statusKind.value = 'info'
      statusText.value = `渲染已更新：${summary}`
    }
    viewer.scene.requestRender()
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e)
    statusKind.value = 'error'
    statusText.value = msg || '加载失败'
    appLogger.warn('COG 预览::加载失败', e)
  } finally {
    loading.value = false
  }
}

function onRenderSettingsChange() {
  if (!viewer || !props.visible || loading.value) return
  void reload(false)
}

async function onOpened() {
  await nextTick()
  initViewer()
  await nextTick()
  hasFlown = false
  await reload(true)
}

function onClosed() {
  destroyViewer()
  statusText.value = ''
  providerMetaRows.value = []
}
</script>

<style scoped>
.preview-layout {
  display: flex;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  gap: 0;
}
.preview-side {
  width: 360px;
  flex-shrink: 0;
  height: 100%;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  border-right: 1px solid var(--el-border-color);
  padding: 12px 14px 24px;
  background: var(--el-bg-color);
  box-sizing: border-box;
}
.preview-map {
  flex: 1;
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow: hidden;
  position: relative;
}
.side-block + .side-block {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--el-border-color-lighter);
}
.side-title {
  margin: 0 0 10px;
  font-size: 14px;
  font-weight: 600;
}
.meta-list {
  margin: 0;
}
.meta-row {
  display: grid;
  grid-template-columns: 96px 1fr;
  gap: 8px;
  padding: 4px 0;
  font-size: 12px;
  line-height: 1.4;
}
.meta-row dt {
  color: var(--el-text-color-secondary);
}
.meta-row dd {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  word-break: break-all;
}
.band-row {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 8px;
}
.hint {
  margin: 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.5;
}
.status {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.45;
  color: var(--el-color-primary);
}
.status[data-kind='error'] {
  color: var(--el-color-danger);
}
.status[data-kind='warn'] {
  color: var(--el-color-warning);
}
.status[data-kind='loading'] {
  color: var(--el-text-color-regular);
}
.w-full {
  width: 100%;
}
</style>

<style>
.cog-preview-dialog.el-dialog.is-fullscreen {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.cog-preview-dialog .el-dialog__header {
  flex-shrink: 0;
  margin-right: 0;
}
.cog-preview-dialog .el-dialog__body {
  flex: 1;
  min-height: 0;
  padding: 0;
  overflow: hidden;
}
</style>
