<template>
  <div
    class="login-page relative flex min-h-screen flex-row items-center justify-center bg-cover bg-center bg-no-repeat py-12"
  >
    <!-- 左上角标题区（与首屏/登录面板状态无关） -->
    <div
      class="login-top-title pointer-events-none absolute top-[clamp(22px,10vh,96px)] left-[clamp(18px,8vw,110px)] z-[3] max-w-[min(86vw,980px)] select-none max-[640px]:left-4 max-[640px]:right-4 max-[640px]:max-w-[calc(100vw-32px)]"
      :aria-label="appTitle"
    >
      <div class="login-top-title__main whitespace-nowrap max-[640px]:whitespace-normal">{{ appTitle }}</div>
      <div class="login-top-title__sub mt-2.5 whitespace-nowrap max-[640px]:whitespace-normal">
        施肥处方生成 · 播栽方案设计 · AI农业智能体
      </div>
    </div>

    <!-- 首屏：底部居中“立即登录”按钮 -->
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
        class="login-dialog-wrapper relative flex max-h-none min-h-0 w-full max-w-[92vw] flex-col overflow-hidden rounded-lg border border-[rgba(15,23,42,0.08)] bg-white/[0.72] shadow-[0_10px_30px_rgba(15,23,42,0.08)] backdrop-blur-[10px] max-md:m-4 md:min-h-[540px] md:w-[820px] md:flex-row md:rounded-2xl"
      >
        <!-- 关闭按钮：隐藏面板并回到首屏“立即登录”入口 -->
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
          class="login-info-panel relative flex min-h-[300px] shrink-0 basis-auto flex-col items-center justify-center overflow-hidden rounded-t-lg p-8 px-6 min-[768px]:min-h-0 min-[768px]:basis-[360px] min-[768px]:rounded-bl-2xl min-[768px]:rounded-tr-none min-[768px]:p-12 min-[768px]:px-12"
        >
          <div class="info-content relative z-[2] w-full max-w-[320px] drop-shadow-[0_10px_24px_rgba(15,23,42,0.14)]">
            <div class="brand-section mb-8 flex flex-row items-center gap-2 text-[rgba(255,255,255,0.95)] min-[768px]:mb-12">
              <div class="brand-icon text-2xl opacity-90">
                <i class="fas fa-map"></i>
              </div>
              <div class="brand-name text-lg font-semibold tracking-wide">WebGIS 基础模板</div>
            </div>

            <div class="main-title mb-8 text-white min-[768px]:mb-12">
              <div class="title-line mb-2 text-2xl font-bold leading-snug min-[768px]:text-[32px] min-[768px]:leading-[1.4]">
                地图可视化与业务集成
              </div>
              <div class="title-line text-2xl font-bold leading-snug min-[768px]:text-[32px] min-[768px]:leading-[1.4]">
                <span class="title-highlight relative inline-block">
                  开箱即用的前端骨架
                  <div class="title-underline"></div>
                </span>
              </div>
            </div>

            <div class="features-list flex flex-col gap-2 min-[768px]:gap-4">
              <div class="feature-item flex flex-row items-center gap-4 text-sm leading-relaxed text-[rgba(255,255,255,0.95)] min-[768px]:text-[15px]">
                <i class="fas fa-check feature-icon"></i>
                <span>二三维地图与常用 GIS 交互</span>
              </div>
              <div class="feature-item flex flex-row items-center gap-4 text-sm leading-relaxed text-[rgba(255,255,255,0.95)] min-[768px]:text-[15px]">
                <i class="fas fa-check feature-icon"></i>
                <span>接口、路由与登录态已封装</span>
              </div>
              <div class="feature-item flex flex-row items-center gap-4 text-sm leading-relaxed text-[rgba(255,255,255,0.95)] min-[768px]:text-[15px]">
                <i class="fas fa-check feature-icon"></i>
                <span>含管理端示例，可按需裁剪扩展</span>
              </div>
            </div>

            <div class="decorative-icon max-md:hidden">
              <i class="fas fa-globe-asia"></i>
            </div>
          </div>
        </div>

        <!-- 右侧登录表单 -->
        <div
          class="login-form-panel relative flex flex-1 flex-col items-center justify-center rounded-b-lg bg-white/[0.92] p-6 min-[768px]:rounded-bl-none min-[768px]:rounded-br-2xl min-[768px]:rounded-tr-2xl min-[768px]:p-12"
        >
          <div class="form-content relative w-full max-w-[340px]">
            <h2 class="form-title mb-2 text-center text-2xl font-semibold text-[#16a394]">登录 WebGIS 应用</h2>
            <p class="form-subtitle mb-12 text-center text-sm text-text-quaternary">使用账号密码进入地图与业务管理</p>

            <el-form ref="codeFormRef" :model="codeForm" :rules="codeRules" @submit.prevent="handleCodeLogin">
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
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElForm, type FormRules } from 'element-plus'
import { useUserStore } from '@/store/modules/user'
import { getCurrentUser, postUserLogin } from '@/api/auth'
import { setToken } from '@/utils/auth'
import { encryptByPublicKey } from '@/utils/rsa'
import { appLogger } from '@/utils/logger'
import to from 'await-to-js'
import { UserLoginData } from '@/api/auth/types'

