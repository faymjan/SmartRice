<template>
  <div class="entity-details h-full flex flex-col">
    <div class="rows flex-1">
      <div class="row"><span class="label">名称：</span><span class="value">{{ entityInfo?.name || '-' }}</span></div>
      <div class="row"><span class="label">编码：</span><span class="value">{{ entityInfo?.code || '-' }}</span></div>
      <div class="row"><span class="label">类型ID：</span><span class="value">{{ entityInfo?.typeId || '-' }}</span></div>
      <div class="row"><span class="label">ID：</span><span class="value">{{ entityInfo?.id || '-' }}</span></div>
    </div>
    <div class="actions mt-auto flex gap-2 justify-end">
      <el-button @click="$emit('close', 'red')">关闭</el-button>
      <el-button type="primary" @click="$emit('edit-entity', entityInfo)">编辑</el-button>
      <el-button type="danger" @click="$emit('delete-entity', entityInfo)">删除</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ entityInfo: any }>()
defineEmits<{
  (e: 'close', side: string): void
  (e: 'edit-entity', entity: any): void
  (e: 'delete-entity', entity: any): void
}>()
</script>

<style scoped>
.row { display: grid; grid-template-columns: 90px 1fr; gap: 6px 10px; margin-bottom: 6px; font-size: 13px; }
.label { color: #9db7d6; text-align: right; }
.value { color: #e6f0ff; }
</style>

