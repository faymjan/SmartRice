/*
 * @Author: Auto Generated
 * @Date: 2026-04-13
 * @Description: 系统用户 API
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'
import type {
  SysUser,
  SysUserPageQueryParams,
  SysUserPageListResponse,
  SysUserQueryParams,
  SysUserDetailResponse,
  SysUserListResponse,
  CreateSysUserParams,
  UpdateSysUserParams,
  ChangeSysUserPasswordParams
} from './types'

export const getSysUserPageList = (
  params?: SysUserPageQueryParams
): Promise<SysUserPageListResponse> => {
  return request({
    url: '/sys-user/page',
    method: 'GET',
    params
  })
}

/**
 * 按 id 查询用户详情（GET /sys-user/{id}）
 */
export const getSysUserById = (id: number): Promise<SysUserDetailResponse> => {
  return request({
    url: `/sys-user/${id}`,
    method: 'GET'
  })
}

/**
 * 条件查询用户列表，不分页（GET /sys-user/list）
 */
export const getSysUserList = (params?: SysUserQueryParams): Promise<SysUserListResponse> => {
  return request({
    url: '/sys-user/list',
    method: 'GET',
    params
  })
}

export const createSysUser = (
  data: CreateSysUserParams
): Promise<ResponseData<SysUser>> => {
  return request({
    url: '/sys-user',
    method: 'POST',
    data
  })
}

export const updateSysUser = (
  id: number,
  data: Omit<UpdateSysUserParams, 'id'>
): Promise<ResponseData<SysUser>> => {
  return request({
    url: '/sys-user',
    method: 'PUT',
    data: { id, ...data }
  })
}

export const deleteSysUser = (id: number): Promise<ResponseData<any>> => {
  return request({
    url: `/sys-user/${id}`,
    method: 'DELETE'
  })
}

export const changeSysUserPassword = (
  userId: string | number,
  data: ChangeSysUserPasswordParams
): Promise<ResponseData<any>> => {
  return request({
    url: `/sys-user/${userId}/change-password`,
    method: 'POST',
    data
  })
}