const router = useRouter()
const codeFormRef = ref<InstanceType<typeof ElForm>>()
const submitting = ref(false)
const showLoginPanel = ref(false)

const codeForm = reactive({
  username: '',
  password: ''
})

const userStore = useUserStore()

//computed
const appTitle = computed<string>(()=>import.meta.env.VITE_APP_TITLE || '');

// 表单验证规则
const codeRules: FormRules = {
  username: [
    { required: true, message: '请输入账号', trigger: 'blur' },
    {
      pattern: /^[A-Za-z][A-Za-z0-9]{5,}$/,
      message: '账号需字母开头，仅字母+数字，至少6位',
      trigger: ['blur', 'change']
    }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    {
      pattern: /^[^\s]{6,}$/,
      message: '密码至少6位，允许字母/数字/下划线/特殊字符，但不能包含空格',
      trigger: ['blur', 'change']
    }
  ]
}

// 账号输入处理（去除空格）
const handleUsernameInput = (value: string) => {
  codeForm.username = value.replace(/\s+/g, '')
}

// 密码输入处理（不允许空格）
const handlePasswordInput = (value: string) => {
  codeForm.password = value.replace(/\s+/g, '')
}

// 账号密码登录
const handleCodeLogin = async () => {
  if (!codeFormRef.value) return

  await codeFormRef.value.validate((valid) => {
    if (!valid) return

    submitting.value = true

    // 真实登录请求：账号 + 密码
    ;(async () => {
      let encryptedPassword = ''
      try {
        encryptedPassword = encryptByPublicKey(codeForm.password)
      } catch (e: any) {
        submitting.value = false
        ElMessage.error(e?.message || '密码加密失败，请稍后重试')
        return
      }
      const _loginData: UserLoginData = {
        userAccount: codeForm.username,
        encryptedPassword
      }
      appLogger.debug('_loginData::', _loginData);
      const [error, response] = await to(
        postUserLogin(_loginData)
      )


      submitting.value = false

      if (error) {
        ElMessage.error(error.message || '登录失败，请检查账号或密码')
        return
      }

      if (response && response.code === 200) {
        if (response.data?.tokenValue) {
          // 保存 token（Authorization Bearer）
          setToken(response.data.tokenValue)
        }

        // 拉取当前用户信息，确保前端角色与后端一致
        const [meError, meResp] = await to(getCurrentUser())
        if (meError || !meResp || meResp.code !== 200 || !meResp.data) {
          ElMessage.error('登录成功但获取用户信息失败，请重试')
          return
        }

        userStore.login(meResp.data)

        ElMessage.success('登录成功！')

        // 跳转到首页或之前访问的页面
        const returnUrl = router.currentRoute.value.query.return as string | undefined
        if (returnUrl) {
          router.push(decodeURIComponent(returnUrl))
        } else {
          router.push('/')
        }
      } else {
        ElMessage.error(response?.msg || '登录失败，请检查账号或密码')
      }
    })()
  })
}

</script>

<style lang="scss" scoped>
.login-page {
  background-image: url('@/assets/login-bg.jpg');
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

/* 左侧信息面板：渐变与伪元素装饰（无法用原子类完整表达） */
.login-info-panel {
  background: linear-gradient(135deg, rgba(22, 163, 148, 0.92) 0%, rgba(56, 189, 248, 0.72) 100%);

  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background:
      radial-gradient(ellipse at 30% 20%, rgba(255, 255, 255, 0.22) 0%, transparent 55%),
      radial-gradient(ellipse at 70% 60%, rgba(255, 255, 255, 0.16) 0%, transparent 55%),
      radial-gradient(ellipse at 20% 80%, rgba(15, 23, 42, 0.08) 0%, transparent 60%);
    pointer-events: none;
    z-index: 1;
  }

  &::after {
    content: '';
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 40%;
    background: linear-gradient(
      to top,
      rgba(14, 51, 45, 0.32) 0%,
      rgba(14, 51, 45, 0.18) 30%,
      transparent 100%
    );
    clip-path: polygon(
      0% 100%,
      15% 85%,
      30% 90%,
      45% 75%,
      60% 80%,
      75% 70%,
      90% 75%,
      100% 100%
    );
    pointer-events: none;
    z-index: 1;
  }

  .title-highlight {
    .title-underline {
      position: absolute;
      bottom: 10px;
      left: 0;
      right: 0;
      height: 10px;
      z-index: -1;
      transform: skewX(-10deg);
      border-radius: 5px;
      background: linear-gradient(
        90deg,
        rgba(255, 255, 255, 0.15) 0%,
        rgba(255, 255, 255, 0.35) 50%,
        rgba(255, 255, 255, 0.15) 100%
      );
    }
  }

  .feature-icon {
    width: 24px;
    height: 24px;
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
    bottom: -60px;
    left: -60px;
    font-size: 240px;
    color: rgba(255, 255, 255, 0.12);
    transform: rotate(-20deg);
    pointer-events: none;
    z-index: 1;
    filter: blur(2px);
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

/* 表单 label 与输入框垂直居中（Element Plus large 输入框高度为 40px） */
:deep(.el-form-item) {
    .el-form-item__label{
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
