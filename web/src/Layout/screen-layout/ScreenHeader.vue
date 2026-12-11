<template>
  <header class="app-header">
    <div class="header-content w-full">
      <div class="left" data-testid="header-left-wing">
        <div class="left-info" data-testid="header-left-info-zone">
          <div class="left-status-row">
            <div class="left-time">
              <div class="time-text">{{ timeText }}</div>
              <div class="date-text">
                <span>{{ dateText }}</span>
              </div>
            </div>
            <div class="left-context-column">
              <WeatherCityInfo />
            </div>
          </div>
        </div>
        <button
          v-if="userStore.isLoggedIn"
          ref="paddyTriggerRef"
          type="button"
          class="dock-item header-nav-item paddy-header-trigger"
          :class="{ 'is-active': isFullAreaPaddyRouteActive }"
          :aria-current="isFullAreaPaddyRouteActive ? 'page' : undefined"
          :aria-expanded="isFullAreaPaddyPanelOpen"
          aria-controls="full-area-paddy-floating-panel"
          data-testid="full-area-paddy-header-trigger"
          @click="handlePaddyTrigger"
        >
          <el-icon
            class="dock-icon mr-1.5 shrink-0 transition-all duration-300 ease-in-out drop-shadow-[0_2px_4px_rgba(64,158,255,0.5)]"
            :size="20"
          >
            <DataLine />
          </el-icon>
          <span class="dock-label header-nav-label">全域稻情</span>
        </button>
      </div>

      <div class="logo flex flex-row items-center gap-3" data-testid="header-center-title-zone">
        <!-- <span class="logo-icon">📡</span> -->
        <img class="logo-icon" :src="SvgIcon" />
        <h1>{{ appTitile }}</h1>
      </div>

      <div class="right" data-testid="header-right-nav-zone">
        <nav class="dock-drawer overflow-hidden">
          <div
            class="dock-container relative isolate flex flex-row gap-1 rounded-md !bg-transparent p-2 border border-[rgba(64,158,255,0.6)] shadow-[0_8px_32px_rgba(0,0,0,0.4),0_0_0_1px_rgba(64,158,255,0.3),inset_0_0_30px_rgba(64,158,255,0.05)]">
            <RouterLink
              v-for="item in dockItems"
              :key="item.to"
              :to="item.to"
              :target="item.target"
              class="dock-item header-nav-item"
              :title="item.title"
            >
              <el-icon
                class="dock-icon mr-1.5 shrink-0 transition-all duration-300 ease-in-out drop-shadow-[0_2px_4px_rgba(64,158,255,0.5)]"
                :size="20"
              >
                <component :is="item.icon" />
              </el-icon>
              <span class="dock-label header-nav-label">{{ item.label }}</span>
            </RouterLink>
          </div>
        </nav>
      </div>
    </div>
  </header>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import type { Component } from 'vue';
import {
  Grid,
  DataLine,
  Calendar,
  Camera,
  MostlyCloudy,
  Tools,
} from '@element-plus/icons-vue';
import { useNowClock } from '@/hooks/useNowClock';
import SvgIcon from '@/assets/logo.svg';
import WeatherCityInfo from './WeatherCityInfo.vue';
import { useUserStore } from '@/store/modules/user';
import { UserRole } from '@/api/types';
import {
  isFullAreaPaddyPanelOpen,
  openFullAreaPaddyPanel,
  toggleFullAreaPaddyPanel,
} from '@/views/Screen/full-area-paddy-condition/useFullAreaPaddyPanel';

const appTitile = computed(() => import.meta.env.VITE_APP_TITLE || '');
const { dateText, timeText } = useNowClock();
const userStore = useUserStore();
const route = useRoute();
const router = useRouter();
const paddyTriggerRef = ref<HTMLButtonElement | null>(null);
const isFullAreaPaddyRouteActive = computed(
  () => route.path === '/screen/full-area-paddy-condition'
);

const handlePaddyTrigger = async () => {
  if (route.path === '/screen/full-area-paddy-condition') {
    toggleFullAreaPaddyPanel();
    return;
  }
  openFullAreaPaddyPanel();
  await router.push('/screen/full-area-paddy-condition');
};

type DockItem = {
  to: string;
  title: string;
  label: string;
  icon: Component;
  target?: string;
};

