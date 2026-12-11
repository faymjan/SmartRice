<template>
  <section class="form-section form-section--in-tab rgb-image-section">
    <div class="rgb-image-section__header">
      <div class="flex min-w-0 flex-1 items-center gap-2">
        <h4 class="form-section__title mb-0">影像数据</h4>
        <el-tag v-if="rgbImageUploaded" size="small" type="success" effect="dark">已上传</el-tag>
        <el-tag v-else-if="rgbImageFile" size="small" type="warning" effect="dark">待保存</el-tag>
      </div>
      <el-button
        size="small"
        class="field-action-btn shrink-0"
        :loading="rgbExtentParsing"
        :disabled="!canParseRgbExtent"
        @click="emit('rgb-parse-extent')"
      >
        {{ rgbExtentParsing ? '解析中…' : '自动解析' }}
      </el-button>
    </div>
    <p
      v-if="rgbExtentParseMessage"
      class="rgb-image-section__status mb-2 text-xs leading-relaxed"
      :class="rgbExtentParseStatusClass"
    >
      {{ rgbExtentParseMessage }}
    </p>
    <p class="rgb-image-section__tip">
      上传 RGB 正射 TIFF 主影像；选择文件后会自动解析空间范围并定位（≤80MB），也可点击右侧「自动解析」手动执行。文件将分片上传至服务端本地存储（单片 ≤16MB），分析完成后异步归档长期保存。
    </p>
    <template v-if="!rgbImageFile && !rgbImageUploaded">
      <div
        v-if="rgbPendingResume"
        class="rgb-upload-resume-tip mb-2 rounded px-3 py-2 text-xs leading-relaxed"
      >
        <p class="text-[#ffe8b8]">
          检测到未完成的分片上传（{{ rgbPendingResume.completedCount }}/{{ rgbPendingResume.partCount }}）
        </p>
        <p class="mt-1 text-[#9fc3dc]">
          <template v-if="rgbPendingResume.completedCount >= rgbPendingResume.partCount">
            分片已全部上传，请重新选择同一文件「{{ rgbPendingResume.fileName }}」后保存，将自动完成合并。
          </template>
          <template v-else>
            请重新选择同一文件「{{ rgbPendingResume.fileName }}」后保存，将自动续传（已同步服务端进度）。
          </template>
        </p>
      </div>
      <el-upload
        ref="rgbUploadRef"
        drag
        accept=".tif,.tiff,image/tiff"
        :auto-upload="false"
        :limit="1"
        :show-file-list="false"
        :on-change="handleRgbFileChange"
        :on-exceed="handleRgbFileExceed"
        class="rgb-upload w-full"
      >
        <div class="rgb-upload-zone">
          <el-icon class="rgb-upload-zone__icon" :size="28"><Upload /></el-icon>
          <p class="rgb-upload-zone__title">拖拽 TIFF 到此处，或点击选择文件</p>
          <p class="rgb-upload-zone__hint">支持 .tif / .tiff · 单文件 · 分片本地上传</p>
        </div>
      </el-upload>
    </template>
    <div v-else-if="rgbImageUploaded" class="rgb-upload-selected rgb-upload-selected--saved">
      <div class="rgb-upload-selected__icon-wrap rgb-upload-selected__icon-wrap--saved">
        <el-icon :size="22"><CircleCheck /></el-icon>
      </div>
      <div class="rgb-upload-selected__meta min-w-0 flex-1">
        <p class="rgb-upload-selected__name">RGB 主影像已上传</p>
        <p class="rgb-upload-selected__size">保存任务后可直接执行生成；如需替换请点击更换</p>
      </div>
      <el-button size="small" class="field-action-btn" @click="startReplaceRgbFile">更换</el-button>
    </div>
    <div v-else-if="rgbImageFile" class="rgb-upload-selected">
      <div class="rgb-upload-selected__icon-wrap">
        <el-icon :size="22"><Document /></el-icon>
      </div>
      <div class="rgb-upload-selected__meta min-w-0 flex-1">
        <p class="rgb-upload-selected__name truncate" :title="rgbImageFile.name">{{ rgbImageFile.name }}</p>
        <p class="rgb-upload-selected__size">
          {{ formatFileSize(rgbImageFile.size) }}
          <span class="rgb-upload-selected__badge">分片本地上传</span>
          <span v-if="rgbFileCanResume" class="rgb-upload-selected__badge rgb-upload-selected__badge--resume">可续传</span>
        </p>
      </div>
      <el-button size="small" class="field-action-btn" :disabled="rgbUploading" @click="clearRgbFile">更换</el-button>
    </div>
    <div v-if="rgbUploading" class="rgb-upload-progress mt-2">
      <div class="mb-1 flex items-center justify-between text-xs text-[#9fc3dc]">
        <span>影像上传</span>
        <span>{{ rgbUploadProgress }}%</span>
      </div>
      <el-progress :percentage="rgbUploadProgress" :stroke-width="8" :show-text="false" />
      <p class="mt-1 text-xs text-[#7ea8c4]">{{ rgbUploadMessage || '正在上传 RGB 影像…' }}</p>
    </div>
    <RasterMetadataCard
      :file="rgbImageFile"
      image-type="RGB 正射影像"
      :band-count-override="3"
      :uploaded="rgbImageUploaded"
    />
  </section>
