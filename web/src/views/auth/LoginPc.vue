<template>
  <div
    class="login-page relative flex min-h-screen flex-row items-center justify-center bg-cover bg-center bg-no-repeat"
  >
  <video
      class="login-bg-video absolute inset-0 h-full w-full object-cover"
      :src="loginBgVideo"
      autoplay
      muted
      loop
      playsinline
      preload="auto"
    />
    <!-- 左上角标题区（与首屏/登录面板状态无关） -->
    <div
      class="login-top-title pointer-events-none absolute top-[clamp(22px,10vh,96px)] left-[clamp(18px,8vw,110px)] z-[3] max-w-[min(86vw,980px)] select-none"
      :aria-label="appTitle"
    >
      <div class="login-top-title__main whitespace-nowrap">{{ appTitle }}</div>
      <div class="login-top-title__sub mt-2.5 whitespace-nowrap">
        数字稻田 · 无人机与卫星处方 · 播栽方案设计
      </div>
    </div>

    <!-- 首屏：底部居中「立即登录」按钮 -->
    <div
      v-if="!showLoginPanel"
      class="login-entry absolute bottom-14 left-1/2 z-[3] flex w-[min(92vw,360px)] -translate-x-1/2 justify-center"
    >
      <button class="login-entry-btn" type="button" @click="showLoginPanel = true">立即登录</button>
    </div>

    <!-- 点击后展示登录面板 -->
    <transition name="login-panel">
      <div
        v-if="showLoginPanel"
        class="login-dialog-wrapper relative flex min-h-[540px] w-[920px] max-w-[96vw] flex-row overflow-hidden rounded-2xl border border-[rgba(15,23,42,0.08)] bg-white/[0.72] shadow-[0_10px_30px_rgba(15,23,42,0.08)] backdrop-blur-[10px]"
      >
        <!-- 关闭按钮：隐藏面板并回到首屏「立即登录」入口 -->
        <button
          class="login-close-btn absolute right-3.5 top-3.5 z-[5] inline-flex h-[38px] w-[38px] cursor-pointer items-center justify-center rounded-full border border-[rgba(15,23,42,0.08)] bg-white/[0.72] text-[rgba(14,51,45,0.78)] shadow-[0_10px_22px_rgba(15,23,42,0.12)] transition-[transform,opacity,background-color] duration-[160ms] ease-in-out hover:-translate-y-px hover:bg-white/[0.82] active:translate-y-0 active:opacity-95 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[3px] focus-visible:outline-[rgba(22,163,148,0.5)]"
          type="button"
          aria-label="关闭登录面板"
          @click="showLoginPanel = false"
        >
          <i class="fas fa-times"></i>
        </button>

        <!-- 左侧信息面板 -->
        <div
          class="login-info-panel relative flex min-h-[540px] w-[440px] shrink-0 flex-col items-stretch justify-center overflow-hidden rounded-bl-2xl rounded-tr-none py-10 pl-10 pr-8"
        >
          <div
            class="info-content login-info-text-sheet relative z-[2] flex w-full min-w-0 flex-1 flex-col justify-center"
          >
            <div class="brand-section relative z-[1] mb-5 flex flex-row items-center gap-2.5 text-white">
              <div class="brand-icon shrink-0 text-[2.125rem] opacity-90" aria-hidden="true">
                <i class="fas fa-leaf"></i>
              </div>
              <div class="brand-name whitespace-nowrap text-[1.625rem] font-bold leading-snug tracking-wide">
                {{ appTitle }}
              </div>
            </div>

            <div class="main-title relative z-[1] mb-0 text-center text-white">
              <div class="title-line mb-2.5 text-[1.375rem] font-semibold leading-[1.45]">
                稻作生产全周期数字化管理
              </div>
              <div class="title-line text-[1.375rem] font-semibold leading-[1.45]">
                <span class="title-highlight relative inline-block">
                  一方田、一张图、云端协同
                  <div class="title-underline"></div>
                </span>
              </div>
            </div>

            <div class="features-list relative z-[1] mt-7 flex flex-col gap-[13px] border-t border-white/15 pt-7">
              <div class="features-list__label mb-1 text-xs font-semibold tracking-[0.08em] text-white/55">
                平台能力
              </div>
              <div class="feature-item flex flex-row gap-3.5 text-[0.875rem] leading-relaxed text-white/90">
                <i class="fas fa-check feature-icon"></i>
                <span class="feature-item__text">田块沙盘与遥感底图融合，种植布局一屏统览</span>
              </div>
              <div class="feature-item flex flex-row gap-3.5 text-[0.875rem] leading-relaxed text-white/90">
                <i class="fas fa-check feature-icon"></i>
                <span class="feature-item__text">无人机与卫星遥感处方共用统一任务、结果与历史</span>
              </div>
              <div class="feature-item flex flex-row gap-3.5 text-[0.875rem] leading-relaxed text-white/90">
                <i class="fas fa-check feature-icon"></i>
                <span class="feature-item__text">统一账号安全登录，支撑稻作管理业务协同</span>
              </div>
            </div>

            <div class="decorative-icon decorative-icon--subtle" aria-hidden="true">
              <i class="fas fa-globe-asia"></i>
            </div>
          </div>
        </div>

        <!-- 右侧登录表单 -->
        <div
          class="login-form-panel relative flex flex-1 flex-col items-center justify-center rounded-br-2xl rounded-tr-2xl bg-white/[0.92] p-12"
        >
          <div class="form-content relative w-full max-w-[340px] px-0.5">
            <h2 class="form-title mb-2 text-center text-2xl font-semibold text-[#16a394]">登录 WebGIS 应用</h2>
            <p class="form-subtitle mb-12 text-center text-sm text-text-quaternary">
              使用账号密码进入地图与业务管理
            </p>

            <el-form
              :ref="bindAuthFormRef"
              :model="codeForm"
              :rules="codeRules"
              label-position="right"
              class="login-el-form"
              @submit.prevent="handleCodeLogin"
            >
              <el-form-item prop="username">
                <template #label>
                  <span class="form-label text-sm font-medium text-[rgba(14,51,45,0.92)]">账号</span>
                </template>
                <el-input
                  v-model="codeForm.username"
                  placeholder="请输入系统账号"
                  size="large"
                  @input="handleUsernameInput"
                />
              </el-form-item>

              <el-form-item prop="password">
                <template #label>
                  <span class="form-label text-sm font-medium text-[rgba(14,51,45,0.92)]">密码</span>
                </template>
                <el-input
                  v-model="codeForm.password"
                  placeholder="请输入登录密码"
                  type="password"
                  show-password
                  size="large"
                  @input="handlePasswordInput"
                />
              </el-form-item>

              <el-button
                type="primary"
                class="btn-submit mt-4 h-11 w-full rounded-full text-base font-semibold tracking-[0.22em]"
                size="large"
                :loading="submitting"
                @click="handleCodeLogin"
              >
                立 即 登 录
              </el-button>
            </el-form>

            <div class="agreement mt-6 text-center text-xs leading-relaxed text-text-quaternary">
              注册登录即表示同意
              <a href="#" @click.prevent>用户协议</a>
              和
              <a href="#" @click.prevent>隐私政策</a>
            </div>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>
  
