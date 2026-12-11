<template>
  <main class="not-found-page">
    <div class="not-found-page__grid" aria-hidden="true" />
    <section class="not-found-card">
      <img :src="logo" alt="Smart Rice" class="not-found-card__logo" />
      <p class="not-found-card__eyebrow">SMART RICE · DIGITAL AGRICULTURE</p>
      <h1>404</h1>
      <h2>页面未找到</h2>
      <p class="not-found-card__description">当前地址不存在或已迁移。你的登录状态不会因此改变。</p>
      <div class="not-found-card__actions">
        <el-button type="primary" @click="goHome">返回首页</el-button>
        <el-button @click="goBack">返回上一页</el-button>
      </div>
    </section>
  </main>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import logo from '@/assets/logo.svg'

const router = useRouter()
const goHome = () => void router.push('/screen/digital-paddy')
const goBack = () => {
  if (window.history.length > 1) router.back()
  else goHome()
}
</script>

<style lang="scss" scoped>
.not-found-page {
  position: relative;
  display: grid;
  min-height: 100vh;
  place-items: center;
  overflow: hidden;
  padding: 24px;
  background:
    radial-gradient(circle at 22% 18%, rgba(47, 174, 145, 0.18), transparent 34%),
    radial-gradient(circle at 82% 78%, rgba(45, 129, 178, 0.16), transparent 38%),
    linear-gradient(145deg, #eef8f3, #f5f9fc 52%, #e9f3f1);
}

.not-found-page__grid {
  position: absolute;
  inset: 0;
  opacity: 0.36;
  background-image:
    linear-gradient(rgba(31, 104, 91, 0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(31, 104, 91, 0.08) 1px, transparent 1px);
  background-size: 42px 42px;
  mask-image: radial-gradient(circle at center, #000 15%, transparent 72%);
}

.not-found-card {
  position: relative;
  z-index: 1;
  width: min(520px, 100%);
  padding: 46px 42px;
  border: 1px solid rgba(28, 104, 91, 0.14);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.86);
  box-shadow: 0 24px 80px rgba(21, 72, 65, 0.14);
  text-align: center;
  backdrop-filter: blur(14px);

  &__logo { width: 56px; height: 56px; margin: 0 auto 14px; filter: drop-shadow(0 8px 16px rgba(24, 135, 113, 0.2)); }
  &__eyebrow { color: #4a8379; font-size: 11px; font-weight: 700; letter-spacing: 0.16em; }
  h1 { margin: 10px 0 0; color: #158b79; font-size: clamp(72px, 12vw, 112px); font-weight: 800; line-height: 1; }
  h2 { margin-top: 10px; color: #173f39; font-size: 24px; font-weight: 700; }
  &__description { margin: 12px auto 24px; color: #637f7a; font-size: 14px; line-height: 1.7; }
  &__actions { display: flex; justify-content: center; gap: 10px; }
}
</style>