</template>

<script setup lang="ts">
import type { UploadFile, UploadFiles, UploadInstance } from 'element-plus'
import { CircleCheck, Document, Upload } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed, ref } from 'vue'
import type { RgbChunkPendingResume } from '../../utils/rgb-local-chunk-upload-persist'
import RasterMetadataCard from './RasterMetadataCard.vue'

const props = withDefaults(
  defineProps<{
    rgbUploading?: boolean
    rgbUploadProgress?: number
    rgbUploadMessage?: string
    rgbPendingResume?: RgbChunkPendingResume | null
    rgbFileCanResume?: boolean
    rgbExtentParsing?: boolean
    rgbExtentParseMessage?: string
    rgbExtentParseStatus?: 'idle' | 'parsing' | 'success' | 'error' | 'too_large' | 'cancelled'
  }>(),
  {
    rgbUploading: false,
    rgbUploadProgress: 0,
    rgbUploadMessage: '',
    rgbPendingResume: null,
    rgbFileCanResume: false,
    rgbExtentParsing: false,
    rgbExtentParseMessage: '',
    rgbExtentParseStatus: 'idle'
  }
)

const emit = defineEmits<{
  (e: 'rgb-file-change', file: File | null): void
  (e: 'rgb-clear-pending'): void
  (e: 'rgb-parse-extent'): void
}>()

const rgbImageFile = defineModel<File | null>('rgbImageFile', { default: null })
const rgbImageUploaded = defineModel<boolean>('rgbImageUploaded', { default: false })
const rgbUploadRef = ref<UploadInstance>()

const canParseRgbExtent = computed(() => Boolean(rgbImageFile.value) && !props.rgbUploading)

const rgbExtentParseStatusClass = computed(() => {
  switch (props.rgbExtentParseStatus) {
    case 'parsing':
      return 'text-[#7ec8e8]'
    case 'success':
      return 'text-[#8fd4a8]'
    case 'error':
    case 'too_large':
      return 'text-[#f0a8a8]'
    case 'cancelled':
      return 'text-[#9fc3dc]'
    default:
      return 'text-[#9fc3dc]'
  }
})

const handleRgbFileChange = (uploadFile: UploadFile, _uploadFiles: UploadFiles) => {
  const raw = uploadFile.raw
  if (!raw) return
  const name = raw.name.toLowerCase()
  if (!name.endsWith('.tif') && !name.endsWith('.tiff')) {
    ElMessage.warning('请选择 TIFF 格式影像（.tif / .tiff）')
    clearRgbFile()
    return
  }
  rgbImageFile.value = raw
  rgbImageUploaded.value = false
  emit('rgb-file-change', raw)
}

const handleRgbFileExceed = () => {
  ElMessage.warning('仅支持选择一个 TIFF 文件，请先移除当前文件')
}

const clearRgbFile = () => {
  rgbImageFile.value = null
  rgbImageUploaded.value = false
  rgbUploadRef.value?.clearFiles()
  emit('rgb-file-change', null)
  emit('rgb-clear-pending')
}

const startReplaceRgbFile = () => {
  rgbImageUploaded.value = false
  emit('rgb-clear-pending')
  clearRgbFile()
}

const formatFileSize = (bytes: number) => {
  if (!bytes || bytes <= 0) return '—'
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`
}
</script>

<style scoped lang="scss">
@import '../../styles/screen-panel.scss';

.rgb-upload {
  :deep(.el-upload-dragger) {
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
  }
}
</style>
