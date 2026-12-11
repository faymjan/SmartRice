<template>
  <section class="thematic-preview" data-testid="paddy-thematic-preview">
    <button
      type="button"
      class="thematic-thumbnail"
      :aria-label="`预览${displayedImage?.alt ?? image.alt}`"
      :data-testid="`paddy-thematic-thumbnail-${image.filename}`"
      :disabled="!displayedImage"
      @click="emit('update:open', true)"
    >
      <svg
        v-if="displayedImage"
        class="thematic-thumbnail__image"
        :viewBox="cropViewBox"
        preserveAspectRatio="xMidYMid meet"
        role="img"
        :aria-label="displayedImage.alt"
        data-testid="paddy-preview-safe-crop"
      >
        <title>{{ displayedImage.alt }}</title>
        <image
          :href="displayedImage.renderedSrc"
          x="0"
          y="0"
          :width="displayedImage.display.displayWidth"
          :height="displayedImage.display.displayHeight"
          preserveAspectRatio="xMidYMid meet"
          aria-hidden="true"
        />
      </svg>
      <span v-if="imageState === 'loading'" class="thematic-thumbnail__state" role="status">专题图加载中</span>
      <span v-else-if="imageState === 'error'" class="thematic-thumbnail__state thematic-thumbnail__state--error" role="alert">专题图加载失败</span>
    </button>

    <Teleport to="body">
      <div
        v-if="open && displayedImage"
        class="thematic-modal"
        role="dialog"
        aria-modal="true"
        :aria-label="displayedImage.alt"
        data-testid="paddy-thematic-modal"
        @click.self="emit('update:open', false)"
      >
        <div class="thematic-modal__surface">
          <header class="thematic-modal__header">
            <h3>{{ displayedImage.alt }}</h3>
            <div class="thematic-modal__actions">
              <button type="button" title="缩小" aria-label="缩小" :disabled="zoom <= minZoom" @click="zoomOut">
                <el-icon aria-hidden="true"><ZoomOut /></el-icon>
              </button>
              <button type="button" title="放大" aria-label="放大" :disabled="zoom >= maxZoom" @click="zoomIn">
                <el-icon aria-hidden="true"><ZoomIn /></el-icon>
              </button>
              <button type="button" title="适配窗口" aria-label="适配窗口" @click="fitImage">
                <el-icon aria-hidden="true"><FullScreen /></el-icon>
              </button>
              <button
                type="button"
                title="下载原始专题图"
                :aria-label="`下载${displayedImage.alt}`"
                :disabled="originalDownloadState === 'loading'"
                @click="downloadOriginal"
              >
                <el-icon aria-hidden="true"><Download /></el-icon>
              </button>
              <button type="button" title="关闭预览" aria-label="关闭预览" @click="emit('update:open', false)">
                <el-icon aria-hidden="true"><Close /></el-icon>
              </button>
            </div>
          </header>
          <div class="thematic-modal__viewport">
            <svg
              class="thematic-modal__image"
              :viewBox="cropViewBox"
              preserveAspectRatio="xMidYMid meet"
              role="img"
              :aria-label="displayedImage.alt"
              :style="{ transform: `scale(${zoom})`, aspectRatio: String(displayedImage.display.displayAspectRatio) }"
              data-testid="paddy-expanded-safe-crop"
            >
              <title>{{ displayedImage.alt }}</title>
              <image
                :href="displayedImage.renderedSrc"
                x="0"
                y="0"
                :width="displayedImage.display.displayWidth"
                :height="displayedImage.display.displayHeight"
                preserveAspectRatio="xMidYMid meet"
                aria-hidden="true"
              />
            </svg>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Close, Download, FullScreen, ZoomIn, ZoomOut } from '@element-plus/icons-vue'
import type { PaddyConditionPreviewDisplayMetadata } from '@/api/paddy-condition'
import { downloadPaddyOriginal, loadDecodedPaddyPreview } from './paddy-preview-loader'

type ThematicImage = {
  src: string
  filename: string
  downloadSrc: string
  downloadFilename: string
  alt: string
  display: PaddyConditionPreviewDisplayMetadata
}
type DisplayedThematicImage = ThematicImage & { renderedSrc: string }
const props = defineProps<{
  image: ThematicImage
  open: boolean
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  loaded: [value: { src: string }]
}>()

const minZoom = 0.75
const maxZoom = 2.5
const zoom = ref(1)
const imageState = ref<'loading' | 'loaded' | 'error'>('loading')
const originalDownloadState = ref<'idle' | 'loading' | 'error'>('idle')
const displayedImage = ref<DisplayedThematicImage | null>(null)
const cropViewBox = computed(() => {
  const display = displayedImage.value?.display ?? props.image.display
  return `0 0 ${display.displayWidth} ${display.displayHeight}`
})
let imageRequestVersion = 0
let activeImageRequest: AbortController | null = null
let displayedObjectUrl: string | null = null

const zoomIn = () => {
  zoom.value = Math.min(maxZoom, Number((zoom.value + 0.25).toFixed(2)))
}

