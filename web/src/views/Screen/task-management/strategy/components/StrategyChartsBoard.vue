<template>
  <section class="panel-frame grid h-full min-h-0 grid-cols-2 grid-rows-2 gap-4 rounded border border-[#26556f]/70 bg-[rgba(12,28,42,0.82)] p-3">
    <div class="chart-card flex flex-col rounded border border-[#26556f]/70 bg-[rgba(8,31,51,0.64)] p-2">
      <div class="chart-title mb-1 pl-1 text-left text-base font-semibold text-white">综合打击效能</div>
      <div ref="gaugeRef" class="chart-canvas h-full w-full"></div>
    </div>
    <div class="chart-card flex flex-col rounded border border-[#26556f]/70 bg-[rgba(8,31,51,0.64)] p-2">
      <div class="chart-title mb-1 pl-1 text-left text-base font-semibold text-white">红蓝能力雷达对比</div>
      <div ref="radarRef" class="chart-canvas h-full w-full"></div>
    </div>
    <div class="chart-card flex flex-col rounded border border-[#26556f]/70 bg-[rgba(8,31,51,0.64)] p-2">
      <div class="chart-title mb-1 pl-1 text-left text-base font-semibold text-white">兵力变化趋势</div>
      <div ref="lineRef" class="chart-canvas h-full w-full"></div>
    </div>
    <div class="chart-card flex flex-col rounded border border-[#26556f]/70 bg-[rgba(8,31,51,0.64)] p-2">
      <div class="chart-title mb-1 pl-1 text-left text-base font-semibold text-white">目标类型占比</div>
      <div ref="pieRef" class="chart-canvas h-full w-full"></div>
    </div>
  </section>
</template>

<script setup lang="ts">
import * as echarts from 'echarts'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useEchartsTooltipCarousel } from '@/hooks/useEchartsTooltipCarousel'

const gaugeRef = ref<HTMLElement | null>(null)
const radarRef = ref<HTMLElement | null>(null)
const lineRef = ref<HTMLElement | null>(null)
const pieRef = ref<HTMLElement | null>(null)

let gaugeChart: echarts.ECharts | null = null
let radarChart: echarts.ECharts | null = null
let lineChart: echarts.ECharts | null = null
let pieChart: echarts.ECharts | null = null

const gaugeTooltipCarousel = useEchartsTooltipCarousel({ interval: 2200, seriesIndex: 0, immediate: true })
const radarTooltipCarousel = useEchartsTooltipCarousel({ interval: 2200, seriesIndex: 0, immediate: true })
const lineTooltipCarousel = useEchartsTooltipCarousel({ interval: 2000, seriesIndex: 0, immediate: true })
const pieTooltipCarousel = useEchartsTooltipCarousel({ interval: 2200, seriesIndex: 0, immediate: true })

const tooltipStyle = {
  backgroundColor: 'rgba(8, 20, 33, 0.92)',
  borderColor: 'rgba(38, 85, 111, 0.72)',
  textStyle: { color: '#e6eef8' }
}
const chartTextColor = '#d4e7f7'
const accentTextColor = '#4eaef8'
const commonFontSize = 12
const commonLegend = {
  bottom: 6,
  left: 'center',
  textStyle: { color: chartTextColor, fontSize: commonFontSize },
  itemWidth: 10,
  itemHeight: 10
}

const initGauge = () => {
  if (!gaugeChart) return
  gaugeChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { ...tooltipStyle, trigger: 'item' },
    series: [
      {
        type: 'gauge',
        min: 0,
        max: 100,
        radius: '82%',
        axisLine: {
          lineStyle: {
            width: 36,
            color: [
              [0.25, '#ff5959'],
              [0.6, '#f7c33a'],
              [1, '#56d33f']
            ]
          }
        },
        progress: { show: false },
        pointer: {
          icon: 'path://M2 0 L92 4 L2 8 L0 4 Z',
          length: '44%',
          width: 9,
          offsetCenter: [0, '0%'],
          itemStyle: { color: '#4eaef8' }
        },
        axisTick: {
          distance: -28,
          splitNumber: 4,
          lineStyle: { color: '#d5e8ff', width: 1 }
        },
        splitLine: {
          distance: -28,
          length: 12,
          lineStyle: { color: '#f1f6ff', width: 2 }
        },
        axisLabel: {
          distance: -5,
          color: accentTextColor,
          fontSize: 11
        },
        detail: {
          valueAnimation: true,
          formatter: '{value}%',
          color: '#f1f7ff',
          fontSize: 24,
          offsetCenter: [0, '18%']
        },
        data: [{ value: 86, name: '综合打击效能' }]
      }
    ]
  })
}

const initRadar = () => {
  if (!radarChart) return
  radarChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { ...tooltipStyle, trigger: 'item' },
    legend: {
      ...commonLegend,
      data: ['红方', '蓝方']
    },
    radar: {
      center: ['50%', '42%'],
      radius: '54%',
      splitNumber: 4,
      name: { color: accentTextColor, fontSize: commonFontSize, fontWeight: 600 },
      splitLine: { lineStyle: { color: 'rgba(78, 174, 248, 0.28)' } },
      splitArea: { areaStyle: { color: ['rgba(12,28,42,0.55)', 'rgba(12,28,42,0.3)'] } },
      axisLine: { lineStyle: { color: 'rgba(78, 174, 248, 0.36)' } },
      indicator: [
        { name: '侦察感知', max: 100 },
        { name: '后勤保障', max: 100 },
        { name: '机动生存', max: 100 },
        { name: '火力打击', max: 100 },
        { name: '指挥控制', max: 100 }
      ]
    },
    series: [
      {
        type: 'radar',
        symbol: 'circle',
        symbolSize: 6,
        data: [
          {
            value: [84, 62, 58, 80, 76],
            name: '红方',
            lineStyle: { color: '#ff6363', width: 2 },
            itemStyle: { color: '#ff6363' },
            areaStyle: { color: 'rgba(255, 99, 99, 0.22)' }
          },
          {
            value: [74, 82, 80, 58, 72],
            name: '蓝方',
            lineStyle: { color: '#53a9ff', width: 2 },
            itemStyle: { color: '#53a9ff' },
            areaStyle: { color: 'rgba(83, 169, 255, 0.22)' }
          }
        ]
      }
    ]
  })
}

