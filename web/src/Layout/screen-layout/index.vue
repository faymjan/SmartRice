<template>
  <div class="map-layout-wrapper flex h-screen w-screen flex-col">
    <ScreenHeader />

    <main v-if="userStore.isLoggedIn" class="app-main">
      <!-- 底层：三维沙盘常驻 -->
      <ScreenMainContent :key="`map-${farmStore.activeFarmId}`" class="main-base-layer" />

      <!-- 上层：路由页面叠在沙盘之上；容器不抢事件，子页面根节点自行 pointer-events-auto -->
      <div class="main-route-overlay pointer-events-none absolute left-0 top-0 h-[calc(100%-36px)] w-full z-[1000] min-h-0 overflow-hidden">
        <RouterView v-slot="{ Component }">
          <component :is="Component" :key="`${String(route.name)}-${farmStore.activeFarmId}`" class="main-route-page h-full min-h-0 w-full" />
        </RouterView>
      </div>
    </main>
    <main v-else class="farm-empty-state">
      <div class="farm-empty-card">
        <h2>请先登录</h2>
        <p>登录后可使用上海市空间处方服务；Farm 仅在资源实际归属农场时参与授权。</p>
      </div>
    </main>
  </div>
</template>

<script lang="ts" setup>
import { onMounted } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import ScreenHeader from './ScreenHeader.vue'
import ScreenMainContent from './ScreenMainContent.vue'
import { useFarmStore } from '@/store/modules/farm'
import { useUserStore } from '@/store/modules/user'

const route = useRoute()
const farmStore = useFarmStore()
const userStore = useUserStore()
onMounted(() => {
  if (userStore.isLoggedIn) void farmStore.initialize()
})
</script>

<style lang="scss">
@import '@/views/Screen/styles/screen-message-box.scss';
</style>

<style lang="scss" scoped>
.app-main {
  position: relative;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.farm-empty-state {
  flex: 1;
  display: grid;
  place-items: center;
  background: #071725;
  color: #dff4ff;
}

.farm-empty-card {
  max-width: 520px;
  padding: 28px 34px;
  border: 1px solid rgba(91, 178, 225, 0.45);
  border-radius: 10px;
  background: rgba(12, 34, 50, 0.94);
  text-align: center;
}

.farm-empty-card h2 { margin: 0 0 10px; font-size: 20px; }
.farm-empty-card p { margin: 0; color: #9fc3dc; line-height: 1.7; }

.main-base-layer {
  height: 100%;
  width: 100%;
  min-height: 0;
}

/* 路由页面默认可交互；需穿透到沙盘时在页面根节点使用 pointer-events-none */
.main-route-page {
  // pointer-events: auto;
}

.app-main:has(.sandbox-overview) {
  padding: 0;
}
</style>
