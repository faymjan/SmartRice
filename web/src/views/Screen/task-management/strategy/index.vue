<template>
  <div class="task-strategy h-full min-h-0 w-full p-4">
    <div class="flex h-full min-h-0 gap-4">
      <TaskScenarioList class="h-full w-[360px] min-w-[340px]" />
      <div class="min-h-0 h-full w-full flex flex-col gap-4">
        <div class="metric-grid grid grid-cols-4 gap-3">
          <el-card
            v-for="item in taskMetrics"
            :key="item.key"
            shadow="always"
            class="data-card metric-card rounded-lg border"
            body-class="metric-body flex flex-row items-center justify-between p-4"
          >
            <div class="metric-title text-base font-bold">{{ item.label }}</div>
            <div class="metric-value">
              {{ item.value }}<span class="metric-unit">{{ item.unit }}</span>
            </div>
          </el-card>
        </div>
        <StrategyChartsBoard class="min-h-0 w-full flex-1" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import StrategyChartsBoard from './components/StrategyChartsBoard.vue'
import TaskScenarioList from './components/TaskScenarioList.vue'

interface TaskMetric {
  key: 'taskTotal' | 'trainingCount' | 'trainingDuration' | 'damageScore'
  label: string
  value: number
  unit: string
}

const taskMetrics = ref<TaskMetric[]>([
  { key: 'taskTotal', label: '任务总数', value: 128, unit: '项' },
  { key: 'trainingCount', label: '训练次数', value: 342, unit: '次' },
  { key: 'trainingDuration', label: '训练时长', value: 976, unit: 'h' },
  { key: 'damageScore', label: '毁伤评分', value: 86, unit: '分' }
])
</script>

<style scoped lang="scss">
.task-strategy {
  background: linear-gradient(135deg, #0c1c2a 0%, #1a2e47 100%);
  color: #e6f0ff;
}

.metric-grid {
  .metric-card {
    animation: card-breathe 3.2s ease-in-out infinite;
  }

  .metric-card:nth-child(2) {
    animation-delay: 0.35s;
  }

  .metric-card:nth-child(3) {
    animation-delay: 0.7s;
  }

  .metric-card:nth-child(4) {
    animation-delay: 1.05s;
  }
}

.metric-card {
  position: relative;
  border-color: rgba(96, 173, 214, 0.72);
  background: linear-gradient(90deg, rgba(22, 49, 67, 0.95) 0%, rgba(27, 59, 79, 0.88) 48%, rgba(18, 42, 58, 0.95) 100%);
  overflow: hidden;
  --el-card-border-color: rgba(96, 173, 214, 0.72);
  --el-card-bg-color: transparent;

  &::before {
    content: '';
    position: absolute;
    inset: 8px;
    border: 1px solid rgba(138, 208, 244, 0.58);
    pointer-events: none;
  }

  &::after {
    content: '';
    position: absolute;
    top: -35%;
    left: -60%;
    width: 42%;
    height: 170%;
    pointer-events: none;
    transform: rotate(14deg);
    background: linear-gradient(90deg, rgba(120, 196, 232, 0) 0%, rgba(120, 196, 232, 0.32) 55%, rgba(120, 196, 232, 0) 100%);
    animation: card-scan 4.8s linear infinite;
    opacity: 0.8;
  }

  .metric-title {
    position: relative;
    z-index: 1;
    color: #e7f4ff;
    letter-spacing: 0.5px;
    text-shadow: 0 0 10px rgba(155, 216, 244, 0.35);
  }

  .metric-value {
    position: relative;
    z-index: 1;
    display: inline-flex;
    align-items: baseline;
    gap: 4px;
    min-height: 42px;
    padding: 0 10px;
    font-size: 34px;
    font-weight: 700;
    line-height: 1;
    color: #ffffff;
    letter-spacing: 2px;
    font-family: 'Consolas', 'Monaco', monospace;
    border: 1px solid rgba(130, 208, 246, 0.72);
    background: linear-gradient(180deg, rgba(68, 137, 176, 0.68) 0%, rgba(36, 83, 109, 0.9) 100%);
    box-shadow: inset 0 0 16px rgba(113, 194, 235, 0.42), 0 0 14px rgba(72, 153, 193, 0.4);
    text-shadow: 0 0 12px rgba(198, 233, 250, 0.8);
    animation: digit-breathe 2.6s ease-in-out infinite;
  }

  .metric-unit {
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.4px;
    color: #c5e6fb;
  }
}

.data-card {
  box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.26), 0 6px 20px rgba(0, 0, 0, 0.25);
  transition: box-shadow 0.2s ease, border-color 0.2s ease;

  &:hover {
    border-color: rgba(124, 197, 235, 0.92);
    box-shadow: inset 0 0 22px rgba(104, 183, 224, 0.34), 0 8px 24px rgba(0, 0, 0, 0.3);
  }
}

@keyframes card-breathe {
  0%,
  100% {
    transform: translateY(0);
    box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.26), 0 6px 20px rgba(0, 0, 0, 0.25), 0 0 0 rgba(122, 194, 232, 0.24);
  }
  50% {
    transform: translateY(-1px);
    box-shadow: inset 0 0 24px rgba(104, 183, 224, 0.4), 0 10px 24px rgba(0, 0, 0, 0.32), 0 0 18px rgba(116, 189, 229, 0.4);
  }
}

@keyframes digit-breathe {
  0%,
  100% {
    box-shadow: inset 0 0 16px rgba(113, 194, 235, 0.42), 0 0 14px rgba(72, 153, 193, 0.4);
  }
  50% {
    box-shadow: inset 0 0 20px rgba(138, 208, 244, 0.56), 0 0 20px rgba(98, 171, 209, 0.48);
  }
}

@keyframes card-scan {
  0% {
    left: -60%;
    opacity: 0;
  }
  15% {
    opacity: 0.75;
  }
  55% {
    opacity: 0.75;
  }
  70% {
    opacity: 0;
  }
  100% {
    left: 130%;
    opacity: 0;
  }
}
</style>

