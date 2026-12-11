<template>
  <section class="form-section form-section--in-tab uav-image-section">
    <div class="uav-image-section__header mb-2 flex items-center gap-2">
      <h4 class="form-section__title mb-0">影像数据</h4>
      <el-tag v-if="inputsReady" size="small" type="success" effect="dark">已上传</el-tag>
      <el-tag v-else-if="hasPendingFiles" size="small" type="warning" effect="dark">待保存</el-tag>
    </div>
    <p class="uav-image-section__tip mb-2 text-xs leading-relaxed text-[#9fc3dc]">
      多光谱 TIFF 分片上传至服务端本地存储（单片 ≤16MB）。multi_band 上传单个多波段文件；single_band 分别上传 R/G/RE/NIR 四个波段。
    </p>
    <el-form-item label="数据类型">
      <el-radio-group v-model="inputParams.uploadMode" size="small" class="upload-mode-radio" :disabled="uavUploading">
        <el-radio value="single_band">单波段（方案一）</el-radio>
        <el-radio value="multi_band">多波段（方案二）</el-radio>
      </el-radio-group>
    </el-form-item>

    <template v-if="inputParams.uploadMode === 'multi_band'">
      <template v-if="!uavMultiFile && uavMultiUploaded">
        <div class="rgb-upload-selected rgb-upload-selected--saved">
          <div class="rgb-upload-selected__icon-wrap rgb-upload-selected__icon-wrap--saved">
            <el-icon :size="22"><CircleCheck /></el-icon>
          </div>
          <div class="rgb-upload-selected__meta min-w-0 flex-1">
            <p class="rgb-upload-selected__name">多波段主影像已上传</p>
            <p class="rgb-upload-selected__size">保存任务后可直接执行生成</p>
          </div>
          <el-button size="small" class="field-action-btn" @click="startReplaceMulti">更换</el-button>
        </div>
      </template>
      <template v-else-if="uavMultiFile">
        <div class="rgb-upload-selected">
          <div class="rgb-upload-selected__icon-wrap">
            <el-icon :size="22"><Document /></el-icon>
          </div>
          <div class="rgb-upload-selected__meta min-w-0 flex-1">
            <p class="rgb-upload-selected__name truncate" :title="uavMultiFile.name">{{ uavMultiFile.name }}</p>
            <p class="rgb-upload-selected__size">{{ formatFileSize(uavMultiFile.size) }}</p>
          </div>
          <el-button size="small" class="field-action-btn" :disabled="uavUploading" @click="clearMultiFile">更换</el-button>
        </div>
      </template>
      <el-upload
        v-else
        drag
        accept=".tif,.tiff,image/tiff"
        :auto-upload="false"
        :limit="1"
        :show-file-list="false"
        :disabled="uavUploading"
        class="rgb-upload w-full"
        @change="handleMultiFileChange"
      >
        <div class="rgb-upload-zone">
          <el-icon class="rgb-upload-zone__icon" :size="28"><Upload /></el-icon>
          <p class="rgb-upload-zone__title">拖拽多波段 TIFF 到此处，或点击选择</p>
        </div>
      </el-upload>
    </template>

    <template v-else>
      <div v-if="uavSingleBandUploaded && !hasAnyBandFile" class="rgb-upload-selected rgb-upload-selected--saved mb-2">
        <div class="rgb-upload-selected__icon-wrap rgb-upload-selected__icon-wrap--saved">
          <el-icon :size="22"><CircleCheck /></el-icon>
        </div>
        <div class="rgb-upload-selected__meta min-w-0 flex-1">
          <p class="rgb-upload-selected__name">四波段文件已上传</p>
          <p class="rgb-upload-selected__size">保存任务后可直接执行生成</p>
        </div>
        <el-button size="small" class="field-action-btn" @click="startReplaceBands">更换</el-button>
      </div>
      <div v-for="role in UAV_SINGLE_BAND_ROLES" :key="role" class="mb-2">
        <p class="mb-1 text-xs text-[#9fc3dc]">{{ UAV_BAND_ROLE_LABELS[role] }}（{{ role }}.tif）</p>
        <div v-if="uavBandFiles[role]" class="rgb-upload-selected">
          <div class="rgb-upload-selected__icon-wrap">
            <el-icon :size="22"><Document /></el-icon>
          </div>
          <div class="rgb-upload-selected__meta min-w-0 flex-1">
            <p class="rgb-upload-selected__name truncate" :title="uavBandFiles[role]!.name">
              {{ uavBandFiles[role]!.name }}
            </p>
            <p class="rgb-upload-selected__size">{{ formatFileSize(uavBandFiles[role]!.size) }}</p>
          </div>
          <el-button size="small" class="field-action-btn" :disabled="uavUploading" @click="clearBandFile(role)">
            更换
          </el-button>
        </div>
        <el-upload
          v-else
          drag
          accept=".tif,.tiff,image/tiff"
          :auto-upload="false"
          :limit="1"
          :show-file-list="false"
          :disabled="uavUploading"
          class="rgb-upload w-full"
          @change="(f: UploadFile) => handleBandFileChange(role, f)"
        >
          <div class="rgb-upload-zone py-4">
            <p class="rgb-upload-zone__title text-sm">选择 {{ UAV_BAND_ROLE_LABELS[role] }} TIFF</p>
          </div>
        </el-upload>
      </div>
    </template>

    <div v-if="uavUploading" class="rgb-upload-progress mt-2">
      <div class="mb-1 flex items-center justify-between text-xs text-[#9fc3dc]">
        <span>影像上传</span>
        <span>{{ uavUploadProgress }}%</span>
      </div>
      <el-progress :percentage="uavUploadProgress" :stroke-width="8" :show-text="false" />
      <p class="mt-1 text-xs text-[#7ea8c4]">{{ uavUploadMessage || '正在上传多光谱影像…' }}</p>
    </div>
    <RasterMetadataCard
      :file="inputParams.uploadMode === 'multi_band' ? uavMultiFile : null"
      :files="selectedBandFiles"
      image-type="无人机多光谱 / M3M"
      :band-count-override="inputParams.uploadMode === 'single_band' ? 4 : 0"
      :uploaded="inputsReady"
    />
  </section>
