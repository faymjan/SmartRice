<template>
  <div
    v-if="visible"
    class="overlay-panel pointer-events-auto absolute left-1/2 top-[42%] z-[1000] w-[320px] -translate-x-1/2 rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.9)] px-4 py-3 shadow-[0_8px_24px_rgba(0,0,0,0.35)]"
  >
    <div class="mb-2 flex items-center justify-between">
      <div class="panel-title text-[15px] font-semibold text-[#d8f0ff]">施肥处方图</div>
      <el-button link class="history-link-btn" @click="emit('close')">关闭</el-button>
    </div>
    <el-checkbox v-model="layerVisible" @change="handleVisibleChange">显隐状态</el-checkbox>
    <p v-if="executionMode" class="mt-2 text-xs text-[#9fc3dc]">
      执行模式：{{ executionMode === 'quantitative' ? '定量' : executionMode === 'qualitative' ? '定性' : executionMode }}
    </p>
    <div v-if="summaryText" class="mt-2 rounded bg-[rgba(12,28,42,0.72)] p-2 text-[11px] leading-relaxed text-[#9fc3dc]">
      {{ summaryText }}
    </div>
    <div class="mt-3 flex gap-2">
      <el-button size="small" class="field-action-btn field-action-btn--success" :loading="downloading" @click="emit('download-zip')">
        下载 ZIP
      </el-button>
      <el-button size="small" class="field-action-btn" :loading="downloading" @click="emit('download-tif')">
        下载 TIF
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{
  visible: boolean
  executionMode?: string
  summaryText?: string
  downloading?: boolean
  modelValue?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'close'): void
  (e: 'download-zip'): void
  (e: 'download-tif'): void
}>()

const layerVisible = ref(props.modelValue ?? true)

watch(
  () => props.modelValue,
  (value) => {
    if (value !== undefined) layerVisible.value = value
  }
)

const handleVisibleChange = (value: boolean) => {
  emit('update:modelValue', value)
}
</script>

<style scoped lang="scss">
@import '../styles/screen-panel.scss';
</style>
