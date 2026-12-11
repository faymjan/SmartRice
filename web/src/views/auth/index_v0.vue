<template>
  <div class="login-page">
    <!-- 左上角标题区（与首屏/登录面板状态无关） -->
    <div class="login-top-title" :aria-label="appTitle">
      <div class="login-top-title__main">{{ appTitle }}</div>
      <div class="login-top-title__sub">地图应用 · 开箱即用 · 可扩展</div>
    </div>

    <!-- 首屏：底部居中“立即登录”按钮 -->
    <div v-if="!showLoginPanel" class="login-entry">
      <button class="login-entry-btn" type="button" @click="showLoginPanel = true">立即登录</button>
    </div>

    <!-- 点击后展示登录面板 -->
    <transition name="login-panel">
      <div v-if="showLoginPanel" class="login-dialog-wrapper">
        <!-- 关闭按钮：隐藏面板并回到首屏“立即登录”入口 -->
        <button class="login-close-btn" type="button" aria-label="关闭登录面板" @click="showLoginPanel = false">
          <i class="fas fa-times"></i>
        </button>

        <!-- 左侧信息面板 -->
        <div class="login-info-panel">
          <div class="info-content">
            <div class="brand-section">
              <div class="brand-icon">
                <i class="fas fa-map"></i>
              </div>
              <div class="brand-name">WebGIS 项目基础模板</div>
            </div>

            <div class="main-title">
              <div class="title-line">面向空间可视化与业务集成的</div>
              <div class="title-line">
                <span class="title-highlight">前端工程骨架</span>
                <div class="title-underline"></div>
              </div>
            </div>

            <div class="features-list">
              <div class="feature-item">
                <i class="fas fa-check feature-icon"></i>
                <span>二三维地图与常用 GIS 交互能力，便于接入业务图层</span>
              </div>
              <div class="feature-item">
                <i class="fas fa-check feature-icon"></i>
                <span>统一接口封装、路由与登录态，减少重复搭建成本</span>
              </div>
              <div class="feature-item">
                <i class="fas fa-check feature-icon"></i>
                <span>内置管理端示例：用户、字典与系统参数等基础能力</span>
              </div>
              <div class="feature-item">
                <i class="fas fa-check feature-icon"></i>
                <span>目录与分层清晰，可按项目需要裁剪或扩展模块</span>
              </div>
              <div class="feature-item">
                <i class="fas fa-check feature-icon"></i>
                <span>适合作为大屏展示、行业 GIS 或内部运维类应用的起点</span>
              </div>
            </div>

            <div class="decorative-icon">
              <i class="fas fa-globe-asia"></i>
            </div>
          </div>
        </div>

        <!-- 右侧登录表单 -->
        <div class="login-form-panel">
          <div class="form-content">
            <h2 class="form-title">登录进入三维军事推演平台</h2>
            <p class="form-subtitle">使用账号密码登录，开展战场建模、任务推演与决策评估</p>

            <el-form ref="codeFormRef" :model="codeForm" :rules="codeRules" @submit.prevent="handleCodeLogin">
              <el-form-item prop="username">
                <template #label>
                  <span class="form-label">账号</span>
                </template>
                <el-input
                  v-model="codeForm.username"
                  placeholder="请输入作战账号（字母开头，字母+数字，至少6位）"
                  size="large"
                  @input="handleUsernameInput"
                />
              </el-form-item>

              <el-form-item prop="password">
                <template #label>
                  <span class="form-label">密码</span>
                </template>
                <el-input
                  v-model="codeForm.password"
                  placeholder="请输入登录密码（至少6位，不能包含空格）"
                  type="password"
                  show-password
                  size="large"
                  @input="handlePasswordInput"
                />
              </el-form-item>

              <el-button type="primary" class="btn-submit" size="large" :loading="submitting" @click="handleCodeLogin">
                立 即 登 录
              </el-button>
            </el-form>

            <div class="agreement">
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
  --login-primary: #16a394;
  --login-primary-weak: rgba(22, 163, 148, 0.12);
  --login-text: rgba(14, 51, 45, 0.92);
  --login-text-2: rgba(14, 51, 45, 0.65);
  --login-border: rgba(15, 23, 42, 0.08);
  --login-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);

  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  /* 背景图 + 渐变氛围叠加（图在最底层，渐变做柔光遮罩） */
  background: url('@/assets/login-bg.png');
  background-repeat: no-repeat;
  background-position: center;
  background-size: cover;
  position: relative;
  padding: $spacing-2xl 0;
}

