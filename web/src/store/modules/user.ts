import { defineStore } from 'pinia'
import { useStorage } from '@vueuse/core'
import { removeToken } from '@/utils/auth'
import { ACTIVE_FARM_STORAGE_KEY } from '@/utils/farm-context'

/** 与后端 AuthMeVO、SysUser 展示字段一致 */
export interface UserInfo {
  id: string | number
  userAccount: string
  userName: string
  userRole: string
  status: string
  userAvatar?: string
  userProfile?: string | null
  createTime?: string
  updateTime?: string
}

// 存储键名常量
const IsLoggedInKey = 'User-IsLoggedIn'
const UserInfoKey = 'User-Info'

export const useUserStore = defineStore('user', () => {
  // 使用 useStorage 实现持久化
  const isLoggedIn = useStorage<boolean>(IsLoggedInKey, false)
  const userInfo = useStorage<UserInfo | null>(UserInfoKey, null)

  const userRole = useStorage<string>('User-Role', 'guest')

  // 登录
  const login = (info: UserInfo) => {
    isLoggedIn.value = true
    userInfo.value = info
    userRole.value = info.userRole || 'guest'
  }

  // 登出
  const logout = async () => {
    isLoggedIn.value = false
    userInfo.value = null
    userRole.value = 'guest'
    localStorage.removeItem(ACTIVE_FARM_STORAGE_KEY)
    removeToken();
  }

  return {
    isLoggedIn,
    userInfo,
    userRole,
    login,
    logout,
  }
})
