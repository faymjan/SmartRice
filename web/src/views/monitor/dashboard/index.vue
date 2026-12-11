<template>
  <main class="ops-dashboard">
    <header class="page-heading">
      <div>
        <div class="page-heading__eyebrow">OPERATIONS OVERVIEW</div>
        <h1>系统运行状态总览</h1>
        <p>服务、算法任务与本机资源的实时运维视图</p>
      </div>
      <div class="page-heading__actions">
        <span class="last-check">最后检查：{{ generatedAtLabel }}</span>
        <el-button :icon="Refresh" :loading="loading" @click="fetchDashboard(true)">立即刷新</el-button>
      </div>
    </header>

    <el-alert
      v-if="opsError"
      class="mb-4"
      type="warning"
      :closable="false"
      show-icon
      title="部分运维数据暂不可获取"
      :description="opsError"
    />

    <section class="kpi-grid" aria-label="核心运维指标">
      <article v-for="item in kpiCards" :key="item.key" class="kpi-card" :class="`kpi-card--${item.tone}`">
        <div class="kpi-card__icon"><el-icon><component :is="item.icon" /></el-icon></div>
        <div class="kpi-card__content">
          <div class="kpi-card__label">{{ item.label }}</div>
          <div class="kpi-card__value">{{ item.value }}<small v-if="item.unit">{{ item.unit }}</small></div>
          <div class="kpi-card__hint" :title="item.detail ?? item.hint">{{ item.hint }}</div>
        </div>
      </article>
    </section>

    <section class="dashboard-grid dashboard-grid--primary">
      <el-card class="panel-card trend-card" shadow="never">
        <template #header>
          <div class="panel-heading">
            <div>
              <h2>算法任务运行趋势</h2>
              <p>最近 7 天 · 栽培、RGB、多光谱、卫星</p>
            </div>
            <el-tag type="info" effect="plain">真实任务台账</el-tag>
          </div>
        </template>
        <el-skeleton :loading="loading && !summary" animated :rows="7">
          <template #default>
            <div v-if="hasTrendData" ref="trendChartRef" class="trend-chart" />
            <el-empty v-else-if="trendAvailable" description="最近 7 天暂无算法任务" :image-size="84" />
            <el-empty v-else description="任务趋势暂不可获取" :image-size="84" />
          </template>
        </el-skeleton>
      </el-card>

      <el-card class="panel-card health-card" shadow="never">
        <template #header>
          <div class="panel-heading">
            <div>
              <h2>核心服务健康矩阵</h2>
              <p>本地服务实测；外部供应商不主动消耗配额</p>
            </div>
          </div>
        </template>
        <el-skeleton :loading="loading && !summary" animated :rows="8">
          <template #default>
            <div v-if="services.length" class="service-matrix">
              <div v-for="service in services" :key="service.key" class="service-row">
                <span class="status-dot" :class="`status-dot--${service.status.toLowerCase()}`" />
                <div class="service-row__main">
                  <strong>{{ service.name }}</strong>
                  <span>{{ service.detail }}</span>
                </div>
                <div class="service-row__meta">
                  <el-tag size="small" effect="plain" :type="healthTagType(service.status)">
                    {{ serviceHealthLabel(service) }}
                  </el-tag>
                  <small>{{ service.latencyMs == null ? '—' : `${service.latencyMs} ms` }}</small>
                </div>
              </div>
            </div>
            <el-empty v-else description="服务状态暂不可获取" :image-size="84" />
          </template>
        </el-skeleton>
      </el-card>
    </section>

    <section>
      <div class="section-title">
        <div>
          <h2>主机与 JVM 资源</h2>
          <p>当前快照；系统未配置历史时序采集，因此不生成虚假趋势</p>
        </div>
      </div>
      <div class="resource-grid">
        <CpuCard :data="systemInfo.cpu" :loading="systemLoading" />
        <MemoryCard :data="systemInfo.memory" :loading="systemLoading" />
        <JvmCard :data="systemInfo.jvm" :loading="systemLoading" />
      </div>
    </section>

    <section class="dashboard-grid dashboard-grid--secondary">
      <el-card class="panel-card storage-card" shadow="never">
        <template #header>
          <div class="panel-heading">
            <div>
              <h2>数据与存储服务</h2>
              <p>连接状态与可安全获取的实时容量指标</p>
            </div>
          </div>
        </template>
        <el-skeleton :loading="loading && !summary" animated :rows="6">
          <template #default>
            <div class="storage-grid">
              <article v-for="item in storageItems" :key="item.key" class="storage-item">
                <div class="storage-item__head">
                  <strong>{{ item.name }}</strong>
                  <el-tag size="small" effect="plain" :type="healthTagType(item.status)">{{ healthLabel(item.status) }}</el-tag>
                </div>
                <div class="storage-item__value">{{ item.value }}</div>
                <div class="storage-item__detail">{{ item.detail }}</div>
              </article>
            </div>
            <div v-if="visibleDisks.length" class="disk-summary">
              <div class="disk-summary__title">本机磁盘</div>
              <div v-for="disk in visibleDisks" :key="`${disk.dirName}-${disk.mountPoint}`" class="disk-row">
                <span class="disk-row__name" :title="disk.mountPoint">{{ disk.dirName }}</span>
                <el-progress
                  class="disk-row__progress"
                  :percentage="safePercent(disk.usage)"
                  :color="usageColor(disk.usage)"
                  :stroke-width="8"
                  :show-text="false"
                />
                <span class="disk-row__numbers">{{ formatBytes(disk.used) }} / {{ formatBytes(disk.total) }}</span>
              </div>
            </div>
          </template>
        </el-skeleton>
      </el-card>

      <el-card class="panel-card events-card" shadow="never">
        <template #header>
          <div class="panel-heading">
            <div>
              <h2>最近异常与运维事件</h2>
              <p>最近 24 小时 · 只读聚合现有任务与图层台账</p>
            </div>
          </div>
        </template>
        <el-skeleton :loading="loading && !summary" animated :rows="6">
          <template #default>
            <div v-if="recentEvents.length" class="event-list">
              <article v-for="event in recentEvents" :key="`${event.module}-${event.referenceId}-${event.time}`" class="event-row">
                <div class="event-row__time">{{ formatTime(event.time) }}</div>
                <div class="event-row__body">
                  <div><el-tag size="small" type="danger" effect="plain">{{ moduleLabel(event.module) }}</el-tag><strong>{{ event.event }}</strong></div>
                  <p>{{ event.detail }} · ID {{ event.referenceId }}</p>
                </div>
              </article>
            </div>
            <el-empty v-else-if="recentEventsAvailable" description="最近 24 小时无可展示异常" :image-size="84" />
            <el-empty v-else description="最近异常暂不可获取" :image-size="84" />
          </template>
        </el-skeleton>
      </el-card>
    </section>
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue';
import * as echarts from 'echarts';
import { CircleCheckFilled, Coin, DataLine, MapLocation, Refresh, WarningFilled } from '@element-plus/icons-vue';
import { getOpsDashboardSummary, getSystemInfo } from '@/api/monitor';
import type {
  GetAllInfoRes,
  GetCpuInfoRes,
  GetJvmInfoRes,
  GetMemInfoRes,
  GetSysFileInfoRes,
  GetSysInfoRes,
  OpsDashboardSummary,
  OpsHealthStatus,
  OpsServiceHealth,
} from '@/api/monitor/types';
import { appLogger } from '@/utils/logger';
import CpuCard from './components/CpuCard.vue';
import MemoryCard from './components/MemoryCard.vue';
import JvmCard from './components/JvmCard.vue';

