<template>
  <section class="paddy-page pointer-events-none" aria-label="全域稻情">
    <Transition name="paddy-panel">
      <aside
        v-if="isFullAreaPaddyPanelOpen"
        id="full-area-paddy-floating-panel"
        class="product-panel pointer-events-auto"
        role="region"
        aria-labelledby="full-area-paddy-panel-title"
        data-testid="paddy-year-catalog"
        @pointerdown.stop
      >
      <div class="panel-controls">
      <header class="panel-heading">
        <div>
          <p class="eyebrow">FULL AREA PADDY CONDITION</p>
          <h2 id="full-area-paddy-panel-title">全域稻情</h2>
        </div>
        <div class="panel-actions">
          <span class="coverage-badge">
            {{ availableCount }}/{{ catalog?.expectedProductCount ?? '—' }} 可用
          </span>
          <button
            type="button"
            class="panel-collapse"
            aria-label="收起全域稻情面板"
            title="收起面板"
            data-testid="paddy-panel-collapse"
            @click="collapsePanel"
          >
            <el-icon aria-hidden="true"><ArrowLeftBold /></el-icon>
          </button>
        </div>
      </header>

      <div class="year-tabs" role="tablist" aria-label="数据年份">
        <button
          v-for="year in years"
          :key="year"
          type="button"
          role="tab"
          class="year-tab"
          :class="{ active: selectedYear === year }"
          :aria-selected="selectedYear === year"
          :data-testid="`paddy-year-${year}`"
          @click="selectedYear = year"
        >
          {{ year }}
        </button>
      </div>

      </div>
      <div v-if="loading && !catalog" class="catalog-state" role="status">
        <span class="loading-ring" aria-hidden="true"></span>
        <div>
          <strong>正在读取 {{ selectedYear }} 年专题目录</strong>
          <p>仅加载当前年份已登记的数据。</p>
        </div>
      </div>

      <div v-else-if="loadError && !catalog" class="catalog-state catalog-state--error" role="alert">
        <span class="state-icon" aria-hidden="true">!</span>
        <div>
          <strong>年度目录暂时无法读取</strong>
          <p>{{ loadError }}</p>
          <button type="button" class="retry-button" @click="retryLoad">重新加载</button>
        </div>
      </div>

      <template v-else-if="catalog">
        <div v-if="loading" class="catalog-refresh-state" role="status">
          <span class="loading-ring" aria-hidden="true"></span>
          正在切换到 {{ selectedYear }} 年，当前专题图会保留到新图就绪
        </div>
        <div v-else-if="loadError" class="catalog-refresh-state catalog-refresh-state--error" role="alert">
          {{ loadError }}
        </div>
        <div
          v-if="sourceRasterPendingCount > 0"
          class="catalog-state catalog-state--source"
          data-testid="paddy-source-pending"
        >
          <span class="state-icon" aria-hidden="true">i</span>
          <div>
            <strong>{{ selectedYear }} 年度目录已确认</strong>
            <p>{{ sourceRasterPendingCount }} 项专题的语义证据已登记，源栅格接入前不会请求 WMS。</p>
          </div>
        </div>

        <div
          v-if="products.length"
          class="indicator-list"
          :aria-label="`${selectedYear} 年专题图列表`"
          :data-visible-product-count="products.length"
        >
          <button
            v-for="product in products"
            :key="product.semanticKey"
            type="button"
            class="indicator-item"
            :class="{
              active: selectedProduct?.semanticKey === product.semanticKey,
              unavailable: !product.available
            }"
            :aria-pressed="selectedProduct?.semanticKey === product.semanticKey"
            :data-semantic-key="product.semanticKey"
            @click="selectProduct(product)"
          >
            <span class="indicator-copy">
              <strong>{{ product.displayLabel }}</strong>
            </span>
            <span class="status-pill" :class="`status-pill--${product.status.toLowerCase()}`">
              {{ statusLabel(product.status) }}
            </span>
          </button>
        </div>

        <div v-else class="catalog-empty">
          当前年份暂无已登记专题。
        </div>

        <PaddyLegend
          :legend="selectedProduct?.legend"
          :product-key="`${catalog.year}/${selectedSemanticKey}`"
          :empty-text="legendEmptyText"
          :service-error="legendError"
        />
        <PaddyThematicPreview
          v-if="thematicImage"
          :image="thematicImage"
          :open="thematicPreviewOpen"
          @update:open="thematicPreviewOpen = $event"
          @loaded="handlePreviewLoaded"
        />
      </template>

      <footer class="panel-footnote">
        <span class="status-dot" aria-hidden="true"></span>
        当前页面仅呈现 {{ selectedYear }} 年目录；待接入项不会发起无效地图请求
      </footer>
      </aside>
    </Transition>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowLeftBold } from '@element-plus/icons-vue'
