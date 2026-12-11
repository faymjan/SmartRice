<template>
  <div class="admin-empty-state">
    <el-icon :size="30"><Document /></el-icon>
    <strong>{{ title }}</strong>
    <p>{{ description }}</p>
    <el-button v-if="actionLabel" type="primary" plain size="small" @click="emit('action')">
      {{ actionLabel }}
    </el-button>
  </div>
</template>

<script setup lang="ts">
import { Document } from '@element-plus/icons-vue'

withDefaults(defineProps<{ title?: string; description?: string; actionLabel?: string }>(), {
  title: '暂无数据',
  description: '当前筛选条件下没有可展示的记录。',
  actionLabel: ''
})
const emit = defineEmits<{ (e: 'action'): void }>()
</script>

<style scoped lang="scss">
.admin-empty-state {
  display: flex;
  min-height: 190px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #94a3b8;

  strong { color: #385a55; font-size: 15px; }
  p { margin: 0; color: #849792; font-size: 13px; }
}
</style>
