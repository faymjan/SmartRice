<template>
  <div class="drive-plan-panel w-[360px] overflow-hidden rounded-[10px]">
    <div class="drive-plan-panel__header">
      <span>驾车规划</span>
      <el-tooltip content="关闭面板" placement="top" :show-after="120">
        <button type="button" class="drive-plan-panel__close" aria-label="关闭驾车规划面板" @click="emit('close')">
          <i class="fas fa-xmark"></i>
        </button>
      </el-tooltip>
    </div>
    <div class="drive-plan-panel__body">
      <div class="flex flex-row items-center justify-between gap-4">
        <el-tooltip content="交换起终点" placement="top" :show-after="120">
          <button type="button" class="drive-plan-panel__icon-btn drive-plan-panel__btn" aria-label="交换起终点"
            @click="swapCoord">
            <i class="fas fa-right-left"></i>
          </button>
        </el-tooltip>
        <div class="flex-1">
          <div class="drive-plan-panel__row">
            <div class="drive-plan-panel__label">
              <i class="fas fa-circle-dot start"></i>
              <span>起点</span>
            </div>
            <div class="drive-plan-panel__input-wrap">
              <input v-model.trim="startCoord" class="drive-plan-panel__input" type="text" placeholder="经度,纬度" readonly />
              <div v-if="startAddress" class="drive-plan-panel__address">{{ startAddress }}</div>
            </div>
            <el-tooltip content="地图选起点" placement="top" :show-after="120">
              <button type="button" class="drive-plan-panel__icon-btn drive-plan-panel__pick-btn"
                :class="{ 'is-active': pickingTarget === 'start' }" aria-label="地图选起点" @click="startPick('start')">
                <i class="fas fa-location-crosshairs"></i>
              </button>
            </el-tooltip>
          </div>

          <div class="drive-plan-panel__row">
            <div class="drive-plan-panel__label">
              <i class="fas fa-circle-dot end"></i>
              <span>终点</span>
            </div>
            <div class="drive-plan-panel__input-wrap">
              <input v-model.trim="endCoord" class="drive-plan-panel__input" type="text" placeholder="经度,纬度" readonly />
              <div v-if="endAddress" class="drive-plan-panel__address">{{ endAddress }}</div>
            </div>
            <el-tooltip content="地图选终点" placement="top" :show-after="120">
              <button type="button" class="drive-plan-panel__icon-btn drive-plan-panel__pick-btn"
                :class="{ 'is-active': pickingTarget === 'end' }" aria-label="地图选终点" @click="startPick('end')">
                <i class="fas fa-location-dot"></i>
              </button>
            </el-tooltip>
          </div>
        </div>
      </div>

      <div class="drive-plan-panel__actions w-full flex flex-row items-center justify-end">
        <el-tooltip content="开始搜索路线" placement="top" :show-after="120">
          <button type="button" class="drive-plan-panel__icon-btn drive-plan-panel__btn" aria-label="开始搜索路线"
            @click="handleSearch">
            <i class="fas fa-magnifying-glass"></i>
          </button>
        </el-tooltip>
        <el-tooltip content="重置条件" placement="top" :show-after="120">
          <button type="button" class="drive-plan-panel__icon-btn drive-plan-panel__btn" aria-label="重置条件"
            @click="resetCoord">
            <i class="fas fa-rotate-right"></i>
          </button>
        </el-tooltip>
      </div>
      <div class="drive-plan-panel__tips">
        <i class="fas fa-info-circle"></i>
        <span v-if="pickingTarget">请在地图上单击选择{{ pickingTarget === "start" ? "起点" : "终点" }}</span>
        <span v-else>点击“地图选点”后在地图上单击取点</span>
      </div>
      <div v-if="routeSummary || routeSteps.length" class="drive-plan-panel__result flex flex-col justify-between overflow-hidden">
        <div class="drive-plan-panel__result-head">
          <span class="drive-plan-panel__result-title">驾车路线详情</span>
          <!-- <span v-if="routeSummary" class="drive-plan-panel__result-meta">
            {{ routeSummary.distance || "--" }} / {{ routeSummary.duration || "--" }}
          </span> -->
        </div>
        <div v-if="routeSteps.length" class="drive-plan-panel__step-list flex-1 overflow-hidden overflow-y-auto app-scrollbar">
          <button
            v-for="(_step, _idx) in routeSteps"
            :key="`${_step.instruction}-${_idx}`"
            type="button"
            class="drive-plan-panel__step-item"
            :class="{ 'is-active': selectedStepIndex === _idx }"
            @click="toggleStepHighlight(_step, _idx)"
          >
            <div class="drive-plan-panel__step-icon">
              <i :class="_step.iconClass"></i>
            </div>
            <div class="drive-plan-panel__step-main">
              <div class="drive-plan-panel__step-text">{{ _step.instruction }}</div>
              <div class="drive-plan-panel__step-meta">
                <span v-if="_step.distance" class="drive-plan-panel__step-distance">{{ _step.distance }}</span>
                <span v-if="_step.remainDistance" class="drive-plan-panel__step-remain">剩余 {{ _step.remainDistance }}</span>
                <span v-if="_step.trafficHint" class="drive-plan-panel__step-traffic">{{ _step.trafficHint }}</span>
              </div>
            </div>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Viewer } from "cesium";
