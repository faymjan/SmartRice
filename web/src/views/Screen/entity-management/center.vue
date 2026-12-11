<template>
  <div class="center h-full flex flex-col">
    <div class="toolbar flex items-center gap-2 mb-2">
      <el-button type="primary" @click="$emit('add-entity')">新增实体</el-button>
      <el-button @click="onRefresh">刷新</el-button>
      <el-button @click="$emit('export-entity')">导出</el-button>
      <div class="spacer"></div>
    </div>
    <div class="content flex-1 grid grid-cols-1 gap-2">
      <slot name="entity-detail"></slot>
    </div>
  </div>
</template>

<script setup lang="ts">
const emit = defineEmits<{
  (e: 'add-entity'): void
  (e: 'refresh-entity', params: any): void
  (e: 'export-entity'): void
}>()
const onRefresh = () => {
  emit('refresh-entity', {})
}
</script>

<style scoped>
.spacer { flex: 1; }
</style>

