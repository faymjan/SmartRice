<template>
  <el-card class="resource-card" shadow="never">
    <template #header>
      <div class="resource-heading">
        <div><span>JVM</span><small>{{ data.version || '版本暂不可获取' }}</small></div>
        <el-tag :type="statusType" size="small" effect="plain">Heap {{ usage.toFixed(1) }}%</el-tag>
      </div>
    </template>
    <el-skeleton :loading="loading" animated :rows="4">
      <template #default>
        <div class="resource-primary">
          <strong>{{ formatBytes(data.heapUsed) }}</strong>
          <span>Heap 上限 {{ formatBytes(data.heapMax) }}</span>
        </div>
        <el-progress :percentage="usage" :stroke-width="10" :show-text="false" :color="progressColor" />
        <dl class="resource-metrics">
          <div><dt>活动线程</dt><dd>{{ data.threadCount || 0 }}</dd></div>
          <div><dt>峰值线程</dt><dd>{{ data.peakThreadCount || 0 }}</dd></div>
          <div><dt>守护线程</dt><dd>{{ data.daemonThreadCount || 0 }}</dd></div>
          <div><dt>运行时间</dt><dd>{{ formatUptime(data.runTime) }}</dd></div>
        </dl>
        <div class="resource-foot" :title="data.name">{{ data.name || 'JVM 信息暂不可获取' }}</div>
      </template>
    </el-skeleton>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { GetJvmInfoRes } from '@/api/monitor/types';

const props = defineProps<{ data: GetJvmInfoRes; loading: boolean }>();
const usage = computed(() => Math.max(0, Math.min(100, Number(props.data.memoryUsage) || 0)));
const statusType = computed(() => usage.value > 90 ? 'danger' : usage.value > 70 ? 'warning' : 'success');
const progressColor = computed(() => usage.value > 90 ? '#ef4444' : usage.value > 70 ? '#f59e0b' : '#14b8a6');
const formatBytes = (bytes?: number | null) => {
  const value = Number(bytes);
  if (!Number.isFinite(value) || value <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const index = Math.min(units.length - 1, Math.floor(Math.log(value) / Math.log(1024)));
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
};
const formatUptime = (milliseconds?: number | null) => {
  const totalMinutes = Math.max(0, Math.floor((Number(milliseconds) || 0) / 60000));
  const days = Math.floor(totalMinutes / 1440);
  const hours = Math.floor((totalMinutes % 1440) / 60);
  const minutes = totalMinutes % 60;
  return `${days}d ${hours}h ${minutes}m`;
};
</script>

<style scoped lang="scss">
@import './resource-card';
</style>