import { useDriverRoutePlanningHook } from "./useDriverRoutePlanningHook";

interface IProps {
  getViewer?: () => Viewer | undefined;
}

const props = defineProps<IProps>();
const emit = defineEmits<{
  close: [];
}>();

const {
  startCoord,
  endCoord,
  startAddress,
  endAddress,
  pickingTarget,
  routeSummary,
  routeSteps,
  selectedStepIndex,
  startPick,
  swapCoord,
  resetCoord,
  handleSearch,
  toggleStepHighlight
} = useDriverRoutePlanningHook({
  getViewer: props.getViewer
});
</script>

<style scoped lang="scss">
.drive-plan-panel {
  background: rgba(12, 28, 42, 0.9);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(64, 158, 255, 0.6);
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(64, 158, 255, 0.3),
    inset 0 0 20px rgba(64, 158, 255, 0.08);

  &__header {
    height: 42px;
    padding: 0 10px 0 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: rgba(230, 240, 255, 0.95);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.04em;
    border-bottom: 1px solid rgba(64, 158, 255, 0.28);
    text-shadow: 0 0 6px rgba(64, 158, 255, 0.35);
  }

  &__close {
    width: 24px;
    height: 24px;
    border: 0;
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.85);
    background: transparent;
    cursor: pointer;
    transition: background-color 150ms ease, color 150ms ease;

    &:hover {
      background: rgba(64, 158, 255, 0.16);
      color: #ffffff;
    }
  }

  &__body {
    padding: 10px;
  }

  &__row {
    display: grid;
    grid-template-columns: 56px 1fr 34px;
    align-items: start;
    gap: 8px;
    margin-bottom: 10px;
  }

  &__input-wrap {
    min-width: 0;
  }

  &__label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: rgba(210, 230, 255, 0.92);
    font-size: 12px;

    i.start {
      color: #67c23a;
    }

    i.end {
      color: #f56c6c;
    }
  }

  &__input {
    height: 34px;
    width: 100%;
    padding: 0 10px;
    border-radius: 6px;
    border: 1px solid rgba(64, 158, 255, 0.35);
    background: rgba(0, 30, 50, 0.35);
    color: rgba(230, 240, 255, 0.95);
    font-size: 12px;
    outline: none;
  }

  &__address {
    margin-top: 4px;
    color: rgba(198, 207, 218, 0.86);
    font-size: 11px;
    line-height: 1.35;
    word-break: break-all;
  }

  &__icon-btn {
    width: 34px;
    min-width: 34px;
    height: 34px;
  }

  &__pick-btn,
  &__btn {
    height: 34px;
    border: 1px solid rgba(64, 158, 255, 0.4);
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.95);
    background: rgba(64, 158, 255, 0.2);
    font-size: 12px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: background-color 150ms ease, border-color 150ms ease;

    &:hover {
      background: rgba(64, 158, 255, 0.32);
      border-color: rgba(64, 158, 255, 0.68);
    }

    &.is-active {
      background: rgba(103, 194, 58, 0.25);
      border-color: rgba(103, 194, 58, 0.75);
    }
  }

  &__actions {
    display: flex;
    gap: 8px;
    margin-top: 4px;
  }

  &__tips {
    margin-top: 10px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: rgba(170, 205, 240, 0.9);
    font-size: 12px;
  }

  &__result {
    margin-top: 10px;
    max-height: 240px;
    overflow-y: auto;
    border-top: 1px solid rgba(64, 158, 255, 0.2);
    padding-top: 8px;
  }

  &__result-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 8px;
  }

  &__result-title {
    color: rgba(230, 240, 255, 0.95);
    font-size: 12px;
    font-weight: 600;
  }

  &__result-meta {
    color: rgba(170, 205, 240, 0.9);
    font-size: 11px;
  }

  &__step-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  &__step-item {
    display: flex;
    width: 100%;
    border: 0;
    background: transparent;
    text-align: left;
    gap: 8px;
    padding: 6px 0;
    border-bottom: 1px dashed rgba(64, 158, 255, 0.15);
    cursor: pointer;

    &.is-active {
      background: rgba(64, 158, 255, 0.12);
      border-radius: 6px;
      padding: 6px;
    }
  }

  &__step-icon {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: rgba(64, 158, 255, 0.2);
    border: 1px solid rgba(64, 158, 255, 0.45);
    color: rgba(230, 240, 255, 0.95);
    font-size: 11px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;

    i {
      font-size: 10px;
    }
  }

  &__step-main {
    min-width: 0;
    flex: 1;
  }

  &__step-text {
    color: rgba(230, 240, 255, 0.92);
    font-size: 12px;
    line-height: 1.5;
    word-break: break-all;
  }

  &__step-distance {
    color: rgba(170, 205, 240, 0.88);
    font-size: 11px;
  }

  &__step-meta {
    margin-top: 2px;
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  &__step-remain {
    color: rgba(255, 210, 160, 0.9);
    font-size: 11px;
  }

  &__step-traffic {
    color: rgba(255, 170, 170, 0.92);
    font-size: 11px;
  }
}
</style>