const initLine = () => {
  if (!lineChart) return
  lineChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { ...tooltipStyle, trigger: 'axis' },
    legend: {
      ...commonLegend,
      data: ['红方兵力', '蓝方兵力']
    },
    grid: { top: 24, right: 20, bottom: 52, left: 40 },
    xAxis: {
      type: 'category',
      data: ['5s', '10s', '15s', '20s', '25s', '30s'],
      axisLabel: { color: accentTextColor, fontSize: commonFontSize },
      axisLine: { lineStyle: { color: 'rgba(78, 174, 248, 0.32)' } }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      axisLabel: { color: accentTextColor, fontSize: commonFontSize, formatter: '{value}%' },
      splitLine: { lineStyle: { color: 'rgba(78, 174, 248, 0.18)' } }
    },
    series: [
      {
        name: '红方兵力',
        type: 'line',
        smooth: true,
        data: [100, 92, 85, 76, 68, 55],
        symbol: 'circle',
        symbolSize: 7,
        lineStyle: { width: 3, color: '#ff5959' },
        itemStyle: { color: '#ff5959' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(255, 89, 89, 0.2)' },
            { offset: 1, color: 'rgba(255, 89, 89, 0.02)' }
          ])
        }
      },
      {
        name: '蓝方兵力',
        type: 'line',
        smooth: true,
        data: [100, 98, 95, 92, 88, 85],
        symbol: 'circle',
        symbolSize: 7,
        lineStyle: { width: 3, color: '#53a9ff' },
        itemStyle: { color: '#53a9ff' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(83, 169, 255, 0.24)' },
            { offset: 1, color: 'rgba(83, 169, 255, 0.04)' }
          ])
        }
      }
    ]
  })
}

const initPie = () => {
  if (!pieChart) return
  pieChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { ...tooltipStyle, trigger: 'item' },
    legend: {
      ...commonLegend,
      data: ['指挥节点', '装甲装备', '有生力量', '后勤设施']
    },
    series: [
      {
        type: 'pie',
        radius: ['42%', '64%'],
        center: ['50%', '40%'],
        avoidLabelOverlap: true,
        padAngle: 4,
        itemStyle: {
          borderColor: 'rgba(12,28,42,1)',
          borderWidth: 3,
          borderRadius: 6
        },
        label: { show: false },
        data: [
          { value: 38, name: '指挥节点', itemStyle: { color: '#ff5959' } },
          { value: 42, name: '装甲装备', itemStyle: { color: '#53a9ff' } },
          { value: 12, name: '有生力量', itemStyle: { color: '#56d33f' } },
          { value: 8, name: '后勤设施', itemStyle: { color: '#f7be32' } }
        ]
      }
    ]
  })
}

const resizeAll = () => {
  gaugeChart?.resize()
  radarChart?.resize()
  lineChart?.resize()
  pieChart?.resize()
}

onMounted(() => {
  if (gaugeRef.value) gaugeChart = echarts.init(gaugeRef.value)
  if (radarRef.value) radarChart = echarts.init(radarRef.value)
  if (lineRef.value) lineChart = echarts.init(lineRef.value)
  if (pieRef.value) pieChart = echarts.init(pieRef.value)

  initGauge()
  initRadar()
  initLine()
  initPie()

  if (gaugeChart) gaugeTooltipCarousel.start(gaugeChart, 1)
  if (radarChart) radarTooltipCarousel.start(radarChart, 2)
  if (lineChart) lineTooltipCarousel.start(lineChart, 6)
  if (pieChart) pieTooltipCarousel.start(pieChart, 4)

  window.addEventListener('resize', resizeAll)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeAll)
  gaugeTooltipCarousel.dispose()
  radarTooltipCarousel.dispose()
  lineTooltipCarousel.dispose()
  pieTooltipCarousel.dispose()
  gaugeChart?.dispose()
  radarChart?.dispose()
  lineChart?.dispose()
  pieChart?.dispose()
  gaugeChart = null
  radarChart = null
  lineChart = null
  pieChart = null
})
</script>

<style scoped lang="scss">
.panel-frame {
  box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.24), 0 6px 20px rgba(0, 0, 0, 0.28);
  position: relative;
  backdrop-filter: blur(10px);

  &::before,
  &::after {
    content: '';
    position: absolute;
    width: 16px;
    height: 16px;
    border: 2px solid rgba(124, 197, 235, 0.78);
    pointer-events: none;
  }

  &::before {
    left: 0;
    top: 0;
    border-right: none;
    border-bottom: none;
  }

  &::after {
    right: 0;
    bottom: 0;
    border-left: none;
    border-top: none;
  }
}

.chart-card {
  box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.2), 0 4px 16px rgba(0, 0, 0, 0.22);
  transition: box-shadow 0.2s ease, border-color 0.2s ease;

  &:hover {
    border-color: rgba(124, 197, 235, 0.92);
    box-shadow: inset 0 0 22px rgba(104, 183, 224, 0.3), 0 8px 20px rgba(0, 0, 0, 0.26);
  }
}

.chart-canvas {
  min-height: 0;
  flex: 1;
}
</style>
