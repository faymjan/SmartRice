import router from './router'
import NProgress from 'nprogress'
import 'nprogress/nprogress.css'
import { getToken, removeToken } from '@/utils/auth'
import { useUserStore } from '@/store/modules/user'
import { getCurrentUser } from '@/api/auth'
import { appLogger } from '@/utils/logger'
import { ElMessage } from 'element-plus'
import { UserRole } from './api/types'

NProgress.configure({ showSpinner: false })

let loadingCurrentUser = false
let loadingPromise: Promise<void> | null = null

const ensureCurrentUser = async () => {
  const userStore = useUserStore()
  const token = getToken()
  if (!token) return
  if (userStore.isLoggedIn && userStore.userInfo?.id) return

  if (loadingCurrentUser && loadingPromise) {
    await loadingPromise
    return
  }

  loadingCurrentUser = true
  loadingPromise = (async () => {
    try {
      const res = await getCurrentUser()
      appLogger.debug('##getCurrentUser::', res)
      if (res?.code === 200 && res.data) {
        userStore.login(res.data as any)
      } else {
        await userStore.logout()
        removeToken()
      }
    } catch {
      await userStore.logout()
      removeToken()
    } finally {
      loadingCurrentUser = false
      loadingPromise = null
    }
  })()

  await loadingPromise
}

router.beforeEach(async (to) => {
  NProgress.start()

  if (to.path.startsWith('/admin')) {
    document.title = `${to.meta.title || '运维管理'} - GeoShowHub管理后台`
  } else {
    document.title = `${to.meta.title || 'GeoShowHub'} - WebGIS应用与项目展示平台`
  }

  await ensureCurrentUser()

  const userStore = useUserStore()
  const token = getToken()

  if (to.meta.requiresAuth || to.meta.requiresAdmin) {
    if (!token || !userStore.isLoggedIn) {
      const redirect = encodeURIComponent(to.fullPath || '/')
      return `/login?redirect=${redirect}`
    }
    if (to.meta.requiresAdmin && userStore.userRole !== UserRole.ADMIN) {
      ElMessage.warning('无权限访问')
      return '/'
    }
  }

  if (to.path === '/login' && token && userStore.isLoggedIn) {
    return '/'
  }

  return true
})

router.afterEach(() => {
  NProgress.done()
})
