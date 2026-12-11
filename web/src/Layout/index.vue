<template>
  <div class="app-layout">
    <Header />
    <main class="app-main" :class="{ 'has-header': showHeader }">
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import Header from './Header.vue'

const route = useRoute()

const showHeader = computed(() => {
  // 某些页面可能不需要显示Header
  return !route.meta.hideHeader
})
</script>

<style lang="scss" scoped>
.app-layout {
  min-height: 100vh;
}

.app-main {
  min-height: calc(100vh - $header-height);

  &.has-header {
    margin-top: $header-height;
  }
}
</style>
