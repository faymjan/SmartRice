<template>
  <el-card class="resource-card" shadow="never">
    <template #header>
      <div class="resource-heading">
        <div><span>CPU</span><small>当前主机负载</small></div>
        <el-tag :type="statusType" size="small" effect="plain">{{ statusText }}</el-tag>
      </div>
    </template>
    <el-skeleton :loading="loading" animated :rows="4">
      <template #default>
        <div class="resource-primary">
          <strong>{{ usage.toFixed(1) }}%</strong>
          <span>{{ data.logicalCount || 0 }} 逻辑核 · {{ data.physicalCount || 0 }} 物理核</span>
        </div>
        <el-progress :percentage="usage" :stroke-width="10" :show-text="false" :color="progressColor" />
        <dl class="resource-metrics">
          <div><dt>用户</dt><dd>{{ number(data.userUsage).toFixed(1) }}%</dd></div>
          <div><dt>系统</dt><dd>{{ number(data.systemUsage).toFixed(1) }}%</dd></div>
          <div><dt>当前频率</dt><dd>{{ frequency(data.currentFreq) }}</dd></div>
          <div><dt>最大频率</dt><dd>{{ frequency(data.maxFreq) }}</dd></div>
        </dl>
        <div class="resource-foot" :title="data.name">{{ data.name || 'CPU 型号暂不可获取' }}</div>
      </template>
    </el-skeleton>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { GetCpuInfoRes } from '@/api/monitor/types';

const props = withDefaults(defineProps<{ data: GetCpuInfoRes; loading?: boolean }>(), { loading: false });
const number = (value?: number | null) => Number.isFinite(Number(value)) ? Number(value) : 0;
const usage = computed(() => Math.max(0, Math.min(100, number(props.data.totalUsage))));
const statusType = computed(() => usage.value > 80 ? 'danger' : usage.value > 60 ? 'warning' : 'success');
const statusText = computed(() => usage.value > 80 ? '高负载' : usage.value > 60 ? '中负载' : '正常');
const progressColor = computed(() => usage.value > 80 ? '#ef4444' : usage.value > 60 ? '#f59e0b' : '#14b8a6');
const frequency = (value?: number | null) => value ? `${(number(value) / 1_000_000_000).toFixed(2)} GHz` : '暂无数据';
</script>

<style scoped lang="scss">
@import './resource-card';
</style>
