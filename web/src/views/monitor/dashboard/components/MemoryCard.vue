<template>
  <el-card class="resource-card" shadow="never">
    <template #header>
      <div class="resource-heading">
        <div><span>Memory</span><small>物理内存使用</small></div>
        <el-tag :type="statusType" size="small" effect="plain">{{ usage.toFixed(1) }}%</el-tag>
      </div>
    </template>
    <el-skeleton :loading="loading" animated :rows="4">
      <template #default>
        <div class="resource-primary">
          <strong>{{ formatBytes(data.physicalUsed || data.used) }}</strong>
          <span>总量 {{ formatBytes(data.physicalTotal || data.total) }}</span>
        </div>
        <el-progress :percentage="usage" :stroke-width="10" :show-text="false" :color="progressColor" />
        <dl class="resource-metrics">
          <div><dt>可用</dt><dd>{{ formatBytes(data.physicalFree || data.free) }}</dd></div>
          <div><dt>物理使用</dt><dd>{{ formatBytes(data.physicalUsed) }}</dd></div>
          <div><dt>交换空间</dt><dd>{{ formatBytes(data.swapUsed) }}</dd></div>
          <div><dt>交换总量</dt><dd>{{ formatBytes(data.swapTotal) }}</dd></div>
        </dl>
        <div class="resource-foot">当前值来自操作系统实时采样</div>
      </template>
    </el-skeleton>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { GetMemInfoRes } from '@/api/monitor/types';

const props = defineProps<{ data: GetMemInfoRes; loading: boolean }>();
const usage = computed(() => Math.max(0, Math.min(100, Number(props.data.physicalUsage ?? props.data.usage) || 0)));
const statusType = computed(() => usage.value > 90 ? 'danger' : usage.value > 75 ? 'warning' : 'success');
const progressColor = computed(() => usage.value > 90 ? '#ef4444' : usage.value > 75 ? '#f59e0b' : '#14b8a6');
const formatBytes = (bytes?: number | null) => {
  const value = Number(bytes);
  if (!Number.isFinite(value) || value <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const index = Math.min(units.length - 1, Math.floor(Math.log(value) / Math.log(1024)));
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
};
</script>

<style scoped lang="scss">
@import './resource-card';
</style>