const dockItems = computed<DockItem[]>(() => [
  // { to: '/screen/3d-sandbox', title: '三维地图', label: '三维地图', icon: MapLocation },
  { to: '/screen/digital-paddy', title: '数字稻田', label: '数字稻田', icon: Grid },
  { to: '/screen/planting-plan', title: '播栽方案', label: '播栽方案', icon: Calendar },
  { to: '/screen/prescription/uav', title: '无人机处方', label: '无人机处方', icon: Camera },
  { to: '/screen/prescription/satellite', title: '卫星处方', label: '卫星处方', icon: MostlyCloudy },
  ...(userStore.userRole === UserRole.ADMIN
    ? [{ to: '/admin', title: '运维管理', label: '运维管理', icon: Tools, target: '_blank' }]
    : []),
]);
</script>

<style lang="scss" scoped>
.app-header {
  background: rgba(12, 28, 42, 0.85);
  color: #fff;
  padding: 8px 16px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(64, 158, 255, 0.3);
  border-bottom: 1px solid rgba(64, 158, 255, 0.6);
  z-index: 100;
  position: relative;
  backdrop-filter: blur(10px);
  transition: all 0.3s ease;
  overflow: hidden;

  &:hover {
    border-bottom-color: rgba(100, 181, 255, 0.9);
    box-shadow: 0 6px 30px rgba(0, 0, 0, 0.5), inset 0 2px 0 rgba(64, 158, 255, 0.5),
      0 0 50px rgba(64, 158, 255, 0.4);

    .logo-icon {
      filter: drop-shadow(0 0 15px rgba(64, 158, 255, 1));
    }

    .logo h1 {
      text-shadow: 0 0 15px rgba(64, 158, 255, 0.8);
    }
  }
}

.header-content {
  display: grid;
  grid-template-columns: minmax(300px, 1fr) minmax(420px, max-content) minmax(500px, 1fr);
  column-gap: 16px;
  align-items: center;
  margin: 0 auto;
  min-height: 48px;
  position: relative;
  z-index: 11;

  &::before {
    content: '';
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    height: 150%;
    background-image: url('@/assets/images/header-bg.png');
    background-size: 100% 100%;
    background-repeat: no-repeat;
    background-position: center;
    z-index: -1;
    pointer-events: none;
    opacity: 1;
  }

  .right {
    min-width: 0;
    justify-self: end;
    z-index: 12;
    display: flex;
    align-items: center;
    gap: 6px;
    transform: translateY(11px);
  }

  .left {
    min-width: 0;
    justify-self: start;
    z-index: 12;
    display: flex;
    align-items: center;
    gap: 40px;
    padding: 2px 10px;
    transform: translateY(4px);

    .left-info {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 4px;
    }

    .left-status-row {
      display: flex;
      flex-direction: row;
      align-items: flex-start;
      gap: 16px;
    }

    .left-context-column {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 2px;
      transform: translateY(13px);
    }

    .left-time {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      // border: 1px solid rgba(64, 158, 255, 0.35);
      border-radius: 6px;
      // background: linear-gradient(135deg, rgba(12, 28, 42, 0.92), rgba(20, 46, 66, 0.86));
      // box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.18), 0 0 12px rgba(64, 158, 255, 0.16);

      .time-text {
        font-size: 20px;
        line-height: 1.1;
        font-weight: 700;
        letter-spacing: 1px;
        color: #eaf6ff;
        font-family: 'Consolas', 'Monaco', monospace;
        text-shadow: 0 0 10px rgba(124, 197, 235, 0.55);
      }

      .date-text {
        margin-top: 2px;
        font-size: 12px;
        color: #9fc3dc;
        letter-spacing: 0.4px;
      }
    }
    .weather-text-row {
        margin-top: 4px;
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 14px;
        color: #cfe7f7;
        letter-spacing: 0.3px;
        .weather-icon {
          color: #ffd86f;
          filter: drop-shadow(0 0 6px rgba(255, 216, 111, 0.35));
        }
        .weather-temp {
          color: #e6f3ff;
          font-weight: 600;
        }

        .weather-divider {
          color: rgba(159, 195, 220, 0.7);
        }

        .weather-city {
          color: #cfe7f7;
          font-weight: 600;
        }
      }
  }
}

.header-nav-item {
  position: relative;
  display: flex;
  min-width: 108px;
  height: 34px;
  min-height: 34px;
  box-sizing: border-box;
  flex-direction: row;
  align-items: center;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 6px 8px;
  color: #fff;
  text-decoration: none;
  transition: transform .3s cubic-bezier(.4, 0, .2, 1), background .3s cubic-bezier(.4, 0, .2, 1), border-color .3s cubic-bezier(.4, 0, .2, 1), box-shadow .3s cubic-bezier(.4, 0, .2, 1);
}