</template>

<script setup lang="ts">
import type { UploadFile } from 'element-plus'
import { CircleCheck, Document, Upload } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed } from 'vue'
import type { PrescriptionInputParams } from '@/api/business/prescription-task/types'
import {
  UAV_BAND_ROLE_LABELS,
  UAV_SINGLE_BAND_ROLES,
  type UavBandFileRole
} from '../../constants'
import RasterMetadataCard from './RasterMetadataCard.vue'

withDefaults(
  defineProps<{
    uavUploading?: boolean
    uavUploadProgress?: number
    uavUploadMessage?: string
  }>(),
  {
    uavUploading: false,
    uavUploadProgress: 0,
    uavUploadMessage: ''
  }
)

const inputParams = defineModel<PrescriptionInputParams>('inputParams', { required: true })
const uavMultiFile = defineModel<File | null>('uavMultiFile', { default: null })
const uavMultiUploaded = defineModel<boolean>('uavMultiUploaded', { default: false })
const uavSingleBandUploaded = defineModel<boolean>('uavSingleBandUploaded', { default: false })
const uavBandFiles = defineModel<Partial<Record<UavBandFileRole, File | null>>>('uavBandFiles', {
  default: () => ({})
})

const hasAnyBandFile = computed(() =>
  UAV_SINGLE_BAND_ROLES.some((role) => Boolean(uavBandFiles.value[role]))
)

const selectedBandFiles = computed(() =>
  UAV_SINGLE_BAND_ROLES.map((role) => uavBandFiles.value[role]).filter((file): file is File => Boolean(file))
)

const hasPendingFiles = computed(() => Boolean(uavMultiFile.value) || hasAnyBandFile.value)

const inputsReady = computed(() => {
  if (inputParams.value.uploadMode === 'single_band') {
    return uavSingleBandUploaded.value && !hasAnyBandFile.value
  }
  return uavMultiUploaded.value && !uavMultiFile.value
})

const acceptTiff = (raw: File | undefined): raw is File => {
  if (!raw) return false
  const name = raw.name.toLowerCase()
  if (!name.endsWith('.tif') && !name.endsWith('.tiff')) {
    ElMessage.warning('请选择 TIFF 格式影像（.tif / .tiff）')
    return false
  }
  return true
}

const handleMultiFileChange = (uploadFile: UploadFile) => {
  const raw = uploadFile.raw
  if (!acceptTiff(raw)) return
  uavMultiFile.value = raw
  uavMultiUploaded.value = false
}

const clearMultiFile = () => {
  uavMultiFile.value = null
  uavMultiUploaded.value = false
}

const startReplaceMulti = () => {
  uavMultiUploaded.value = false
  clearMultiFile()
}

const handleBandFileChange = (role: UavBandFileRole, uploadFile: UploadFile) => {
  const raw = uploadFile.raw
  if (!acceptTiff(raw)) return
  uavBandFiles.value = { ...uavBandFiles.value, [role]: raw }
  uavSingleBandUploaded.value = false
}

const clearBandFile = (role: UavBandFileRole) => {
  uavBandFiles.value = { ...uavBandFiles.value, [role]: null }
  uavSingleBandUploaded.value = false
}

const startReplaceBands = () => {
  uavSingleBandUploaded.value = false
  uavBandFiles.value = {}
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
