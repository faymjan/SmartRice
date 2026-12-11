<template>
  <div
    class="login-page login-page--mobile relative flex min-h-screen w-full flex-col items-stretch justify-center bg-cover bg-center bg-no-repeat"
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
  <div class="login-mobile">
    <div class="login-mobile__brand">
      <div class="login-mobile__logo" aria-hidden="true">
        <i class="fas fa-leaf"></i>
      </div>
      <h1 class="login-mobile__title">{{ login.appTitle }}</h1>
    </div>

    <div class="login-mobile__card">
      <h2 class="login-mobile__card-title">账号登录</h2>
      <p class="login-mobile__card-sub">使用账号密码进入系统</p>

      <el-form
        :ref="(el) => setFormRef(el)"
        :model="login.codeForm"
        :rules="login.codeRules"
        label-position="top"
        class="login-mobile-form"
        @submit.prevent="login.handleCodeLogin"
      >
        <el-form-item prop="username">
          <template #label>
            <span class="login-mobile-form__label">账号</span>
          </template>
          <el-input
            v-model="login.codeForm.username"
            placeholder="请输入系统账号"
            size="large"
            @input="login.handleUsernameInput"
          />
        </el-form-item>

        <el-form-item prop="password">
          <template #label>
            <span class="login-mobile-form__label">密码</span>
          </template>
          <el-input
            v-model="login.codeForm.password"
            placeholder="请输入登录密码"
            type="password"
            show-password
            size="large"
            @input="login.handlePasswordInput"
          />
        </el-form-item>

        <el-button
          type="primary"
          class="login-mobile-submit btn-submit-mobile"
          size="large"
          :loading="submitBtnLoading"
          @click="login.handleCodeLogin"
        >
          立即登录
        </el-button>
      </el-form>

      <div class="login-mobile__agreement">
        注册登录即表示同意
        <a href="#" @click.prevent>用户协议</a>
        和
        <a href="#" @click.prevent>隐私政策</a>
      </div>
    </div>
  </div>
  </div>
</template>

<script setup lang="ts">
import type { ComponentPublicInstance } from 'vue'
import { computed, unref } from 'vue'
import { ElForm } from 'element-plus'
import type { AuthLoginContext } from './useAuthLogin'
const loginBgVideo = new URL('@/assets/login-bg.mp4', import.meta.url).href

const props = defineProps<{
  login: AuthLoginContext
}>()

/** props 浅层解包：模板里直接写 login.submitting 会得到 Ref 对象，loading 恒为 true */
const submitBtnLoading = computed(() => unref(props.login.submitting))

function setFormRef(el: Element | ComponentPublicInstance | null) {
  props.login.codeFormRef.value = (el as InstanceType<typeof ElForm> | null) ?? undefined
}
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
  overflow: hidden;
}

.login-page--mobile {
  flex-direction: column;
  align-items: stretch;
  justify-content: center;
}

.login-bg-video {
  pointer-events: none;
  z-index: 0;
}


.login-mobile-embed {
  position: relative;
  z-index: 1;
}
.login-mobile {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  flex: 1;
  min-height: 0;
  height: 100%;
  padding: max(1.25rem, env(safe-area-inset-top, 0px)) max(1rem, env(safe-area-inset-right, 0px))
    max(1.25rem, env(safe-area-inset-bottom, 0px)) max(1rem, env(safe-area-inset-left, 0px));
}

.login-mobile__brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  margin-bottom: 1.75rem;
  color: rgba(255, 255, 255, 0.98);
}

.login-mobile__logo {
  font-size: 2.5rem;
  line-height: 1;
  margin-bottom: 0.75rem;
  opacity: 0.95;
  filter: drop-shadow(0 2px 8px rgba(15, 23, 42, 0.25));
}

.login-mobile__title {
  margin: 0;
  max-width: 20rem;
  font-size: clamp(1.125rem, 4.2vw, 1.35rem);
  font-weight: 800;
  line-height: 1.35;
  letter-spacing: 0.04em;
  text-shadow:
    0 2px 8px rgba(15, 23, 42, 0.35),
    0 1px 2px rgba(15, 23, 42, 0.28);
}

.login-mobile__card {
  width: 100%;
  max-width: 22rem;
  padding: 1.35rem 1.15rem 1.5rem;
  border-radius: 16px;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 12px 36px rgba(15, 23, 42, 0.12);
  backdrop-filter: blur(10px);
}

.login-mobile__card-title {
  margin: 0 0 0.35rem;
  text-align: center;
  font-size: 1.25rem;
  font-weight: 600;
  color: #16a394;
}

.login-mobile__card-sub {
  margin: 0 0 1.25rem;
  text-align: center;
  font-size: 0.8125rem;
  line-height: 1.45;
  color: rgba(14, 51, 45, 0.55);
}

.login-mobile-form__label {
  font-size: 0.8125rem;
  font-weight: 600;
  color: rgba(14, 51, 45, 0.88);
}

.login-mobile-submit {
  margin-top: 0.5rem;
  width: 100%;
  height: 2.75rem;
  border-radius: 999px;
  font-size: 1rem;
  font-weight: 600;
  letter-spacing: 0.12em;
}

.login-mobile__agreement {
  margin-top: 1.25rem;
  text-align: center;
  font-size: 0.6875rem;
  line-height: 1.55;
  color: rgba(14, 51, 45, 0.5);

  a {
    color: #16a394;
    text-decoration: underline;
    cursor: pointer;
  }
}

:deep(.login-mobile-form .el-form-item) {
  margin-bottom: 16px;
}

:deep(.login-mobile-form .el-form-item__label) {
  padding-bottom: 6px;
  line-height: 1.35;
}

:deep(.login-mobile .el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 2px rgba(22, 163, 148, 0.18) !important;
}

:deep(.btn-submit-mobile.el-button--primary) {
  --el-color-primary: #16a394;
  --el-color-primary-light-3: rgba(22, 163, 148, 0.72);
  --el-color-primary-light-5: rgba(22, 163, 148, 0.5);
  --el-color-primary-light-7: rgba(22, 163, 148, 0.3);
  --el-color-primary-light-8: rgba(22, 163, 148, 0.2);
  --el-color-primary-light-9: rgba(22, 163, 148, 0.12);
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
    0 12px 28px rgba(15, 23, 42, 0.12),
    inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
}
</style>
