<template>
  <el-config-provider :locale="zhCn">
    <RouterView v-slot="{ Component }">
      <transition name="route-fade" mode="out-in">
        <component :is="Component" />
      </transition>
    </RouterView>
  </el-config-provider>
</template>

<script setup lang="ts">
// App入口组件
import { RouterView } from 'vue-router'
import { ElConfigProvider } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
</script>

<style>
.route-fade-enter-active,
.route-fade-leave-active {
  transition: opacity 0.28s ease, transform 0.28s ease;
}
.route-fade-enter-from {
  opacity: 0;
  transform: translateY(10px) scale(0.985);
}
.route-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.995);
}
</style>