import PaddyLegend from './PaddyLegend.vue'
import PaddyThematicPreview from './PaddyThematicPreview.vue'
import {
  getPaddyConditionCatalog,
  getPaddyConditionYears,
  type PaddyConditionCatalog,
  type PaddyConditionProduct,
  type PaddyConditionProductStatus
} from '@/api/paddy-condition'
import EventBus, { EventType } from '@/utils/event-bus'
import {
  cancelPaddyPreviewPrefetch,
  schedulePaddyPreviewPrefetch
} from './paddy-preview-loader'
import {
  closeFullAreaPaddyPanel,
  isFullAreaPaddyPanelOpen,
  openFullAreaPaddyPanel
} from './useFullAreaPaddyPanel'

const years = ref<number[]>([])
const catalog = ref<PaddyConditionCatalog | null>(null)
const selectedYear = ref<number | null>(null)
const selectedSemanticKey = ref('')
const legendError = ref('')
const loading = ref(false)
const loadError = ref('')
const thematicPreviewOpen = ref(false)
let catalogRequestVersion = 0
let catalogAbortController: AbortController | null = null
let previewPrefetchVersion = 0
let suppressNextYearLoad = false
const catalogCache = new Map<number, PaddyConditionCatalog>()

const products = computed(() => catalog.value?.products ?? [])
const selectedProduct = computed(() =>
  products.value.find((item) => item.semanticKey === selectedSemanticKey.value) ?? null
)
const availableCount = computed(() => products.value.filter((item) => item.available).length)
const sourceRasterPendingCount = computed(() =>
  products.value.filter((item) => item.status === 'SOURCE_RASTER_PENDING').length
)
const thematicImage = computed(() => {
  const product = selectedProduct.value
  const preview = product?.preview
  if (!product || !preview || preview.sourceYear !== product.year) return null
  return {
    src: preview.displayPreviewUrl,
    filename: preview.displayFilename,
    downloadSrc: preview.originalAssetUrl,
    downloadFilename: preview.filename,
    alt: `${product.year} 年${product.displayLabel}专题图`,
    display: preview.display
  }
})
const legendEmptyText = computed(() => {
  if (!selectedProduct.value) return '请选择当前年份专题'
  if (legendError.value) return legendError.value
  return '当前专题结构化图例待接入'
})

const statusLabel = (status: PaddyConditionProductStatus) => ({
  ACTIVE_VERIFIED: '已验证',
  SOURCE_RASTER_PENDING: '源栅格待接入',
  SOURCE_DATA_REQUIRED: '待验证'
}[status])

const clearLegend = () => {
  legendError.value = ''
}

const clearLayer = () => {
  EventBus.emit(EventType.PADDY_CONDITION_LAYER_CHANGE, {
    layerName: ''
  })
  clearLegend()
}

const selectProduct = (product: PaddyConditionProduct) => {
  selectedSemanticKey.value = product.semanticKey
}

const collapsePanel = () => {
  closeFullAreaPaddyPanel()
  void nextTick(() => {
    document.querySelector<HTMLElement>('[data-testid="full-area-paddy-header-trigger"]')?.focus()
  })
}

const handleGlobalKeydown = (event: KeyboardEvent) => {
  if (event.key !== 'Escape' || !isFullAreaPaddyPanelOpen.value) return
  event.preventDefault()
  if (thematicPreviewOpen.value) {
    thematicPreviewOpen.value = false
    return
  }
  closeFullAreaPaddyPanel()
  document.querySelector<HTMLElement>('[data-testid="full-area-paddy-header-trigger"]')?.focus()
}