/* 左上角标题区（纯文字叠加，效果参考原型图） */
.login-top-title {
  position: absolute;
  /* 百分比定位在不同屏幕差异较大：用 clamp 限定一个合理范围 */
  top: clamp(22px, 10vh, 96px);
  left: clamp(18px, 8vw, 110px);
  z-index: 3;
  pointer-events: none;
  user-select: none;
  max-width: min(86vw, 980px);

  &__main {
    font-size: clamp(28px, 4.2vw, 44px);
    font-weight: 800;
    letter-spacing: 0.06em;
    line-height: 1.12;
    color: rgba(255, 255, 255, 0.98);
    /* 轻描边让白字在亮背景处也清晰（仍保持“纯文字”叠加） */
    -webkit-text-stroke: 1px rgba(15, 23, 42, 0.18);
    text-shadow:
      0 14px 30px rgba(15, 23, 42, 0.38),
      0 6px 14px rgba(15, 23, 42, 0.32),
      0 2px 4px rgba(15, 23, 42, 0.28);
    filter: drop-shadow(0 10px 22px rgba(15, 23, 42, 0.22));
    white-space: nowrap;
  }

  &__sub {
    margin-top: 10px;
    font-size: clamp(14px, 2.2vw, 22px);
    font-weight: 600;
    letter-spacing: 0.18em;
    color: rgba(255, 255, 255, 0.94);
    -webkit-text-stroke: 0.6px rgba(15, 23, 42, 0.14);
    text-shadow:
      0 12px 24px rgba(15, 23, 42, 0.36),
      0 4px 10px rgba(15, 23, 42, 0.3);
    white-space: nowrap;
  }
}

/* 小屏：标题允许换行，避免溢出 */
@media (max-width: 640px) {
  .login-top-title {
    left: 16px;
    right: 16px;
    max-width: calc(100vw - 32px);

    &__main,
    &__sub {
      white-space: normal;
    }
  }
}

/* 首屏入口按钮（底部居中） */
.login-entry {
  position: absolute;
  left: 50%;
  bottom: 56px;
  transform: translateX(-50%);
  z-index: 3;
  width: min(92vw, 360px);
  display: flex;
  justify-content: center;
}