<script setup lang="ts">
import type { ComponentPublicInstance } from 'vue'
import { ref } from 'vue'
import { ElForm } from 'element-plus'
import type { AuthLoginContext } from './useAuthLogin'
const loginBgVideo = new URL('@/assets/login-bg.mp4', import.meta.url).href

const props = defineProps<{
  login: AuthLoginContext
}>()

const { codeForm, codeRules, submitting, appTitle, handleUsernameInput, handlePasswordInput, handleCodeLogin } =
  props.login

function bindAuthFormRef(el: Element | ComponentPublicInstance | null) {
  props.login.codeFormRef.value = (el as InstanceType<typeof ElForm> | null) ?? undefined
}

const showLoginPanel = ref(false)
</script>
  
  <style lang="scss" scoped>

.login-bg-video {
  pointer-events: none;
  z-index: 0;
}
  .login-page {
    box-sizing: border-box;
    min-height: 100vh;
    min-height: 100dvh;
    padding: 3rem max(0.75rem, env(safe-area-inset-right, 0px)) 3rem
      max(0.75rem, env(safe-area-inset-left, 0px));
    padding-top: max(3rem, calc(env(safe-area-inset-top, 0px) + 0.5rem));
    padding-bottom: max(3rem, calc(env(safe-area-inset-bottom, 0px) + 0.5rem));
    // background-image: url('@/assets/login-bg.jpg');
  }
  
  /* 左上角标题区（纯文字叠加，效果参考原型图） */
  .login-top-title {
    &__main {
      font-size: clamp(28px, 4.2vw, 44px);
      font-weight: 800;
      letter-spacing: 0.06em;
      line-height: 1.12;
      color: rgba(255, 255, 255, 0.98);
      -webkit-text-stroke: 1px rgba(15, 23, 42, 0.18);
      text-shadow:
        0 14px 30px rgba(15, 23, 42, 0.38),
        0 6px 14px rgba(15, 23, 42, 0.32),
        0 2px 4px rgba(15, 23, 42, 0.28);
      filter: drop-shadow(0 10px 22px rgba(15, 23, 42, 0.22));
    }
  
    &__sub {
      font-size: clamp(14px, 2.2vw, 22px);
      font-weight: 600;
      letter-spacing: 0.18em;
      color: rgba(255, 255, 255, 0.94);
      -webkit-text-stroke: 0.6px rgba(15, 23, 42, 0.14);
      text-shadow:
        0 12px 24px rgba(15, 23, 42, 0.36),
        0 4px 10px rgba(15, 23, 42, 0.3);
    }
  }
  
  .login-entry-btn {
    width: 100%;
    height: 52px;
    border-radius: 999px;
    border: 1px solid transparent;
    color: rgba(255, 255, 255, 0.92);
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-shadow:
      0 10px 20px rgba(15, 23, 42, 0.22),
      0 2px 6px rgba(15, 23, 42, 0.16);
    cursor: pointer;
    background:
      linear-gradient(
          135deg,
          rgba(255, 255, 255, 0.55) 0%,
          rgba(255, 255, 255, 0.18) 40%,
          rgba(255, 255, 255, 0.36) 100%
        )
        border-box,
      radial-gradient(circle at 18% 22%, rgba(255, 255, 255, 0.22), transparent 56%) padding-box,
      linear-gradient(135deg, rgba(16, 185, 129, 0.48) 0%, rgba(20, 184, 166, 0.42) 55%, rgba(14, 165, 233, 0.3) 100%)
        padding-box;
    background-clip: border-box, padding-box, padding-box;
    background-origin: border-box;
    box-shadow:
      0 22px 44px rgba(15, 23, 42, 0.22),
      0 8px 18px rgba(15, 23, 42, 0.14),
      inset 0 1px 0 rgba(255, 255, 255, 0.24),
      inset 0 -10px 22px rgba(15, 23, 42, 0.08);
    backdrop-filter: blur(12px) saturate(1.2);
    position: relative;
    overflow: hidden;
    will-change: transform;
    animation:
      loginCtaFloat 2.6s ease-in-out infinite,
      loginCtaPulse 2.6s ease-in-out infinite;
    transition:
      transform 160ms ease,
      box-shadow 160ms ease,
      opacity 160ms ease,
      border-color 160ms ease;
  
    &::after {
      content: '';
      position: absolute;
      top: -40%;
      left: -60%;
      width: 55%;
      height: 180%;
      background: linear-gradient(90deg, transparent 0%, rgba(255, 255, 255, 0.28) 50%, transparent 100%);
      transform: rotate(18deg);
      opacity: 0.7;
      animation: loginCtaSheen 2.8s ease-in-out infinite;
      pointer-events: none;
      mix-blend-mode: overlay;
    }
  
    &:hover {
      transform: translateY(-1px);
      box-shadow:
        0 28px 56px rgba(15, 23, 42, 0.24),
        0 10px 22px rgba(15, 23, 42, 0.16),
        inset 0 1px 0 rgba(255, 255, 255, 0.26),
        inset 0 -12px 26px rgba(15, 23, 42, 0.1);
      animation-play-state: paused;
  
      &::after {
        animation-play-state: paused;
      }
    }
  
    &:active {
      transform: translateY(0);
      opacity: 0.94;
      box-shadow:
        0 18px 38px rgba(15, 23, 42, 0.2),
        0 6px 14px rgba(15, 23, 42, 0.14),
        inset 0 1px 0 rgba(255, 255, 255, 0.22),
        inset 0 -14px 28px rgba(15, 23, 42, 0.14);
    }
  
    &:focus-visible {
      outline: 2px solid rgba(22, 163, 148, 0.6);
      outline-offset: 3px;
    }
  }
  
  @keyframes loginCtaFloat {
    0%,
    100% {
      transform: translateY(0);
    }
    50% {
      transform: translateY(-4px);
    }
  }
  
  @keyframes loginCtaPulse {
    0%,
    100% {
      filter: saturate(1) brightness(1);
    }
    50% {
      filter: saturate(1.12) brightness(1.03);
    }
  }
  
  @keyframes loginCtaSheen {
    0% {
      transform: translateX(-60%) rotate(18deg);
      opacity: 0;
    }
    35% {
      opacity: 0.65;
    }
    70% {
      transform: translateX(260%) rotate(18deg);
      opacity: 0;
    }
    100% {
      transform: translateX(260%) rotate(18deg);
      opacity: 0;
    }
  }
  
  @media (prefers-reduced-motion: reduce) {
    .login-entry-btn {
      animation: none !important;
    }
    .login-entry-btn::after {
      animation: none !important;
    }
  }
  
  .login-panel-enter-active,
  .login-panel-leave-active {
    transition:
      opacity 200ms ease,
      transform 220ms ease;
  }
  
  .login-panel-enter-from,
  .login-panel-leave-to {
    opacity: 0;
    transform: translateY(10px);
  }
  
  .login-panel-enter-to,
  .login-panel-leave-from {
    opacity: 1;
    transform: translateY(0);
  }

  /* 给品牌标题留出整行空间，同时在窄桌面窗口按比例收窄。 */
  .login-dialog-wrapper {
    width: min(920px, 96vw);
  }

  .login-info-panel {
    width: min(440px, 46vw);
  }

  .brand-name {
    white-space: nowrap;
    font-size: clamp(1.25rem, 2.25vw, 1.625rem);
    letter-spacing: 0.02em;
  }

  @media (max-width: 900px) {
    .login-info-panel {
      padding-left: 1.5rem;
      padding-right: 1.25rem;
    }

    .brand-section {
      gap: 0.5rem;
    }
  }
  
  /* 左侧信息面板：渐变与伪元素装饰（无法用原子类完整表达） */
  .login-info-panel {
    background: linear-gradient(135deg, rgba(20, 148, 136, 0.88) 0%, rgba(45, 175, 232, 0.68) 100%);
  
    &::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      bottom: 0;
      /* 减弱高光，避免与全局水印叠在一起显得“花” */
      background:
        radial-gradient(ellipse at 28% 18%, rgba(255, 255, 255, 0.1) 0%, transparent 52%),
        radial-gradient(ellipse at 72% 58%, rgba(255, 255, 255, 0.07) 0%, transparent 52%),
        radial-gradient(ellipse at 18% 78%, rgba(15, 23, 42, 0.05) 0%, transparent 58%);
      pointer-events: none;
      z-index: 1;
    }
  
    &::after {
      content: '';
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      height: 16%;
      background: linear-gradient(
        to top,
        rgba(14, 51, 45, 0.14) 0%,
        rgba(14, 51, 45, 0.06) 50%,
        transparent 100%
      );
      clip-path: polygon(
        0% 100%,
        12% 90%,
        28% 94%,
        44% 82%,
        58% 88%,
        72% 80%,
        88% 86%,
        100% 100%
      );
      pointer-events: none;
      z-index: 1;
    }
  
    /* 文案区轻微衬底：压住底纹与水印，不改整体青蓝调性 */
    .login-info-text-sheet {
      border-radius: 14px;
      padding: 1.35rem 1rem 1.5rem;
      background: linear-gradient(
        165deg,
        rgba(15, 23, 42, 0.2) 0%,
        rgba(15, 23, 42, 0.08) 42%,
        rgba(255, 255, 255, 0.04) 100%
      );
      box-shadow:
        0 14px 36px rgba(15, 23, 42, 0.12),
        inset 0 1px 0 rgba(255, 255, 255, 0.14);
    }

    .brand-section .brand-name,
    .main-title .title-line {
      text-shadow:
        0 1px 2px rgba(15, 23, 42, 0.45),
        0 2px 14px rgba(15, 23, 42, 0.18);
    }
  
    .title-highlight {
      .title-underline {
        position: absolute;
        bottom: 6px;
        left: 0;
        right: 0;
        height: 7px;
        z-index: -1;
        transform: skewX(-10deg);
        border-radius: 4px;
        background: linear-gradient(
          90deg,
          rgba(255, 255, 255, 0.15) 0%,
          rgba(255, 255, 255, 0.35) 50%,
          rgba(255, 255, 255, 0.15) 100%
        );
      }
    }
  
    .feature-item {
      align-items: flex-start;
    }
  
    .features-list__label {
      opacity: 0.95;
    }
  
    .feature-item__text {
      flex: 1;
      min-width: 0;
      line-height: 1.6;
      padding-right: 2px;
      text-shadow: 0 1px 2px rgba(15, 23, 42, 0.35);
    }
  
    .feature-icon {
      width: 24px;
      height: 24px;
      margin-top: 2px;
      border-radius: 50%;
      background-color: rgba(255, 255, 255, 0.18);
      color: #ffffff;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      font-size: 14px;
      border: 1px solid rgba(200, 230, 255, 0.25);
      box-shadow:
        inset 0 1px 2px rgba(255, 255, 255, 0.1),
        0 1px 2px rgba(0, 0, 0, 0.1);
    }
  
    .decorative-icon {
      position: absolute;
      bottom: -48px;
      left: -48px;
      font-size: 240px;
      color: rgba(255, 255, 255, 0.12);
      transform: rotate(-20deg);
      pointer-events: none;
      z-index: 0;
      filter: blur(2px);
    }
  
    .decorative-icon--subtle {
      font-size: 150px;
      color: rgba(255, 255, 255, 0.045);
      bottom: -36px;
      left: -36px;
      filter: blur(3px);
    }
  }
  
  .login-form-panel {
    .agreement a {
      color: #16a394;
      cursor: pointer;
      text-decoration: underline;
  
      &:hover {
        opacity: 0.9;
      }
    }
  }
  
  :deep(.login-page .el-input__wrapper.is-focus) {
    box-shadow: 0 0 0 2px rgba(22, 163, 148, 0.18) !important;
  }
  
  /* 表单 label：右侧对齐且与输入框垂直居中 */
  :deep(.login-el-form.el-form--label-right .el-form-item) {
    .el-form-item__label {
      align-items: center;
      display: flex;
      flex-direction: row;
      height: 40px;
      line-height: 40px;
    }
  }

  :deep(.login-page .el-button--primary) {
    --el-color-primary: #16a394;
    --el-color-primary-light-3: rgba(22, 163, 148, 0.72);
    --el-color-primary-light-5: rgba(22, 163, 148, 0.5);
    --el-color-primary-light-7: rgba(22, 163, 148, 0.3);
    --el-color-primary-light-8: rgba(22, 163, 148, 0.2);
    --el-color-primary-light-9: rgba(22, 163, 148, 0.12);
  }
  
  /* “立即登录”按钮：与整体蓝绿玻璃拟态一致 */
  .btn-submit.el-button--primary {
    border: 1px solid rgba(255, 255, 255, 0.22) !important;
    background:
      linear-gradient(
          135deg,
          rgba(255, 255, 255, 0.72) 0%,
          rgba(255, 255, 255, 0.2) 40%,
          rgba(255, 255, 255, 0.5) 100%
        )
        border-box,
      linear-gradient(135deg, rgba(22, 163, 148, 0.78) 0%, rgba(56, 189, 248, 0.66) 100%) padding-box !important;
    background-clip: border-box, padding-box !important;
    box-shadow:
      0 18px 36px rgba(15, 23, 42, 0.14),
      0 6px 14px rgba(15, 23, 42, 0.1),
      inset 0 1px 0 rgba(255, 255, 255, 0.24) !important;
    backdrop-filter: blur(10px) saturate(1.12);
    transition:
      transform 160ms ease,
      box-shadow 160ms ease,
      filter 160ms ease,
      opacity 160ms ease;
  
    &:hover {
      transform: translateY(-1px);
      filter: saturate(1.06) brightness(1.02);
      box-shadow:
        0 22px 44px rgba(15, 23, 42, 0.16),
        0 8px 18px rgba(15, 23, 42, 0.12),
        inset 0 1px 0 rgba(255, 255, 255, 0.26) !important;
    }
  
    &:active {
      transform: translateY(0);
      opacity: 0.96;
      filter: saturate(1) brightness(0.99);
      box-shadow:
        0 14px 30px rgba(15, 23, 42, 0.14),
        0 5px 12px rgba(15, 23, 42, 0.11),
        inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
    }
  
    &:focus-visible {
      outline: 2px solid rgba(22, 163, 148, 0.45);
      outline-offset: 3px;
    }
  }
  
  .btn-submit.el-button--primary.is-loading,
  .btn-submit.el-button--primary.is-disabled,
  .btn-submit.el-button--primary.is-disabled:hover,
  .btn-submit.el-button--primary.is-disabled:active {
    transform: none !important;
    filter: none !important;
    opacity: 0.82 !important;
    box-shadow:
      0 14px 30px rgba(15, 23, 42, 0.12),
      0 5px 12px rgba(15, 23, 42, 0.1),
      inset 0 1px 0 rgba(255, 255, 255, 0.2) !important;
  }
  </style>