const parseWmsBbox = (value: string): readonly [number, number, number, number] | null => {
  try {
    const trimmed = String(value || '').trim()
    const parsed = trimmed.startsWith('[')
      ? JSON.parse(trimmed)
      : trimmed.split(',').map(Number)
    if (!Array.isArray(parsed) || parsed.length !== 4 || !parsed.every(Number.isFinite)) return null
    const [west, south, east, north] = parsed as number[]
    if (west >= east || south >= north) return null
    return [west, south, east, north]
  } catch {
    return null
  }
}

const loadSelection = () => {
  clearLegend()
  if (!isFullAreaPaddyPanelOpen.value) return
  const product = selectedProduct.value
  if (!product?.available || !product.wms?.workspace || !product.wms.layerName) {
    clearLayer()
    return
  }

  const bbox = parseWmsBbox(product.wms.bbox)
  if (!bbox) {
    clearLayer()
    legendError.value = '专题范围元数据无效'
    return
  }

  const qualifiedLayer = `${product.wms.workspace}:${product.wms.layerName}`
  EventBus.emit(EventType.PADDY_CONDITION_LAYER_CHANGE, {
    layerName: qualifiedLayer,
    styleName: product.wms.styleName,
    bbox
  })
}

const loadCatalog = async (year: number) => {
  catalogAbortController?.abort()
  const controller = new AbortController()
  catalogAbortController = controller
  const version = ++catalogRequestVersion
  const preferredSemanticKey = selectedSemanticKey.value
  loading.value = true
  loadError.value = ''
  thematicPreviewOpen.value = false
  const cached = catalogCache.get(year)
  if (cached) {
    catalog.value = cached
    selectedSemanticKey.value = cached.products.some((item) => item.semanticKey === preferredSemanticKey)
      ? preferredSemanticKey
      : cached.products.find((item) => item.available)?.semanticKey ?? cached.products[0]?.semanticKey ?? ''
    loading.value = false
    catalogAbortController = null
    return
  }
  try {
    const response = await getPaddyConditionCatalog(year, controller.signal)
    if (version !== catalogRequestVersion) return
    if (!response?.data || response.data.year !== year || !Array.isArray(response.data.products)) {
      throw new Error('年度目录响应不完整')
    }
    catalogCache.set(year, response.data)
    catalog.value = response.data
    selectedSemanticKey.value = response.data.products.some((item) => item.semanticKey === preferredSemanticKey)
      ? preferredSemanticKey
      : response.data.products.find((item) => item.available)?.semanticKey
        ?? response.data.products[0]?.semanticKey
        ?? ''
  } catch (error) {
    if (version !== catalogRequestVersion) return
    if (controller.signal.aborted) return
    loadError.value = error instanceof Error ? error.message : '请稍后重试'
    if (catalog.value && selectedYear.value !== catalog.value.year) {
      suppressNextYearLoad = true
      selectedYear.value = catalog.value.year
    }
  } finally {
    if (version === catalogRequestVersion) loading.value = false
    if (catalogAbortController === controller) catalogAbortController = null
  }
}

const loadCatalogForPrefetch = async (year: number) => {
  const cached = catalogCache.get(year)
  if (cached) return cached
  const response = await getPaddyConditionCatalog(year)
  if (!response?.data || response.data.year !== year || !Array.isArray(response.data.products)) {
    throw new Error('年度目录响应不完整')
  }
  catalogCache.set(year, response.data)
  return response.data
}

const handlePreviewLoaded = async ({ src }: { src: string }) => {
  const product = selectedProduct.value
  const currentCatalog = catalog.value
  if (!product?.preview || !currentCatalog || product.preview.displayPreviewUrl !== src) return
  const version = ++previewPrefetchVersion
  const adjacentYears = years.value
    .filter((year) => year !== currentCatalog.year)
    .sort((left, right) => Math.abs(left - currentCatalog.year) - Math.abs(right - currentCatalog.year))
    .slice(0, 2)
  const settled = await Promise.allSettled(adjacentYears.map(loadCatalogForPrefetch))
  if (version !== previewPrefetchVersion || selectedProduct.value?.semanticKey !== product.semanticKey) return
  const urls = settled.flatMap((result) => {
    if (result.status !== 'fulfilled') return []
    const match = result.value.products.find((item) => item.semanticKey === product.semanticKey)
    const preview = match?.preview
    return preview && preview.sourceYear === result.value.year ? [preview.displayPreviewUrl] : []
  })
  schedulePaddyPreviewPrefetch(urls)
}