.login-entry-btn {
  width: 100%;
  height: 52px;
  border-radius: 999px;
  /* 玻璃胶囊：用双层背景实现“渐变描边” */
  border: 1px solid transparent;
  color: rgba(255, 255, 255, 0.92);
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-shadow:
    0 10px 20px rgba(15, 23, 42, 0.22),
    0 2px 6px rgba(15, 23, 42, 0.16);
  cursor: pointer;
  /* 更贴合背景：玻璃拟态 + 柔和青绿渐变 */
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
  /* 自动引导动效：轻微漂浮 + 呼吸感 */
  animation:
    loginCtaFloat 2.6s ease-in-out infinite,
    loginCtaPulse 2.6s ease-in-out infinite;
  transition:
    transform 160ms ease,
    box-shadow 160ms ease,
    opacity 160ms ease,
    border-color 160ms ease;

  /* 高光扫过（更克制，避免喧宾夺主） */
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

/* 无障碍：系统开启“减少动态效果”时，自动禁用动画 */
@media (prefers-reduced-motion: reduce) {
  .login-entry-btn {
    animation: none !important;
  }
  .login-entry-btn::after {
    animation: none !important;
  }
}

/* 登录面板出现动画：淡入 + 轻微上滑 */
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

/* 登录页面主体（左右两栏） */
.login-dialog-wrapper {
  display: flex;
  min-height: 600px;
  overflow: hidden;
  width: 900px;
  max-width: 92vw;
  border-radius: 16px;
  border: 1px solid var(--login-border);
  box-shadow: var(--login-shadow);
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(10px);
  position: relative;
}

/* 右上角关闭按钮 */
.login-close-btn {
  position: absolute;
  top: 14px;
  right: 14px;
  width: 38px;
  height: 38px;
  border-radius: 999px;
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: rgba(255, 255, 255, 0.72);
  color: rgba(14, 51, 45, 0.78);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 5;
  box-shadow: 0 10px 22px rgba(15, 23, 42, 0.12);
  transition:
    transform 160ms ease,
    opacity 160ms ease,
    background-color 160ms ease;

  &:hover {
    transform: translateY(-1px);
    background: rgba(255, 255, 255, 0.82);
  }

  &:active {
    transform: translateY(0);
    opacity: 0.95;
  }

  &:focus-visible {
    outline: 2px solid rgba(22, 163, 148, 0.5);
    outline-offset: 3px;
  }
}

/* 左侧信息面板 */
.login-info-panel {
  flex: 0 0 400px;
  background: linear-gradient(135deg, rgba(22, 163, 148, 0.92) 0%, rgba(56, 189, 248, 0.72) 100%);
  position: relative;
  padding: $spacing-2xl;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border-radius: 16px 0 0 16px;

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

  .info-content {
    position: relative;
    z-index: 2;
    width: 100%;
    max-width: 320px;
    filter: drop-shadow(0 10px 24px rgba(15, 23, 42, 0.14));
  }

  .brand-section {
    display: flex;
    align-items: center;
    gap: $spacing-sm;
    margin-bottom: $spacing-2xl;
    color: rgba(255, 255, 255, 0.95);

    .brand-icon {
      font-size: 24px;
      opacity: 0.9;
    }

    .brand-name {
      font-size: 18px;
      font-weight: 600;
      letter-spacing: 0.5px;
    }
  }

  .main-title {
    margin-bottom: $spacing-2xl;
    color: $bg-white;

    .title-line {
      font-size: 32px;
      font-weight: 700;
      line-height: 1.4;
      margin-bottom: $spacing-sm;
    }

    .title-highlight {
      position: relative;
      display: inline-block;

      .title-underline {
        position: absolute;
        bottom: 10px;
        left: 0;
        right: 0;
        height: 10px;
        background: rgba(255, 255, 255, 0.28);
        border-radius: 5px;
        z-index: -1;
        transform: skewX(-10deg);
        background: linear-gradient(
          90deg,
          rgba(255, 255, 255, 0.15) 0%,
          rgba(255, 255, 255, 0.35) 50%,
          rgba(255, 255, 255, 0.15) 100%
        );
      }
    }
  }

  .features-list {
    display: flex;
    flex-direction: column;
    gap: $spacing-md;

    .feature-item {
      display: flex;
      align-items: center;
      gap: $spacing-md;
      color: rgba(255, 255, 255, 0.95);
      font-size: 15px;
      line-height: 1.6;

      .feature-icon {
        width: 24px;
        height: 24px;
        border-radius: 50%;
        background-color: rgba(255, 255, 255, 0.18);
        color: $bg-white;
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
    }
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

/* 右侧登录表单面板 */
.login-form-panel {
  flex: 1;
  background: rgba(255, 255, 255, 0.92);
  padding: $spacing-2xl;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  border-radius: 0 16px 16px 0;

  .form-content {
    width: 100%;
    max-width: 380px;
    position: relative;
  }

  .form-title {
    font-size: 24px;
    font-weight: 600;
    color: var(--login-primary);
    margin: 0 0 $spacing-sm 0;
    text-align: center;
  }

  .form-subtitle {
    font-size: 14px;
    color: $text-quaternary;
    text-align: center;
    margin: 0 0 $spacing-2xl 0;
  }

  .form-label {
    color: var(--login-text);
    font-size: 14px;
    font-weight: 500;
  }

  .btn-submit {
    width: 100%;
    margin-top: $spacing-md;
    font-size: 16px;
    font-weight: 600;
    height: 44px;
  }

  .agreement {
    margin-top: $spacing-lg;
    text-align: center;
    font-size: 12px;
    color: $text-quaternary;
    line-height: 1.6;

    a {
      color: var(--login-primary);
      cursor: pointer;
      text-decoration: underline;

      &:hover {
        opacity: 0.9;
      }
    }
  }
}

/* 仅在登录页范围内微调 Element Plus 的交互色（避免影响全局主题） */
:deep(.login-page .el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 2px rgba(22, 163, 148, 0.18) !important;
}

:deep(.login-page .el-button--primary) {
  --el-color-primary: var(--login-primary);
  --el-color-primary-light-3: rgba(22, 163, 148, 0.72);
  --el-color-primary-light-5: rgba(22, 163, 148, 0.5);
  --el-color-primary-light-7: rgba(22, 163, 148, 0.3);
  --el-color-primary-light-8: rgba(22, 163, 148, 0.2);
  --el-color-primary-light-9: rgba(22, 163, 148, 0.12);
}

/* 响应式适配 */
@media (max-width: 768px) {
  .login-dialog-wrapper {
    flex-direction: column;
    min-height: auto;
    width: 100%;
    margin: $spacing-md;
  }

  .login-info-panel {
    flex: 0 0 auto;
    padding: $spacing-xl $spacing-lg;
    min-height: 300px;
    border-radius: $radius-md $radius-md 0 0;

    .brand-section {
      margin-bottom: $spacing-lg;
    }

    .main-title {
      margin-bottom: $spacing-lg;

      .title-line {
        font-size: 24px;
      }
    }

    .features-list {
      gap: $spacing-sm;

      .feature-item {
        font-size: 14px;
      }
    }

    .decorative-icon {
      display: none;
    }
  }

  .login-form-panel {
    padding: $spacing-lg;
    border-radius: 0 0 $radius-md $radius-md;
  }

  .back-home {
    top: 12px;
    left: 12px;
  }
}
</style>
