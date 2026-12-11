/**
 * 用户登录数据类型
 */
export interface UserLoginData {
  /**
   * 账号（用户名）
   */
  userAccount: string

  /**
   * RSA 加密后的密码密文
   */
  encryptedPassword: string
}

/**
 * 登录返回数据
 */
export interface UserLoginRes {
  tokenName: string
  tokenValue: string
  userId: string | number
  role: string
}

/**
 * 当前登录用户信息（对齐后端 AuthMeVO：GET /auth/me）
 */
export interface CurrentUserInfo {
  id: string | number
  userAccount: string
  userRole: string
  status: string
  userName: string
  userAvatar?: string
  userProfile?: string
  createTime?: string
  updateTime?: string
}

/**
 * 当前用户修改登录密码（对齐后端 ChangePasswordBO：POST /auth/change-password）
 */
export interface AuthChangePasswordBody {
  encryptedNewPassword: string
  encryptedConfirmPassword: string
}

/**
 * 用户退出登录返回类型
 */
export interface LogoutRes{
  // 当前前端未使用退出登录接口返回体字段
}