const emptySystemInfo = (): GetAllInfoRes => ({
  cpu: {} as GetCpuInfoRes,
  memory: {} as GetMemInfoRes,
  jvm: {} as GetJvmInfoRes,
  system: {
    computerName: '', computerIp: '', osName: '', osArch: '', osVersion: '', bootTime: '', uptime: 0,
    user: '', processCount: 0, threadCount: 0, systemLoad1: 0, systemLoad5: 0, systemLoad15: 0,
    manufacturer: '', model: '', serialNumber: '', firmwareVersion: '', networkInterfaces: [],
  } as GetSysInfoRes,
  files: [] as GetSysFileInfoRes[],
});

const loading = ref(true);
const systemLoading = ref(true);
const opsError = ref('');
const summary = ref<OpsDashboardSummary | null>(null);
const systemInfo = ref<GetAllInfoRes>(emptySystemInfo());
const trendChartRef = ref<HTMLDivElement | null>(null);
let trendChart: echarts.ECharts | null = null;
let refreshTimer: ReturnType<typeof setInterval> | undefined;

const services = computed(() => summary.value?.services ?? []);
const recentEvents = computed(() => summary.value?.recentEvents ?? []);
const recentEventsAvailable = computed(() => summary.value?.recentEventsAvailable === true);
const trendAvailable = computed(() => summary.value?.taskTrendAvailable === true);
const hasTrendData = computed(() => (summary.value?.taskTrend ?? []).some((point) => point.total > 0));
const visibleDisks = computed(() => Array.from(new Map(
  systemInfo.value.files.map((disk) => [`${disk.dirName}|${disk.mountPoint}`, disk]),
).values()));
const generatedAtLabel = computed(() => (summary.value ? new Date(summary.value.generatedAt).toLocaleString('zh-CN', { hour12: false }) : '尚未获取'));