.header-nav-label {
  font-family: ui-serif, Georgia, Cambria, 'Times New Roman', Times, serif;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: normal;
  text-align: left;
  opacity: .9;
  text-shadow: 0 0 4px rgba(64, 158, 255, .5);
  transition: all .3s ease-in-out;
}

.paddy-header-trigger {
  flex: 0 0 auto;
  appearance: none;
  background: transparent;
  font: inherit;
  transform: translateY(6.5px);
  cursor: pointer;
}

.logo {
  min-width: 0;
  justify-self: center;
  white-space: nowrap;
}

.logo-icon {
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  filter: drop-shadow(0 0 8px rgba(64, 158, 255, 0.8));
}

.logo h1 {
  font-size: 28px;
  font-weight: 600;
  color: #ffffff;
  text-shadow: 0 0 12px rgba(64, 158, 255, 0.6);
  letter-spacing: 1px;
}

.admin-btn {
  background: linear-gradient(135deg, rgba(12, 28, 42, 0.95), rgba(20, 40, 60, 0.95));
  border: 2px solid rgba(64, 158, 255, 0.4);
  color: rgba(100, 181, 255, 0.9);
  position: relative;
  padding: 8px 16px;
  border-radius: 8px;
  transition: all 0.3s ease;
  box-shadow: 0 0 12px rgba(64, 158, 255, 0.2), inset 0 0 15px rgba(64, 158, 255, 0.05);
  text-shadow: 0 0 6px rgba(64, 158, 255, 0.6);
  font-family: 'Courier New', 'Microsoft YaHei', monospace;
  letter-spacing: 0.5px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;

  &:hover {
    border-color: rgba(100, 181, 255, 0.8);
    box-shadow: 0 0 20px rgba(64, 158, 255, 0.5), inset 0 0 25px rgba(64, 158, 255, 0.1),
      0 0 35px rgba(64, 158, 255, 0.3);
    transform: translateY(-2px) scale(1.02);
    color: rgba(150, 200, 255, 1);
    text-shadow: 0 0 10px rgba(100, 181, 255, 0.8);

    .admin-btn-lightning-overlay {
      opacity: 0.7;
    }

    .admin-btn-grid-overlay {
      opacity: 0.5;
    }

    .admin-btn-icon {
      filter: drop-shadow(0 0 10px rgba(64, 158, 255, 0.9));
      animation: iconRotate 2s ease-in-out infinite;
    }

    .admin-btn-text {
      text-shadow: 0 0 12px rgba(100, 181, 255, 0.9);
    }
  }
}

.dock-drawer {
  margin-right: 0;
}

.dock-item {
  position: relative;
  transform-origin: left center;
  will-change: transform;
  contain: layout style paint;
  cursor: pointer;
  background: transparent;
  font: inherit;

  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: -100%;
    width: 100%;
    height: 100%;
    background: linear-gradient(90deg, transparent 0%, rgba(64, 158, 255, 0.15) 50%, transparent 100%);
    transition: left 0.6s ease;
    border-radius: 12px;
    pointer-events: none;
  }

  &:hover {
    transform: translateX(4px) scale(1.02);
    background: rgba(0, 30, 50, 0.5);
    border-color: rgba(64, 158, 255, 0.6);
    box-shadow: 0 12px 24px rgba(0, 0, 0, 0.4), 0 0 20px rgba(64, 158, 255, 0.3),
      inset 0 0 30px rgba(64, 158, 255, 0.1);
    z-index: 10;

    &::before {
      left: 100%;
    }

    .dock-icon {
      filter: drop-shadow(0 0 12px rgba(64, 158, 255, 0.8));
    }

    .dock-label {
      opacity: 1;
      text-shadow: 0 0 8px rgba(64, 158, 255, 0.8);
    }
  }

  &.router-link-active,
  &.is-active {
    background: rgba(64, 158, 255, 0.15);
    border-color: rgba(64, 158, 255, 0.8);
    box-shadow: 0 8px 16px rgba(64, 158, 255, 0.4), 0 0 20px rgba(64, 158, 255, 0.3),
      0 0 0 1px rgba(64, 158, 255, 0.5);
  }
}

.admin-btn-icon {
  font-size: 16px;
  filter: drop-shadow(0 0 4px rgba(64, 158, 255, 0.6));
  transition: all 0.3s ease;
}

.admin-btn-text {
  font-size: 14px;
  transition: all 0.3s ease;
}

.admin-btn-lightning-overlay {
  position: absolute;
  inset: 0;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
  z-index: 3;
}

