<template>
  <div class="stats-board flex h-full min-h-0 flex-1 flex-col gap-4">
    <metric-cards
      :total-entities="totalEntities"
      :total-weapon-models="totalWeaponModels"
      :red-count="redCount"
      :blue-count="blueCount"
    />

    <div class="flex min-h-0 flex-1 flex-row justify-between gap-3">
      <!-- 左侧内容 -->
      <div class="left flex w-[450px] min-h-0 flex-col gap-3">
        <div class="chart-card flex min-h-0 flex-1 flex-col rounded-lg border border-[#26556f]/70 bg-[rgba(12,28,42,0.82)] p-3.5">
          <div class="mb-2 text-lg font-semibold text-white">模型资源类型统计</div>
          <div ref="resourceTypeChartRef" class="flex-1 w-full"></div>
        </div>
        <div class="chart-card flex min-h-0 flex-1 flex-col gap-3 rounded-lg border border-[#26556f]/70 bg-[rgba(12,28,42,0.82)] p-3.5">
          <div class="mb-2 text-lg font-semibold text-white">空天地海作战单位统计</div>
          <div ref="militaryTypeChartRef" class="flex-1 w-full"></div>
        </div>
      </div>
      <!-- 右侧内容 -->
      <div class="right chart-card min-h-0 flex-1 flex flex-col overflow-hidden rounded-lg border border-[#26556f]/70 bg-[rgba(12,28,42,0.82)] p-3.5">
        <div class="mb-3 flex items-center justify-between">
          <div class="text-lg font-semibold text-white">军事实体排行榜</div>
          <div class="text-xs text-[#9fc3dc]">TOP {{ rankingList.length }}</div>
        </div>

        <div class="mb-3 flex gap-2">
          <button
            v-for="item in metricTabs"
            :key="item.key"
            class="rank-tab rounded border px-3 py-1 text-xs"
            :class="{ active: activeMetric === item.key }"
            @click="activeMetric = item.key"
          >
            {{ item.label }}
          </button>
        </div>

        <div class="rank-header grid grid-cols-[62px_1fr_120px_120px_90px] items-center rounded border border-[#26556f]/60 px-3 py-2 text-sm font-semibold text-[#9fc3dc]">
          <span class="text-center">排名</span>
          <span class="pl-1">航空器名称</span>
          <span class="text-center">模型图片</span>
          <span class="text-center">实体类型</span>
          <span class="text-right">评分</span>
        </div>

        <div class="rank-scroll mt-2 flex min-h-0 flex-1 flex-col gap-2 overflow-hidden overflow-y-auto pr-1">
            <div
            v-for="(row, idx) in rankingList"
            :key="`${row.name}-${activeMetric}`"
            class="rank-row grid grid-cols-[62px_1fr_120px_120px_90px] items-center rounded border border-[#26556f]/40 px-3 py-2 text-xs text-[#d8e9f6]"
          >
            <div class="rank-no text-center font-mono text-sm font-semibold" :class="{ top3: idx < 3 }">#{{ idx + 1 }}</div>
            <div class="truncate pl-1 text-sm font-medium">{{ row.name }}</div>
            <div class="flex justify-center">
              <img
                class="h-10 w-[92px] rounded border border-[#26556f]/50 object-cover"
                :src="row.imageUrl"
                :alt="row.name"
              />
            </div>
            <div class="text-center text-sm font-medium tracking-wide text-[#9fc3dc]">{{ row.typeCode }}</div>
            <div class="text-right font-mono text-sm font-semibold text-[#8ed7ff]">{{ row[activeMetric] }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script lang="ts" setup>
import * as echarts from 'echarts'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useEchartsTooltipCarousel } from '@/hooks/useEchartsTooltipCarousel'
import MetricCards from './MetricCards.vue'

const totalEntities = ref(0)
const totalWeaponModels = ref(0)
const redCount = ref(0)
const blueCount = ref(0)