const kpiCards = computed(() => {
  const health = summary.value?.healthSummary;
  const tasks = summary.value?.taskSummary;
  const minio = summary.value?.dataStorage.minio;
  const geoserver = summary.value?.dataStorage.geoserver;
  const minioCount = typeof minio?.objectCount === 'number'
    ? `${minio.objectCountExact ? '' : '≥'}${minio.objectCount.toLocaleString()}`
    : '--';
  const geoCount = typeof geoserver?.businessLayerCount === 'number' ? geoserver.businessLayerCount.toLocaleString() : '--';
  const unavailableReferences = safeCount(geoserver?.unavailableReferences);
  const probedTotal = safeCount(health?.checked) ?? 0;
  const probedHealthy = safeCount(health?.healthy) ?? 0;
  const abnormalServices = safeCount(health?.abnormal) ?? 0;
  const externalUnprobed = safeCount(health?.externalUnprobed) ?? 0;
  return [
    {
      key: 'health', label: '已探测服务正常', value: health ? `${probedHealthy} / ${probedTotal}` : '--', unit: '',
      hint: health ? `${abnormalServices} 异常 · ${externalUnprobed} 外部服务未主动探测` : '暂无监控数据',
      tone: health && abnormalServices > 0 ? 'danger' : 'success', icon: CircleCheckFilled,
    },
    {
      key: 'today-tasks', label: '今日算法任务', value: tasks?.available ? String(tasks.todayTotal ?? 0) : '--', unit: '项',
      hint: tasks?.available ? taskStatusHint(tasks) : '暂无监控数据',
      detail: tasks?.available ? taskStatusDetail(tasks.todayStatusCounts) : undefined,
      tone: (tasks?.todayFailed ?? 0) > 0 ? 'warning' : 'primary', icon: DataLine,
    },
    {
      key: 'success-rate', label: '任务成功率（24h）', value: tasks?.successRate24h == null ? '--' : String(tasks.successRate24h),
      unit: tasks?.successRate24h == null ? '' : '%',
      hint: tasks?.available ? `${tasks.last24hTotal ?? 0} 项真实任务 · ${tasks.last24hFailed ?? 0} 失败` : '暂无监控数据',
      tone: (tasks?.last24hFailed ?? 0) > 0 ? 'warning' : 'success', icon: WarningFilled,
    },
    {
      key: 'minio', label: 'MinIO 对象', value: minioCount, unit: minioCount === '--' ? '' : '个',
      hint: minio?.detail ?? '暂无监控数据', tone: minio?.status === 'HEALTHY' ? 'primary' : 'danger', icon: Coin,
    },
    {
      key: 'geoserver', label: 'GeoServer 业务图层', value: geoCount, unit: geoCount === '--' ? '' : '层',
      hint: unavailableReferences == null ? '引用状态暂不可获取' : `${unavailableReferences} 条不可用引用`,
      tone: geoserver?.status === 'HEALTHY' && unavailableReferences === 0 ? 'success' : 'warning', icon: MapLocation,
    },
  ];
});

