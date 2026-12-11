import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElForm, type FormRules } from 'element-plus'
import { useUserStore } from '@/store/modules/user'
import { getCurrentUser, postUserLogin } from '@/api/auth'
import { setToken } from '@/utils/auth'
import { encryptByPublicKey } from '@/utils/rsa'
import to from 'await-to-js'
import type { UserLoginData } from '@/api/auth/types'

function getHttpStatus(error: unknown): number | undefined {
  if (!error || typeof error !== 'object') return undefined
  if ('code' in error && typeof (error as { code?: unknown }).code === 'number') {
    return (error as { code: number }).code
  }
  if (!('response' in error)) return undefined
  const response = (error as { response?: unknown }).response
  if (!response || typeof response !== 'object' || !('status' in response)) return undefined
  const status = (response as { status?: unknown }).status
  return typeof status === 'number' ? status : undefined
}

function getSafeReturnUrl(value: unknown): string | undefined {
  if (typeof value !== 'string' || !value) return undefined
  try {
    const decoded = decodeURIComponent(value)
    return decoded.startsWith('/') && !decoded.startsWith('//') ? decoded : undefined
  } catch {
    return undefined
  }
}

export function useAuthLogin() {
  const router = useRouter()
  const codeFormRef = ref<InstanceType<typeof ElForm>>()
  const submitting = ref(false)
  const submitError = ref('')
  const submitErrorKind = ref<'invalid' | 'network' | 'session' | 'unauthorized' | ''>('')

  const codeForm = reactive({
    username: '',
    password: ''
  })

  const userStore = useUserStore()

  const appTitle = computed<string>(() => import.meta.env.VITE_APP_TITLE || '')
  const entryContext = computed(() => {
    const query = router.currentRoute.value.query
    if (query.expired === '1' || query.reason === 'session-expired') return '登录状态已过期，请重新登录后继续。'
    if (query.unauthorized === '1' || query.reason === 'unauthorized') return '当前账号无权访问该页面，请使用有权限的账号登录。'
    return ''
  })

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

  const handleUsernameInput = (value: string) => {
    codeForm.username = value.replace(/\s+/g, '')
  }

  const handlePasswordInput = (value: string) => {
    codeForm.password = value.replace(/\s+/g, '')
  }

  const handleCodeLogin = async () => {
    if (!codeFormRef.value) return
    if (submitting.value) return
    submitError.value = ''
    submitErrorKind.value = ''
    const valid = await codeFormRef.value.validate().catch(() => false)
    if (!valid) return
    submitting.value = true
    try {
        let encryptedPassword = ''
        try {
          encryptedPassword = encryptByPublicKey(codeForm.password)
        } catch (e: any) {
          submitErrorKind.value = 'network'
          submitError.value = e?.message || '密码加密失败，请稍后重试'
          return
        }
        const _loginData: UserLoginData = {
          userAccount: codeForm.username,
          encryptedPassword
        }
        const [error, response] = await to(postUserLogin(_loginData))

        if (error) {
          const status = getHttpStatus(error)
          submitErrorKind.value = status === 401 ? 'invalid' : 'network'
          submitError.value = status === 401 ? '账号或密码错误，请重试。' : '网络暂时不可用，请检查连接后重试。'
          return
        }

        if (response && response.code === 200) {
          if (response.data?.tokenValue) {
            setToken(response.data.tokenValue)
          }

          const [meError, meResp] = await to(getCurrentUser())
          if (meError || !meResp || meResp.code !== 200 || !meResp.data) {
            submitErrorKind.value = 'session'
            submitError.value = '登录成功，但用户信息暂时无法读取，请重试。'
            return
          }

          userStore.login(meResp.data)

          ElMessage.success('登录成功！')

          const returnUrl = getSafeReturnUrl(router.currentRoute.value.query.return || router.currentRoute.value.query.redirect)
          if (returnUrl) {
            router.push(returnUrl)
          } else {
            router.push('/')
          }
        } else {
          submitErrorKind.value = response?.code === 401 ? 'invalid' : 'network'
          submitError.value = response?.msg || (response?.code === 401 ? '账号或密码错误，请重试。' : '登录服务暂时不可用，请稍后重试。')
        }
    } finally {
      submitting.value = false
    }
  }

  return {
    codeFormRef,
    codeForm,
    codeRules,
    submitting,
    appTitle,
    submitError,
    submitErrorKind,
    entryContext,
    handleUsernameInput,
    handlePasswordInput,
    handleCodeLogin
  }
}

export type AuthLoginContext = ReturnType<typeof useAuthLogin>
