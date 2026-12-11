<template>
  <div class="water-stage-chart">
    <p class="mb-1.5 text-xs font-semibold text-cyan-200">各生育阶段灌溉分配</p>
    <div ref="chartRef" class="water-stage-chart__canvas" :style="{ height: `${chartHeight}px` }" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps<{
  stageRows: { label: string; value: string }[]
}>()

const chartRef = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

const chartData = computed(() =>
  props.stageRows
    .filter((row) => !row.label.includes('全季合计'))
    .map((row) => {
      const num = Number.parseFloat(String(row.value).replace(/[^\d.-]/g, ''))
      return {
        name: row.label.replace(/\s*\(mm\)\s*$/, ''),
        value: Number.isFinite(num) ? num : 0
      }
    })
    .filter((item) => item.value > 0)
)

const chartHeight = computed(() => Math.max(140, chartData.value.length * 36 + 48))

const buildOption = (): echarts.EChartsOption => {
  const names = chartData.value.map((item) => item.name)
  const values = chartData.value.map((item) => item.value)

  return {
    backgroundColor: 'transparent',
    grid: {
      left: 4,
      right: 48,
      top: 8,
      bottom: 4,
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(8, 20, 33, 0.92)',
      borderColor: 'rgba(38, 85, 111, 0.72)',
      textStyle: { color: '#e6eef8', fontSize: 12 },
      formatter: (params: unknown) => {
        const list = Array.isArray(params) ? params : [params]
        const item = list[0] as { name?: string; value?: number }
        return `${item.name ?? ''}<br/>灌溉量：<b>${item.value ?? 0} mm</b>`
      }
    },
    xAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: {
        lineStyle: { color: 'rgba(47, 98, 126, 0.35)', type: 'dashed' }
      },
      axisLabel: {
        color: '#9fc3dc',
        fontSize: 10
      }
    },
    yAxis: {
      type: 'category',
      data: names,
      inverse: true,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: '#d7ebfb',
        fontSize: 11,
        width: 88,
        overflow: 'truncate'
      }
    },
    series: [
      {
        type: 'bar',
        data: values,
        barWidth: 14,
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: '#2a6e97' },
            { offset: 1, color: '#7cc5eb' }
          ])
        },
        label: {
          show: true,
          position: 'right',
          color: '#9df58d',
          fontSize: 11,
          formatter: '{c} mm'
        }
      }
    ]
  }
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return

  if (!chartData.value.length) {
    chart?.clear()
    return
  }

  if (!chart) {
    chart = echarts.init(chartRef.value)
  }
  chart.setOption(buildOption(), true)
  chart.resize()
}

const handleResize = () => {
  chart?.resize()
}

watch(chartData, () => {
  void renderChart()
}, { deep: true })

onMounted(() => {
  void renderChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
  chart = null
})
</script>

<style scoped lang="scss">
.water-stage-chart__canvas {
  width: 100%;
  min-height: 140px;
}
</style>
