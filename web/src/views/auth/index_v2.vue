<template>
  <!-- 移动端：全屏背景 + LoginMobile -->
  <div
    v-if="narrowScreen"
    class="login-page login-page--mobile relative flex min-h-screen w-full flex-col items-stretch justify-center bg-cover bg-center bg-no-repeat"
  >
    <LoginMobile class="login-mobile-embed w-full flex-1" :login="authLogin" />
  </div>
  <!-- 桌面端：完整 PC 登录（样式与逻辑在 LoginPc.vue） -->
  <LoginPc v-else :login="authLogin" />
</template>

<script setup lang="ts">
import { useMediaQuery } from '@vueuse/core'
import LoginMobile from './LoginMobile.vue'
import LoginPc from './LoginPc.vue'
import { useAuthLogin } from './useAuthLogin'

/** 单例登录上下文：移动端与桌面端共用表单与提交 */
const authLogin = useAuthLogin()
const narrowScreen = useMediaQuery('(max-width: 767px)')
</script>

<style lang="scss" scoped>
/* 仅移动端外壳：背景与安全区（LoginMobile 无全页背景） */
.login-page {
  box-sizing: border-box;
  min-height: 100vh;
  min-height: 100dvh;
  padding: 1.5rem max(0.75rem, env(safe-area-inset-right, 0px)) 1.5rem
    max(0.75rem, env(safe-area-inset-left, 0px));
  padding-top: max(1.5rem, calc(env(safe-area-inset-top, 0px) + 0.35rem));
  padding-bottom: max(1.5rem, calc(env(safe-area-inset-bottom, 0px) + 0.35rem));
  background-image: url('@/assets/login-bg.jpg');
}

.login-page--mobile {
  flex-direction: column;
  align-items: stretch;
  justify-content: center;
}
</style>
