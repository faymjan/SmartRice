<template>
  <div class="raster-metadata-card" :data-status="status">
    <div class="raster-metadata-card__header">
      <span>影像检查</span>
      <el-tag size="small" :type="statusTagType" effect="dark">{{ statusLabel }}</el-tag>
    </div>
    <div class="raster-metadata-card__grid">
      <div><span>文件名</span><strong :title="fileName">{{ fileName || '待选择' }}</strong></div>
      <div><span>影像类型</span><strong>{{ imageType }}</strong></div>
      <div><span>大小</span><strong>{{ fileSize }}</strong></div>
      <div><span>尺寸</span><strong>{{ metadata ? `${metadata.width} × ${metadata.height}` : '待解析' }}</strong></div>
      <div><span>波段数</span><strong>{{ effectiveBands }}</strong></div>
      <div><span>CRS</span><strong>{{ metadata?.crs || '待解析' }}</strong></div>
      <div class="raster-metadata-card__wide"><span>范围</span><strong>{{ metadata?.extent || '待解析' }}</strong></div>
      <div class="raster-metadata-card__wide"><span>分辨率</span><strong>{{ metadata?.resolution || '待解析' }}</strong></div>
    </div>
    <p v-if="errorMessage" class="raster-metadata-card__error">{{ errorMessage }}</p>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { RasterMetadata } from '../../utils/raster-metadata'
import { inspectRasterMetadata } from '../../utils/raster-metadata'

const props = withDefaults(
  defineProps<{
    file?: File | null
    files?: File[]
    imageType: string
    bandCountOverride?: number
    uploaded?: boolean
  }>(),
  { file: null, files: () => [], bandCountOverride: 0, uploaded: false }
)

const metadata = ref<RasterMetadata | null>(null)
const status = ref<'waiting' | 'checking' | 'ready' | 'error' | 'uploaded'>('waiting')
const errorMessage = ref('')
let inspectSeq = 0

const sourceFiles = computed(() => (props.file ? [props.file] : props.files.filter(Boolean)))
const fileName = computed(() => sourceFiles.value.map((file) => file.name).join('、'))
const totalBytes = computed(() => sourceFiles.value.reduce((sum, file) => sum + file.size, 0))
const fileSize = computed(() => {
  if (!totalBytes.value) return props.uploaded ? '已上传' : '待选择'
  if (totalBytes.value < 1024 * 1024) return `${(totalBytes.value / 1024).toFixed(1)} KB`
  return `${(totalBytes.value / (1024 * 1024)).toFixed(2)} MB`
})
const effectiveBands = computed(() => props.bandCountOverride || metadata.value?.bands || '待解析')
const statusLabel = computed(() => ({
  waiting: '等待影像', checking: '检查中', ready: '检查通过', error: '需人工确认', uploaded: '已上传'
})[status.value])
const statusTagType = computed(() => {
  if (status.value === 'ready' || status.value === 'uploaded') return 'success'
  if (status.value === 'error') return 'warning'
  return 'info'
})

watch(
  sourceFiles,
  async (files) => {
    const seq = ++inspectSeq
    metadata.value = null
    errorMessage.value = ''
    if (!files.length) {
      status.value = props.uploaded ? 'uploaded' : 'waiting'
      return
    }
    status.value = 'checking'
    try {
      const result = await inspectRasterMetadata(files[0])
      if (seq !== inspectSeq) return
      metadata.value = result
      status.value = 'ready'
    } catch (error) {
      if (seq !== inspectSeq) return
      status.value = 'error'
      errorMessage.value = `基础文件信息可用；空间元数据未能完整解析：${error instanceof Error ? error.message : String(error)}`
    }
  },
  { immediate: true }
)
</script>

<style scoped lang="scss">
.raster-metadata-card {
  margin-top: 8px;
  padding: 9px;
  border: 1px solid rgba(57, 124, 159, 0.64);
  border-radius: 8px;
  background: rgba(8, 30, 44, 0.76);
}

.raster-metadata-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  color: #cfeaff;
  font-size: 12px;
  font-weight: 600;
}

.raster-metadata-card__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 10px;

  div { min-width: 0; }
  span, strong { display: block; }
  span { margin-bottom: 2px; color: #6f9fbc; font-size: 10px; }
  strong {
    overflow: hidden;
    color: #d9efff;
    font-size: 11px;
    font-weight: 500;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.raster-metadata-card__wide { grid-column: 1 / -1; }
.raster-metadata-card__error { margin-top: 7px; color: #f3c784; font-size: 10px; line-height: 1.45; }
</style>