const resourceTypeChartRef = ref<HTMLElement | null>(null)
const militaryTypeChartRef = ref<HTMLElement | null>(null)
let resourceTypeChart: echarts.ECharts | null = null
let militaryTypeChart: echarts.ECharts | null = null
const resourceTypeTooltipCarousel = useEchartsTooltipCarousel({ interval: 2200, seriesIndex: 0, immediate: true })
const militaryTypeTooltipCarousel = useEchartsTooltipCarousel({ interval: 2200, seriesIndex: 0, immediate: true })

type MetricKey = 'attackScore' | 'defenseScore' | 'carryScore'

interface RankEntity {
  name: string
  typeCode: 'AIR' | 'LAND' | 'SEA' | 'SPACE'
  imageUrl: string
  attackScore: number
  defenseScore: number
  carryScore: number
}

const metricTabs: Array<{ key: MetricKey; label: string }> = [
  { key: 'attackScore', label: '战斗力' },
  { key: 'defenseScore', label: '防御力' },
  { key: 'carryScore', label: '运载能力' }
]
const activeMetric = ref<MetricKey>('attackScore')
const mockNames = ['J-20A', 'Y-20', '055型驱逐舰', 'HQ-9B', '东风-17', '海上巡逻机', '天基侦察平台', '空警-500']
const mockTypes: Array<RankEntity['typeCode']> = ['AIR', 'LAND', 'SEA', 'SPACE']
const rankingMockData = ref<RankEntity[]>(
  Array.from({ length: 50 }, (_, idx) => {
    const baseName = mockNames[idx % mockNames.length]
    const typeCode = mockTypes[idx % mockTypes.length]
    const seq = String(idx + 1).padStart(2, '0')
    const attackScore = Math.min(99, 62 + ((idx * 7) % 38))
    const defenseScore = Math.min(99, 60 + ((idx * 9) % 40))
    const carryScore = Math.min(99, 58 + ((idx * 11) % 42))
    return {
      name: `${baseName}-${seq}`,
      typeCode,
      imageUrl: `https://dummyimage.com/152x80/173447/d9ecff&text=${encodeURIComponent(baseName)}-${seq}`,
      attackScore,
      defenseScore,
      carryScore
    }
  })
)

const rankingList = computed(() => {
  return [...rankingMockData.value].sort((a, b) => b[activeMetric.value] - a[activeMetric.value]).slice(0, 25)
})

const refreshResourceTypeChart = () => {
  if (!resourceTypeChart) return
  resourceTypeChart.setOption({
    backgroundColor: 'transparent',
    grid: { top: 30, right: 14, bottom: 24, left: 34, containLabel: true },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(8, 20, 33, 0.9)',
      borderColor: 'rgba(38, 85, 111, 0.72)',
      textStyle: { color: '#e6eef8' }
    },
    xAxis: {
      type: 'category',
      data: ['主模型', '贴图', '材质', '压缩包'],
      axisLabel: { color: '#c9dff1' },
      axisLine: { lineStyle: { color: 'rgba(38, 85, 111, 0.62)' } },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#9eb8d4' },
      splitLine: { lineStyle: { color: 'rgba(38, 85, 111, 0.22)' } }
    },
    series: [
      {
        type: 'bar',
        data: [34, 118, 52, 16],
        barWidth: 18,
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#89d6ff' },
            { offset: 1, color: '#2a6e97' }
          ])
        },
        label: {
          show: true,
          position: 'top',
          color: '#e6eef8'
        }
      }
    ]
  })
}

const refreshMilitaryTypeChart = () => {
  if (!militaryTypeChart) return
  militaryTypeChart.setOption({
    backgroundColor: 'transparent',
    color: ['#5bb4ff', '#ff8f6b', '#6de2ad', '#d6a7ff'],
    legend: {
      orient: 'vertical',
      right: 10,
      top: 'center',
      textStyle: { color: '#b8c6db', fontSize: 12 },
      itemWidth: 10,
      itemHeight: 10
    },
    tooltip: {
      trigger: 'item',
      backgroundColor: 'rgba(8, 20, 33, 0.9)',
      borderColor: 'rgba(38, 85, 111, 0.72)',
      textStyle: { color: '#e6eef8' }
    },
    series: [
      {
        type: 'pie',
        radius: ['45%', '68%'],
        center: ['50%', '50%'],
        avoidLabelOverlap: true,
        padAngle: 5,
        itemStyle: {
          borderColor: 'rgba(12,28,42,1)',
          borderWidth: 2,
          borderRadius: 5
        },
        label: {
          show: true,
          formatter: '{b}\n{c}',
          color: '#d9ecff',
          fontSize: 11
        },
        data: [
          { value: 36, name: '空中' },
          { value: 42, name: '地面' },
          { value: 28, name: '海上' },
          { value: 22, name: '天基' }
        ]
      }
    ]
  })
}