const zoomOut = () => {
  zoom.value = Math.max(minZoom, Number((zoom.value - 0.25).toFixed(2)))
}

const fitImage = () => {
  zoom.value = 1
}

const downloadOriginal = async () => {
  const current = displayedImage.value
  if (!current || originalDownloadState.value === 'loading') return
  originalDownloadState.value = 'loading'
  try {
    await downloadPaddyOriginal(current.downloadSrc, current.downloadFilename)
    originalDownloadState.value = 'idle'
  } catch {
    originalDownloadState.value = 'error'
  }
}

watch(() => props.open, (isOpen) => {
  if (isOpen) fitImage()
})

watch(() => props.image.src, async () => {
  activeImageRequest?.abort()
  const controller = new AbortController()
  activeImageRequest = controller
  const requestedImage = props.image
  const version = ++imageRequestVersion
  imageState.value = 'loading'
  originalDownloadState.value = 'idle'
  fitImage()
  try {
    const loaded = await loadDecodedPaddyPreview(requestedImage.src, controller.signal)
    if (version !== imageRequestVersion || props.image.src !== requestedImage.src) {
      URL.revokeObjectURL(loaded.objectUrl)
      return
    }
    const previousObjectUrl = displayedObjectUrl
    displayedImage.value = { ...requestedImage, renderedSrc: loaded.objectUrl }
    displayedObjectUrl = loaded.objectUrl
    if (previousObjectUrl) URL.revokeObjectURL(previousObjectUrl)
    imageState.value = 'loaded'
    emit('loaded', { src: requestedImage.src })
  } catch {
    if (controller.signal.aborted || version !== imageRequestVersion) return
    imageState.value = 'error'
  } finally {
    if (activeImageRequest === controller) activeImageRequest = null
  }
}, { immediate: true })

onBeforeUnmount(() => {
  activeImageRequest?.abort()
  activeImageRequest = null
  if (displayedObjectUrl) URL.revokeObjectURL(displayedObjectUrl)
  displayedObjectUrl = null
})
</script>

<style scoped lang="scss">
.thematic-preview { margin-top: 14px; }
.thematic-thumbnail { position: relative; display: grid; width: 100%; aspect-ratio: 1 / 1; overflow: hidden; place-items: center; border: 1px solid rgba(96, 173, 214, 0.68); border-radius: 7px; padding: 0; background: #fff; cursor: zoom-in; }
.thematic-thumbnail:focus-visible { outline: 2px solid #8fe0bd; outline-offset: 2px; }
.thematic-thumbnail:disabled { cursor: default; }
.thematic-thumbnail__image { display: block; width: 100%; height: 100%; }
.thematic-thumbnail__state { position: absolute; inset: 0; display: grid; place-items: center; background: rgba(8,30,44,.82); color: #d8f0ff; font-size: 13px; }
.thematic-thumbnail__state--error { color: #ffd09b; }
.thematic-modal { position: fixed; inset: 0; z-index: 2200; display: grid; place-items: center; box-sizing: border-box; padding: 20px; background: rgba(2, 10, 16, 0.8); }
.thematic-modal__surface { display: grid; grid-template-rows: auto minmax(0, 1fr); width: min(1120px, 100%); max-height: 100%; overflow: hidden; border: 1px solid rgba(108, 199, 229, 0.72); border-radius: 8px; background: #0b2838; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.55); }
.thematic-modal__header { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; border-bottom: 1px solid rgba(96, 173, 214, 0.4); }
.thematic-modal__header h3 { min-width: 0; margin: 0; overflow: hidden; color: #e7f5fc; font-size: 15px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.thematic-modal__actions { display: flex; flex: 0 0 auto; gap: 6px; }
.thematic-modal__actions button, .thematic-modal__actions a { display: grid; width: 32px; height: 32px; place-items: center; border: 1px solid rgba(96, 173, 214, 0.55); border-radius: 6px; background: rgba(14, 54, 72, 0.8); color: #c7e9f8; text-decoration: none; cursor: pointer; }
.thematic-modal__actions button:hover, .thematic-modal__actions button:focus-visible, .thematic-modal__actions a:hover, .thematic-modal__actions a:focus-visible { outline: none; border-color: #8fe0bd; color: #f3ffff; background: rgba(47, 133, 104, 0.35); }
.thematic-modal__actions button:disabled { cursor: default; opacity: 0.45; }
.thematic-modal__viewport { display: grid; min-height: 0; place-items: center; overflow: auto; padding: 20px; background: #06141d; }
.thematic-modal__image { display: block; width: min(100%, 1040px); height: auto; max-height: calc(100vh - 150px); min-width: 0; min-height: 0; transform-origin: center; transition: transform 160ms ease; }

@media (max-width: 520px) {
  .thematic-modal { padding: 8px; }
  .thematic-modal__header { align-items: flex-start; }
  .thematic-modal__header h3 { padding-top: 7px; font-size: 13px; }
  .thematic-modal__actions { gap: 4px; }
  .thematic-modal__actions button, .thematic-modal__actions a { width: 28px; height: 28px; }
  .thematic-modal__viewport { padding: 10px; }
}
</style>