const loadSupportedYears = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const response = await getPaddyConditionYears()
    const supportedYears = response?.data
    if (!Array.isArray(supportedYears) || supportedYears.length === 0
      || supportedYears.some((year) => !Number.isInteger(year))
      || new Set(supportedYears).size !== supportedYears.length) {
      throw new Error('年度目录响应不完整')
    }
    years.value = supportedYears
    selectedYear.value = supportedYears[0]
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '请稍后重试'
    loading.value = false
  }
}

const retryLoad = () => {
  if (selectedYear.value === null) {
    void loadSupportedYears()
    return
  }
  void loadCatalog(selectedYear.value)
}

watch(selectedYear, (year) => {
  if (suppressNextYearLoad) {
    suppressNextYearLoad = false
    return
  }
  if (year !== null) void loadCatalog(year)
})
watch(selectedProduct, loadSelection)
watch(isFullAreaPaddyPanelOpen, (isOpen) => {
  if (!isOpen) return
  void nextTick(() => {
    loadSelection()
  })
})

onMounted(() => {
  openFullAreaPaddyPanel()
  void loadSupportedYears()
  document.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  catalogRequestVersion += 1
  catalogAbortController?.abort()
  previewPrefetchVersion += 1
  cancelPaddyPreviewPrefetch()
  document.removeEventListener('keydown', handleGlobalKeydown)
  closeFullAreaPaddyPanel()
  clearLayer()
})
</script>

<style scoped lang="scss">
.paddy-page {
  position: relative;
  height: 100%;
  width: 100%;
  overflow: hidden;
}

.product-panel {
  position: absolute;
  top: 12px;
  left: 12px;
  z-index: 1400;
  box-sizing: border-box;
  width: min(400px, calc(100% - 24px));
  max-height: calc(100% - 24px);
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  border: 1px solid rgba(110, 205, 239, 0.62);
  border-radius: 12px;
  background: linear-gradient(155deg, rgba(8, 29, 43, 0.93), rgba(10, 42, 54, 0.86));
  box-shadow:
    0 14px 36px rgba(0, 0, 0, 0.34),
    0 0 18px rgba(74, 190, 226, 0.15),
    inset 0 0 34px rgba(62, 171, 205, 0.09);
  color: #e8f7ff;
  padding: 18px;
  backdrop-filter: blur(16px) saturate(112%);
  scrollbar-width: thin;
  scrollbar-gutter: stable;
}

