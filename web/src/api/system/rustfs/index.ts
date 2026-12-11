/*
 * @Author: Auto Generated
 * @Date: 2026-04-13
 * @Description: RustFS 对象存储 API（/rustfs）
 */

import request from '@/utils/request'
import { ResponseData } from '../../types'

export interface RustFsUploadResult {
  name: string
  type?: string
  etag?: string
}

export interface RustFsPresignedResult {
  url: string
  [key: string]: any
}

/**
 * 上传文件（multipart/form-data）
 * 独立覆盖 Content-Type，避免沿用全局 application/json 导致后端读不到 type/file
 */
export const uploadFileToRustFs = (
  file: File,
  fileType: string
): Promise<ResponseData<RustFsUploadResult>> => {
  if (!(file instanceof Blob)) {
    return Promise.reject(new Error('无效的上传文件'))
  }
  const type = String(fileType || '').trim()
  if (!type) {
    return Promise.reject(new Error('文件类型 type 不能为空'))
  }

  const formData = new FormData()
  formData.append('file', file)
  formData.append('type', type)

  return request({
    url: '/rustfs/upload',
    method: 'POST',
    data: formData,
    headers: {
      // false：删除默认 Content-Type，由浏览器为 FormData 自动设置 multipart boundary
      'Content-Type': false as unknown as string,
      // 跳过全局「防重复提交」对 FormData 的干扰
      repeatSubmit: false
    }
  })
}

/**
 * 获取对象预览/下载预签名 URL
 */
export const previewRustFsObject = (
  objectName: string,
  expireSeconds?: number
): Promise<ResponseData<RustFsPresignedResult>> => {
  return request({
    url: '/rustfs/preview',
    method: 'GET',
    params: { objectName, expireSeconds }
  })
}

/**
 * 删除对象
 */
export const deleteRustFsFile = (key: string): Promise<ResponseData<void>> => {
  return request({
    url: '/rustfs/delete',
    method: 'DELETE',
    params: { key }
  })
}

export enum RustFsFileType {
  AVATAR = 'AVATAR',
  IMAGE = 'IMAGE',
  PDF = 'PDF',
  MARKDOWN = 'MARKDOWN'
}

/** 批量预签名 GET URL，返回 objectName → url */
export const previewRustFsObjectBatch = (
  objectNameList: string[],
  expireSeconds?: number
): Promise<ResponseData<Record<string, string>>> => {
  return request({
    url: '/rustfs/preview/batch',
    method: 'POST',
    params: expireSeconds != null ? { expireSeconds } : undefined,
    data: objectNameList
  })
}

/** 兼容 demo 知识库页命名 */
export const deleteOssFile = deleteRustFsFile
export const uploadImageToOss = (file: File, type: RustFsFileType = RustFsFileType.IMAGE) =>
  uploadFileToRustFs(file, type)
export const getOssPresignedUrl = previewRustFsObject
export const getOssBatchPresignedUrls = previewRustFsObjectBatch
