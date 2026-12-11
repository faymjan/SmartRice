import request from "@/utils/request"
import { ResponseData } from "../types"
import {
  AuthChangePasswordBody,
  CurrentUserInfo,
  LogoutRes,
  UserLoginData,
  UserLoginRes
} from "./types"

/**
 * 用户登录
 */
export const postUserLogin = (_data: UserLoginData): Promise<ResponseData<UserLoginRes>> => {
    return request.post("/auth/login", _data, {
        headers: {
            isToken: false
        }
    });
}

/**
 * 获取当前登录用户信息
 */
export const getCurrentUser = (): Promise<ResponseData<CurrentUserInfo>> => {
    return request.get('/auth/me')
}

/**
 * 退出登录
 */
export const postUserLogout = (): Promise<ResponseData<LogoutRes>> => {
    return request.post('/auth/logout')
}

/**
 * 当前登录用户修改密码（RSA 密文，对齐后端 POST /auth/change-password）
 */
export const postAuthChangePassword = (
  data: AuthChangePasswordBody
): Promise<ResponseData<void>> => {
  return request.post('/auth/change-password', data)
}