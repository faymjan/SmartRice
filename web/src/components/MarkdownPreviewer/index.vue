<template>
  <div class="h-screen flex flex-col bg-gray-100">
    <div class="mb-4 flex justify-between h-12 items-center border-b border-gray-200 bg-white px-4">
      <el-button type="default" text :icon="ArrowLeft" @click="emit('back')">{{ backText }}</el-button>
      <div class="text-sm text-gray-600 truncate max-w-[60%] whitespace-nowrap">
        {{ title || titleFallback }}
      </div>
    </div>

    <el-card class="flex-1 mx-2 overflow-hidden p-0">
      <div class="h-full flex">
        <div class="w-72 border-r border-gray-200 overflow-auto p-3 bg-white">
          <MdCatalog
            :editorId="editorId"
            :scrollElement="scrollElementSelector"
            :mdHeadingId="mdHeadingIdFn"
            theme="light"
          />
        </div>

        <div
          v-loading="loading"
          :element-loading-text="loadingText"
          :id="scrollElementId"
          class="flex-1 overflow-auto p-4 bg-white relative"
        >
          <MdPreview :id="editorId" :modelValue="content" :mdHeadingId="mdHeadingIdFn" />
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowLeft } from '@element-plus/icons-vue'
import { MdCatalog, MdPreview } from 'md-editor-v3'
import 'md-editor-v3/lib/preview.css'

const props = defineProps<{
  title?: string
  titleFallback: string
  backText: string
  loading: boolean
  loadingText: string
  content: string
  /**
   * 用于生成稳定 DOM id，避免多实例页面时 md-editor-v3 内部注册冲突
   */
  stableId: string
}>()

const emit = defineEmits<{
  back: []
}>()

const editorId = computed(() => `md-preview-${props.stableId}`)
const scrollElementId = computed(() => `md-preview-scroll-${props.stableId}`)
const scrollElementSelector = computed(() => `#${scrollElementId.value}`)

const mdHeadingIdFn = ({ index }: { index: number }) => {
  return `${editorId.value}-heading-${index}`
}
</script>