const storageItems = computed(() => {
  const data = summary.value?.dataStorage;
  if (!data) return [];
  return [
    { key: 'postgres', name: 'PostgreSQL', status: data.postgres.status, value: formatBytes(data.postgres.sizeBytes), detail: `${data.postgres.activeConnections ?? 0} 个活动连接 · ${data.postgres.latencyMs} ms` },
    { key: 'redis', name: 'Redis', status: data.redis.status, value: formatBytes(data.redis.usedMemoryBytes), detail: `${data.redis.keyCount ?? 0} 个键 · ${data.redis.latencyMs} ms` },
    { key: 'minio', name: 'MinIO', status: data.minio.status, value: typeof data.minio.objectCount === 'number' ? `${data.minio.objectCountExact ? '' : '≥'}${data.minio.objectCount} 个对象` : '暂无对象统计', detail: `${data.minio.detail} · ${data.minio.latencyMs} ms` },
    { key: 'geoserver', name: 'GeoServer', status: data.geoserver.status, value: typeof data.geoserver.businessLayerCount === 'number' ? `${data.geoserver.businessLayerCount} 个业务图层` : '暂无图层统计', detail: `${safeCount(data.geoserver.unavailableReferences) == null ? '引用状态暂不可获取' : `${safeCount(data.geoserver.unavailableReferences)} 条不可用引用`} · ${data.geoserver.latencyMs} ms` },
  ];
});

