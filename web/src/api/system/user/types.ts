/*
 * @Author: Auto Generated
 * @Date: 2026-04-01
 * @Description: SysUser API Type Definitions
 */

import { ResponseData } from '../../types'

export interface SysUser {
  id?: number
  userAccount: string
  userPassword?: string
  userRole?: string
  status?: string
  userName?: string
  userAvatar?: string
  userProfile?: string
  name?: string
  gender?: string
  birthday?: string
  email?: string
  phoneNumber?: string
  address?: string
  remark?: string
  createTime?: string
  updateTime?: string
  [key: string]: any
}

export interface SysUserPageQueryParams {
  pageNum?: number
  pageSize?: number
  userAccount?: string
  userName?: string
  email?: string
  userRole?: string
  status?: string
  [key: string]: any
}

export interface SysUserQueryParams {
  userAccount?: string
  userName?: string
  email?: string
  userRole?: string
  status?: string
  [key: string]: any
}

export interface CreateSysUserParams {
  userAccount: string
  userPassword: string
  userRole?: string
  status?: string
  userName?: string
  email?: string
  phoneNumber?: string
  remark?: string
  [key: string]: any
}

export interface UpdateSysUserParams {
  id?: number
  userAccount?: string
  userPassword?: string
  userRole?: string
  status?: string
  userName?: string
  email?: string
  phoneNumber?: string
  remark?: string
  [key: string]: any
}

export interface SysUserDetailResponse extends ResponseData<SysUser> {}

export interface SysUserPageListResponse {
  code: number
  msg?: string
  rows: SysUser[]
  total: number
}

export interface SysUserListResponse extends ResponseData<SysUser[]> {}

export interface ChangeSysUserPasswordParams {
  encryptedNewPassword: string
  encryptedConfirmPassword: string
}