.admin-btn-grid-overlay {
  position: absolute;
  inset: 0;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
  z-index: 3;
  background-image:
    linear-gradient(90deg,
      transparent 0%,
      rgba(64, 158, 255, 0.1) 48%,
      rgba(100, 181, 255, 0.25) 50%,
      rgba(64, 158, 255, 0.1) 52%,
      transparent 100%),
    linear-gradient(0deg,
      transparent 0%,
      rgba(64, 158, 255, 0.1) 48%,
      rgba(100, 181, 255, 0.25) 50%,
      rgba(64, 158, 255, 0.1) 52%,
      transparent 100%);
  background-size: 15px 2px, 2px 15px;
  background-position: 0 0, 0 0;
  mask-image: radial-gradient(circle at center, black 35%, transparent 75%);
  -webkit-mask-image: radial-gradient(circle at center, black 35%, transparent 75%);
  animation: adminGridPulse 1.8s ease-in-out infinite;
}

@keyframes adminGridPulse {

  0%,
  100% {
    background-size: 15px 2px, 2px 15px;
    opacity: 0.3;
  }

  50% {
    background-size: 18px 3px, 3px 18px;
    opacity: 0.6;
  }
}

@keyframes iconRotate {

  0%,
  100% {
    transform: rotate(0deg);
  }

  25% {
    transform: rotate(5deg);
  }

  75% {
    transform: rotate(-5deg);
  }
}

@media (max-width: 1440px) {
  .app-header {
    padding-inline: 12px;
  }

  .header-content {
    grid-template-columns: minmax(270px, 1fr) minmax(390px, max-content) minmax(440px, 1fr);
  }

  .header-nav-item {
    min-width: 84px !important;
    padding-left: 6px !important;
    padding-right: 6px !important;
  }

  .header-nav-label {
    font-size: 12px !important;
  }

  .dock-icon {
    margin-right: 4px !important;
  }

  .header-content .left {
    gap: 36px;
  }

}

@media (max-width: 1320px) {
  .app-header {
    padding-inline: 10px;
  }

  .header-content {
    grid-template-columns: minmax(260px, 1fr) minmax(370px, max-content) minmax(390px, 1fr);
  }

  .header-content .left {
    gap: 32px;
    padding-inline: 4px;

    .left-status-row {
      gap: 10px;
    }

  }

  .logo {
    gap: 8px !important;
  }

  .logo-icon {
    width: 32px;
    height: 32px;
    flex-basis: 32px;
  }

  .logo h1 {
    font-size: 23px;
    letter-spacing: 0.5px;
  }

  .dock-container {
    gap: 0 !important;
    padding: 4px !important;
  }

  .header-nav-item {
    min-width: 64px !important;
    padding-left: 3px !important;
    padding-right: 3px !important;
  }

  .header-nav-label {
    font-size: 10px !important;
  }

  .dock-icon {
    width: 16px !important;
    height: 16px !important;
    margin-right: 2px !important;
  }
}

@media (max-width: 768px) {
  .app-header {
    padding: 6px 8px;
  }

  .header-content {
    grid-template-columns: auto minmax(0, 1fr);
    grid-template-areas:
      'logo logo'
      'paddy nav';
    row-gap: 4px;
    min-height: 76px;

    &::before {
      height: 100%;
    }
  }

  .header-content .left {
    grid-area: paddy;
    display: flex;
    align-self: center;
    gap: 0;
    padding: 0;
    transform: none;

    .left-info {
      display: none;
    }
  }

  .header-content .right {
    grid-area: nav;
    justify-self: stretch;
    width: 100%;
    transform: none;
    overflow: hidden;
  }

  .logo {
    grid-area: logo;
    gap: 6px !important;
  }

  .logo h1 {
    font-size: 17px;
    letter-spacing: 0.3px;
  }

  .logo-icon {
    width: 28px;
    height: 28px;
    flex-basis: 28px;
  }

  .paddy-header-trigger {
    margin-right: 6px;
    transform: none;
  }

  .dock-drawer {
    width: 100%;
    overflow-x: auto !important;
    overflow-y: hidden !important;
    scrollbar-width: none;

    &::-webkit-scrollbar {
      display: none;
    }
  }

  .dock-container {
    width: max-content;
    min-width: 100%;
    justify-content: flex-start;
    padding: 2px !important;
  }

  .header-nav-item {
    min-width: 72px !important;
    justify-content: center;
    padding: 4px !important;
  }

  .header-nav-label {
    font-size: 10px !important;
    white-space: nowrap;
  }
}
</style>