function renderTrendChart() {
  if (!hasTrendData.value || !trendChartRef.value || !summary.value) {
    trendChart?.dispose();
    trendChart = null;
    return;
  }
  trendChart ??= echarts.init(trendChartRef.value);
  const rows = summary.value.taskTrend;
  trendChart.setOption({
    animationDuration: 350,
    color: ['#2563eb', '#10b981', '#ef4444'],
    tooltip: {
      trigger: 'axis',
      formatter: (params: Array<{ dataIndex: number; marker: string; seriesName: string; value: number }>) => {
        const index = params[0]?.dataIndex ?? 0;
        const row = rows[index];
        const series = params.map((item) => `${item.marker}${item.seriesName}：${item.value}`).join('<br/>');
        return `${row.date}<br/>${series}<br/><span style="color:#94a3b8">栽培 ${row.cultivation} · RGB ${row.rgb} · 多光谱 ${row.multispectral} · 卫星 ${row.satellite}</span>`;
      },
    },
    legend: { top: 0, right: 4, data: ['总任务', '成功', '失败'], textStyle: { color: '#64748b' } },
    grid: { left: 42, right: 18, top: 44, bottom: 34, containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: rows.map((row) => row.date), axisLine: { lineStyle: { color: '#cbd5e1' } }, axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', minInterval: 1, axisLabel: { color: '#64748b' }, splitLine: { lineStyle: { type: 'dashed', color: '#e2e8f0' } } },
    series: [
      { name: '总任务', type: 'line', data: rows.map((row) => row.total), symbolSize: 7, areaStyle: { opacity: 0.08 } },
      { name: '成功', type: 'line', data: rows.map((row) => row.success), symbolSize: 7 },
      { name: '失败', type: 'line', data: rows.map((row) => row.failed), symbolSize: 7 },
    ],
  });
}

async function fetchDashboard(forceRefresh = false) {
  loading.value = true;
  systemLoading.value = true;
  opsError.value = '';
  const [opsResult, systemResult] = await Promise.allSettled([getOpsDashboardSummary(forceRefresh), getSystemInfo()]);
  if (opsResult.status === 'fulfilled') summary.value = opsResult.value;
  else { opsError.value = '任务、服务或存储状态获取失败；资源监控仍可独立显示。'; appLogger.error('运维总览获取失败', opsResult.reason); }
  if (systemResult.status === 'fulfilled') systemInfo.value = systemResult.value;
  else { opsError.value = opsError.value || '主机资源状态暂不可获取。'; appLogger.error('系统资源获取失败', systemResult.reason); }
  loading.value = false;
  systemLoading.value = false;
  await nextTick();
  renderTrendChart();
}

function healthTagType(status: OpsHealthStatus) {
  if (status === 'HEALTHY') return 'success';
  if (status === 'DEGRADED') return 'warning';
  if (status === 'DOWN') return 'danger';
  return 'info';
}
function healthLabel(status: OpsHealthStatus) { return { HEALTHY: '正常', DEGRADED: '降级', DOWN: '异常', UNKNOWN: '未知' }[status]; }
function serviceHealthLabel(service: OpsServiceHealth) {
  return !service.checked && service.probeMode === 'EXTERNAL_UNPROBED' ? '未主动探测' : healthLabel(service.status);
}
function taskStatusHint(tasks: NonNullable<OpsDashboardSummary['taskSummary']>) {
  const buckets = [
    [safeCount(tasks.todaySuccess), '成功'],
    [safeCount(tasks.todayFailed), '失败'],
    [safeCount(tasks.todayRunning), '运行中'],
    [safeCount(tasks.todayPending), '待执行'],
    [safeCount(tasks.todayCancelled), '已取消'],
    [safeCount(tasks.todayTimeout), '超时'],
    [safeCount(tasks.todayOther), '其他'],
  ] as const;
  const visible = buckets.filter(([count]) => (count ?? 0) > 0).map(([count, label]) => `${count} ${label}`);
  return visible.length ? visible.join(' · ') : '今日暂无任务';
}
function taskStatusDetail(statusCounts?: Record<string, number | string>) {
  if (!statusCounts) return '暂无状态明细';
  const rows = Object.entries(statusCounts).map(([status, count]) => `${status} ${safeCount(count) ?? 0}`);
  return rows.length ? `真实状态：${rows.join('、')}` : '今日暂无任务';
}
function moduleLabel(module: string) { return ({ cultivation: '栽培', rgb: 'RGB', multispectral: '多光谱', satellite: '卫星', geoserver: 'GeoServer' } as Record<string, string>)[module] ?? module; }
function formatTime(value: string) { return new Date(value).toLocaleString('zh-CN', { hour12: false, month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }); }
function safeCount(value?: number | string | null) {
  const count = Number(value);
  return Number.isSafeInteger(count) && count >= 0 ? count : null;
}
function formatBytes(bytes?: number | null) {
  const value = Number(bytes);
  if (!Number.isFinite(value) || value <= 0) return '暂无容量数据';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const index = Math.min(units.length - 1, Math.floor(Math.log(value) / Math.log(1024)));
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
}
function safePercent(value?: number | null) { const number = Number(value); return Number.isFinite(number) ? Math.max(0, Math.min(100, number)) : 0; }
function usageColor(value?: number | null) { const usage = safePercent(value); return usage > 90 ? '#ef4444' : usage > 80 ? '#f59e0b' : '#14b8a6'; }
function resizeChart() { trendChart?.resize(); }

onMounted(() => {
  fetchDashboard();
  refreshTimer = setInterval(() => fetchDashboard(), 60_000);
  window.addEventListener('resize', resizeChart);
});
onUnmounted(() => {
  if (refreshTimer) clearInterval(refreshTimer);
  window.removeEventListener('resize', resizeChart);
  trendChart?.dispose();
});
</script>

<style scoped lang="scss">
.ops-dashboard { min-height: 100%; padding: 22px; color: #172033; background: #f4f7fa; }
.page-heading { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; margin-bottom: 18px;
  h1 { margin: 2px 0 4px; font-size: 25px; line-height: 1.25; }
  p { margin: 0; color: #64748b; font-size: 13px; }
}
.page-heading__eyebrow { color: #0f766e; font-size: 11px; font-weight: 700; letter-spacing: .12em; }
.page-heading__actions { display: flex; align-items: center; gap: 12px; }
.last-check { color: #64748b; font-size: 12px; white-space: nowrap; }
.kpi-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px; }
.kpi-card { position: relative; display: flex; min-height: 116px; gap: 13px; padding: 18px; overflow: hidden; border: 1px solid #e2e8f0; border-radius: 12px; background: #fff; box-shadow: 0 4px 16px rgba(15, 23, 42, .035); }
.kpi-card::before { position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--tone); content: ''; }
.kpi-card--success { --tone: #10b981; --tone-soft: #ecfdf5; }
.kpi-card--primary { --tone: #2563eb; --tone-soft: #eff6ff; }
.kpi-card--warning { --tone: #f59e0b; --tone-soft: #fffbeb; }
.kpi-card--danger { --tone: #ef4444; --tone-soft: #fef2f2; }
.kpi-card__icon { display: grid; width: 40px; height: 40px; flex: 0 0 auto; place-items: center; border-radius: 10px; color: var(--tone); background: var(--tone-soft); font-size: 20px; }
.kpi-card__content { min-width: 0; }
.kpi-card__label { color: #64748b; font-size: 12px; }
.kpi-card__value { margin: 4px 0 3px; color: #0f172a; font-size: 25px; font-weight: 750; line-height: 1.1; font-variant-numeric: tabular-nums; }
.kpi-card__value small { margin-left: 4px; color: #64748b; font-size: 12px; font-weight: 500; }
.kpi-card__hint { overflow: hidden; color: #64748b; font-size: 11px; line-height: 1.35; text-overflow: ellipsis; white-space: nowrap; }
.dashboard-grid { display: grid; gap: 16px; margin-bottom: 18px; }
.dashboard-grid--primary { grid-template-columns: minmax(0, 1.2fr) minmax(420px, .8fr); }
.dashboard-grid--secondary { grid-template-columns: minmax(0, 1.05fr) minmax(420px, .95fr); }
.panel-card { border: 1px solid #e2e8f0; border-radius: 12px; }
.panel-card :deep(.el-card__header) { padding: 15px 18px; border-bottom-color: #edf1f5; }
.panel-card :deep(.el-card__body) { padding: 16px 18px; }
.panel-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.panel-heading h2, .section-title h2 { margin: 0; color: #172033; font-size: 16px; }
.panel-heading p, .section-title p { margin: 4px 0 0; color: #7c8799; font-size: 11px; }
.trend-chart { width: 100%; height: 330px; }
.service-matrix { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.service-row { display: grid; grid-template-columns: 9px minmax(0, 1fr) auto; align-items: center; gap: 9px; min-height: 46px; padding: 8px 9px; border: 1px solid #edf1f5; border-radius: 8px; background: #fbfcfd; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #94a3b8; }
.status-dot--healthy { background: #10b981; box-shadow: 0 0 0 3px #d1fae5; }
.status-dot--degraded { background: #f59e0b; box-shadow: 0 0 0 3px #fef3c7; }
.status-dot--down { background: #ef4444; box-shadow: 0 0 0 3px #fee2e2; }
.service-row__main { display: flex; min-width: 0; flex-direction: column; }
.service-row__main strong { font-size: 12px; line-height: 1.3; }
.service-row__main span { overflow: hidden; color: #7c8799; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.service-row__meta { display: flex; align-items: flex-end; flex-direction: column; gap: 3px; }
.service-row__meta small { color: #94a3b8; font-size: 9px; font-variant-numeric: tabular-nums; }
.section-title { margin: 5px 0 12px; }
.resource-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 18px; }
.storage-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.storage-item { padding: 13px; border: 1px solid #e6ebf1; border-radius: 9px; background: #fbfcfd; }
.storage-item__head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.storage-item__head strong { font-size: 12px; }
.storage-item__value { margin: 10px 0 3px; color: #0f172a; font-size: 18px; font-weight: 700; font-variant-numeric: tabular-nums; }
.storage-item__detail { overflow: hidden; color: #7c8799; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.disk-summary { margin-top: 15px; padding-top: 13px; border-top: 1px solid #edf1f5; }
.disk-summary__title { margin-bottom: 8px; color: #475569; font-size: 12px; font-weight: 650; }
.disk-row { display: grid; grid-template-columns: 54px minmax(80px, 1fr) 150px; align-items: center; gap: 10px; min-height: 28px; }
.disk-row__name { overflow: hidden; color: #475569; font-size: 11px; text-overflow: ellipsis; white-space: nowrap; }
.disk-row__numbers { color: #64748b; font-size: 10px; text-align: right; font-variant-numeric: tabular-nums; }
.event-list { display: flex; flex-direction: column; }
.event-row { display: grid; grid-template-columns: 82px minmax(0, 1fr); gap: 12px; padding: 12px 0; border-bottom: 1px solid #edf1f5; }
.event-row:first-child { padding-top: 0; }
.event-row:last-child { padding-bottom: 0; border-bottom: 0; }
.event-row__time { padding-top: 3px; color: #7c8799; font-size: 10px; font-variant-numeric: tabular-nums; }
.event-row__body > div { display: flex; align-items: center; gap: 8px; }
.event-row__body strong { overflow: hidden; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.event-row__body p { margin: 4px 0 0; color: #7c8799; font-size: 10px; }
@media (max-width: 1600px) {
  .ops-dashboard { padding: 18px; }
  .kpi-grid { gap: 10px; }
  .kpi-card { min-height: 110px; gap: 10px; padding: 15px 12px; }
  .kpi-card__icon { width: 34px; height: 34px; font-size: 17px; }
  .kpi-card__value { font-size: 23px; }
  .kpi-card__hint { display: -webkit-box; white-space: normal; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
  .dashboard-grid--primary { grid-template-columns: minmax(0, 1.55fr) minmax(400px, .9fr); }
  .panel-card :deep(.el-card__header) { padding: 13px 14px; }
  .panel-card :deep(.el-card__body) { padding: 14px; }
  .service-matrix { grid-template-columns: 1fr; gap: 2px; }
  .service-row { min-height: 24px; gap: 7px; padding: 2px 6px; }
  .service-row__main { align-items: baseline; flex-direction: row; gap: 7px; }
  .service-row__main strong { flex: 0 0 auto; font-size: 11px; }
  .service-row__main span { font-size: 10px; }
  .service-row__meta { align-items: center; flex-direction: row; gap: 6px; }
  .service-row__meta :deep(.el-tag) { height: 18px; padding: 0 5px; font-size: 10px; line-height: 16px; }
}
@media (max-width: 1400px) { .dashboard-grid--secondary { grid-template-columns: 1fr; } }
@media (max-width: 1200px) { .dashboard-grid--primary { grid-template-columns: 1fr; } }
@media (max-width: 1100px) { .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .resource-grid { grid-template-columns: 1fr; } }
@media (max-width: 720px) { .ops-dashboard { padding: 14px; } .page-heading { align-items: flex-start; flex-direction: column; } .page-heading__actions { width: 100%; justify-content: space-between; } .kpi-grid, .service-matrix, .storage-grid { grid-template-columns: 1fr; } }
</style>
