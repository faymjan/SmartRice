/**
 * 处方任务 API 桶：业务主路径见 busi-api；本文件仅保留运维归档 admin 与 re-export。
 * 旧 `/business/prescription-task/**` CRUD/产物接口已删除（后端 Controller 已移除）。
 */
import request from '@/utils/request'
import type {
  PrescriptionArchiveQuery,
  PrescriptionArchiveSummary,
  PrescriptionArchiveTask
} from './types'
import type { ResponseData } from '../../types'

export * from './busi-api'
export { assertBusiEventsContract } from './busi-events-contract'

// ---------- 归档管理（运维，读/写 archive_manifest） ----------

export const getPrescriptionArchivePage = (
  params?: PrescriptionArchiveQuery
): Promise<ResponseData<{ rows?: PrescriptionArchiveTask[]; total?: number }>> => {
  return request({
    url: '/admin/prescription-archive/page',
    method: 'GET',
    params,
    timeout: 1000 * 30
  })
}

export const retryPrescriptionArchive = (id: number | string): Promise<ResponseData<PrescriptionArchiveTask>> => {
  return request({
    url: `/admin/prescription-archive/${id}/retry`,
    method: 'POST',
    timeout: 1000 * 30
  })
}

export const cancelPrescriptionArchive = (id: number | string): Promise<ResponseData<null>> => {
  return request({
    url: `/admin/prescription-archive/${id}/cancel`,
    method: 'POST',
    timeout: 1000 * 30
  })
}

export const getPrescriptionArchiveSummary = (
  taskId: number | string
): Promise<ResponseData<PrescriptionArchiveSummary>> => {
  return request({
    url: `/admin/prescription-archive/task/${taskId}/summary`,
    method: 'GET',
    timeout: 1000 * 30
  })
}
