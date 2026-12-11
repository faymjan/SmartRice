<template>
  <!-- 移动端：全屏背景 + LoginMobile -->
    <LoginMobile v-if="narrowScreen" class="login-mobile-embed w-full flex-1" :login="authLogin" />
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

</style>