.panel-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.panel-heading h2 { margin: 2px 0 0; font-size: 24px; letter-spacing: 2px; }
.eyebrow { margin: 0; color: #73cde8; font-size: 11px; letter-spacing: 1.3px; }
.panel-actions { display: flex; align-items: center; gap: 7px; }
.coverage-badge { border: 1px solid rgba(84, 205, 164, 0.45); border-radius: 999px; padding: 5px 9px; color: #8fe0bd; background: rgba(34, 135, 102, 0.14); font-size: 12px; white-space: nowrap; }
.panel-collapse { display: grid; width: 30px; height: 30px; flex: 0 0 30px; place-items: center; border: 1px solid rgba(86, 170, 205, .46); border-radius: 7px; padding: 0; background: rgba(11, 42, 58, .72); color: #9dcbde; cursor: pointer; transition: 150ms ease; }
.panel-collapse:hover, .panel-collapse:focus-visible { outline: none; border-color: #73d5ef; background: rgba(43, 116, 145, .36); color: #f2fbff; box-shadow: 0 0 13px rgba(71, 175, 210, .22); transform: translateX(-2px); }

.year-tabs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-top: 16px; }
.year-tab { min-height: 38px; border: 1px solid rgba(74, 135, 163, 0.55); border-radius: 8px; background: rgba(10, 37, 52, 0.8); color: #a9c9d8; padding: 8px 10px; cursor: pointer; font-size: 14px; font-weight: 700; letter-spacing: .4px; }
.year-tab:hover { border-color: rgba(104, 199, 229, .72); color: #e8f7ff; }
.year-tab.active { border-color: #68c7e5; color: #f1fbff; background: rgba(49, 132, 164, 0.28); box-shadow: 0 0 18px rgba(67, 177, 211, 0.18); }
.panel-controls { position: sticky; top: -18px; z-index: 2; margin: -18px -18px 0; padding: 18px 18px 8px; background: #0b2838; }

.catalog-state { display: flex; gap: 12px; margin-top: 14px; border: 1px solid rgba(245, 190, 87, 0.42); border-radius: 9px; padding: 12px; background: rgba(108, 73, 18, 0.2); }
.catalog-state strong { color: #ffe1a0; font-size: 14px; }
.catalog-state p { margin: 4px 0 0; color: #c9d8df; font-size: 12px; line-height: 1.55; }
.catalog-state--source { border-color: rgba(103, 190, 226, .44); background: rgba(26, 85, 109, .22); }
.catalog-state--source strong { color: #bcecff; }
.catalog-state--error { border-color: rgba(239, 145, 106, 0.45); background: rgba(111, 48, 25, 0.2); }
.state-icon, .loading-ring { display: grid; place-items: center; width: 24px; height: 24px; border-radius: 50%; background: rgba(245, 190, 87, 0.18); color: #ffd47b; font-weight: 700; flex: 0 0 24px; }
.loading-ring { border: 2px solid rgba(115, 205, 232, .22); border-top-color: #73cde8; background: transparent; animation: catalog-spin .8s linear infinite; }
.retry-button { margin-top: 8px; border: 1px solid rgba(239, 170, 130, .58); border-radius: 6px; padding: 5px 10px; background: rgba(104, 44, 24, .45); color: #ffe6d8; cursor: pointer; }

.indicator-list { display: grid; gap: 7px; margin-top: 14px; }
.indicator-item { min-height: 40px; display: flex; align-items: center; justify-content: space-between; gap: 10px; border: 1px solid rgba(67, 122, 148, 0.52); border-radius: 8px; background: rgba(13, 44, 60, 0.78); color: #d8edf6; padding: 8px 10px; text-align: left; cursor: pointer; transition: 160ms ease; }
.indicator-copy, .indicator-copy strong { display: block; min-width: 0; }
.indicator-copy strong { font-size: 14px; font-weight: 600; }
.indicator-item:hover, .indicator-item.active { border-color: #6ed0ec; background: rgba(49, 135, 164, 0.3); transform: translateY(-1px); }
.indicator-item.unavailable { border-style: dashed; }
.status-pill { flex: 0 0 auto; border-radius: 999px; padding: 3px 7px; background: rgba(55, 160, 123, .16); color: #86deb9; font-size: 11px; white-space: nowrap; }
.status-pill--source_raster_pending { background: rgba(176, 125, 38, .2); color: #ffd993; }
.status-pill--source_data_required { background: rgba(157, 83, 58, .2); color: #ffc1aa; }

.catalog-empty { margin-top: 14px; border: 1px dashed rgba(89, 144, 169, .5); border-radius: 8px; padding: 18px; color: #8caebb; text-align: center; font-size: 13px; }
.panel-footnote { display: flex; align-items: flex-start; gap: 7px; margin-top: 13px; color: #90afbc; font-size: 11px; line-height: 1.5; }
.status-dot { width: 7px; height: 7px; margin-top: 5px; flex: 0 0 7px; border-radius: 50%; background: #63cba4; box-shadow: 0 0 8px rgba(99, 203, 164, .65); }

@keyframes catalog-spin { to { transform: rotate(360deg); } }

.paddy-panel-enter-active, .paddy-panel-leave-active { transition: opacity 180ms ease, transform 180ms ease; transform-origin: top left; }
.paddy-panel-enter-from, .paddy-panel-leave-to { opacity: 0; transform: translateX(-100%); }

@media (max-width: 768px) {
  .product-panel { top: 8px; left: 8px; width: min(390px, calc(100% - 16px)); max-height: calc(100% - 16px); padding: 13px; border-radius: 10px; }
  .panel-controls { top: -13px; margin: -13px -13px 0; padding: 13px 13px 8px; }
  .panel-heading h2 { font-size: 20px; }
}

@media (max-width: 420px) {
  .coverage-badge { padding-inline: 7px; }
  .indicator-item { min-height: 40px; padding: 8px; }
  .indicator-copy strong { font-size: 13px; }
}
</style>