const computeMockStats = () => {
  totalEntities.value = 128
  redCount.value = 72
  blueCount.value = 56
  totalWeaponModels.value = 34
}

const handleResize = () => {
  resourceTypeChart?.resize()
  militaryTypeChart?.resize()
}

onMounted(() => {
  computeMockStats()
  if (resourceTypeChartRef.value) resourceTypeChart = echarts.init(resourceTypeChartRef.value)
  if (militaryTypeChartRef.value) militaryTypeChart = echarts.init(militaryTypeChartRef.value)
  refreshResourceTypeChart()
  refreshMilitaryTypeChart()
  if (resourceTypeChart) resourceTypeTooltipCarousel.start(resourceTypeChart, 4)
  if (militaryTypeChart) militaryTypeTooltipCarousel.start(militaryTypeChart, 4)
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  resourceTypeTooltipCarousel.dispose()
  militaryTypeTooltipCarousel.dispose()
  resourceTypeChart?.dispose()
  militaryTypeChart?.dispose()
  resourceTypeChart = null
  militaryTypeChart = null
})
</script>

<style scoped lang="scss">
.stats-board {
  .chart-card {
    box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.26), 0 6px 20px rgba(0, 0, 0, 0.25);
    transition: box-shadow 0.2s ease, border-color 0.2s ease;

    &:hover {
      border-color: rgba(124, 197, 235, 0.92);
      box-shadow: inset 0 0 22px rgba(104, 183, 224, 0.34), 0 8px 24px rgba(0, 0, 0, 0.3);
    }
  }

  .rank-tab {
    color: #9fc3dc;
    border-color: rgba(38, 85, 111, 0.5);
    background: rgba(20, 46, 63, 0.6);
    transition: all 0.2s ease;

    &.active {
      color: #eaf7ff;
      border-color: rgba(124, 197, 235, 0.92);
      box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
      background: rgba(35, 74, 98, 0.8);
    }
  }

  .rank-row {
    background: rgba(16, 37, 52, 0.55);
    transition: all 0.2s ease;

    &:hover {
      border-color: rgba(124, 197, 235, 0.86);
      background: rgba(24, 54, 74, 0.76);
      box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.2);
    }

    .rank-no.top3 {
      color: #ffd57a;
      text-shadow: 0 0 8px rgba(255, 213, 122, 0.45);
    }
  }

  .rank-scroll {
    scrollbar-width: thin;
    scrollbar-color: rgba(124, 197, 235, 0.7) rgba(20, 46, 63, 0.45);

    &::-webkit-scrollbar {
      width: 8px;
    }

    &::-webkit-scrollbar-track {
      background: linear-gradient(180deg, rgba(20, 46, 63, 0.42), rgba(14, 34, 48, 0.62));
      border-radius: 9999px;
      border: 1px solid rgba(38, 85, 111, 0.38);
    }

    &::-webkit-scrollbar-thumb {
      background: linear-gradient(180deg, rgba(150, 218, 252, 0.82), rgba(76, 148, 187, 0.92));
      border-radius: 9999px;
      border: 1px solid rgba(170, 226, 255, 0.55);
      box-shadow: inset 0 0 6px rgba(208, 241, 255, 0.35), 0 0 8px rgba(84, 164, 206, 0.35);
    }

    &::-webkit-scrollbar-thumb:hover {
      background: linear-gradient(180deg, rgba(176, 229, 255, 0.95), rgba(92, 170, 212, 0.98));
      box-shadow: inset 0 0 8px rgba(220, 246, 255, 0.45), 0 0 10px rgba(106, 187, 228, 0.45);
    }
  }
}
</style>
