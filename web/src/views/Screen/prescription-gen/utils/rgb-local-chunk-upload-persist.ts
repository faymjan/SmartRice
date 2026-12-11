import { getBusiPrescriptionChunkUploadStatus } from '@/api/business/prescription-task/busi-api'

const STORAGE_PREFIX = 'prescription-rgb-chunk:v1:'
const MAX_AGE_MS = 24 * 60 * 60 * 1000

export interface RgbChunkPersistState {
  taskId: string
  uploadSessionId: string
  fileRole?: string
  fileName: string
  fileSize: number
  fileLastModified: number
  partCount: number
  partSize: number
  completedChunkNumbers: number[]
  updatedAt: number
}

export interface RgbChunkPendingResume {
  taskId: string
  fileName: string
  fileSize: number
  completedCount: number
  partCount: number
  percent: number
}

export function buildFileFingerprint(file: File): string {
  return `${file.name}::${file.size}::${file.lastModified}`
}

export function fileMatchesPersist(file: File, state: RgbChunkPersistState): boolean {
  if (state.fileName !== file.name || state.fileSize !== file.size) {
    return false
  }
  // 从服务端 status 同步的记录无 lastModified，仅按 name+size 匹配
  if (!state.fileLastModified) {
    return true
  }
  return state.fileLastModified === file.lastModified
}

function storageKey(taskId: string, fileRole = 'image'): string {
  if (!fileRole || fileRole === 'image') {
    return `${STORAGE_PREFIX}${taskId}`
  }
  return `${STORAGE_PREFIX}${taskId}:${fileRole}`
}

export function loadRgbChunkPersist(taskId: string, fileRole = 'image'): RgbChunkPersistState | null {
  if (!taskId) return null
  try {
    const raw = localStorage.getItem(storageKey(taskId, fileRole))
    if (!raw) return null
    const state = JSON.parse(raw) as RgbChunkPersistState
    if (!state?.uploadSessionId || !state.partCount) return null
    if (Date.now() - (state.updatedAt || 0) > MAX_AGE_MS) {
      localStorage.removeItem(storageKey(taskId, fileRole))
      return null
    }
    return state
  } catch {
    return null
  }
}

export function saveRgbChunkPersist(state: RgbChunkPersistState): void {
  if (!state.taskId) return
  try {
    const role = state.fileRole || 'image'
    localStorage.setItem(
      storageKey(state.taskId, role),
      JSON.stringify({ ...state, fileRole: role, updatedAt: Date.now() })
    )
  } catch {
    // ignore quota errors
  }
}

export function clearRgbChunkPersist(taskId: string, fileRole = 'image'): void {
  if (!taskId) return
  try {
    localStorage.removeItem(storageKey(taskId, fileRole))
  } catch {
    // ignore
  }
}

export function toPendingResume(state: RgbChunkPersistState): RgbChunkPendingResume {
  const completedCount = state.completedChunkNumbers?.length || 0
  const percent =
    state.fileSize > 0
      ? Math.min(99, Math.round((calcUploadedBytes(state.fileSize, state.partSize, state.completedChunkNumbers) / state.fileSize) * 100))
      : 0
  return {
    taskId: state.taskId,
    fileName: state.fileName,
    fileSize: state.fileSize,
    completedCount,
    partCount: state.partCount,
    percent
  }
}

export function calcUploadedBytes(fileSize: number, partSize: number, completedChunkNumbers: number[]): number {
  return (completedChunkNumbers || []).reduce((sum, chunkIndex) => {
    const start = (chunkIndex - 1) * partSize
    const end = Math.min(start + partSize, fileSize)
    return sum + Math.max(0, end - start)
  }, 0)
}

/** 从服务端 status 拉取并合并本地持久化（本地盘分片为准） */
export async function refreshRgbChunkPersistFromServer(
  taskId: string,
  local?: RgbChunkPersistState | null,
  fileRole = 'image'
): Promise<RgbChunkPersistState | null> {
  if (!taskId) return null
  try {
    const res = await getBusiPrescriptionChunkUploadStatus(taskId, local?.uploadSessionId)
    const status = res.data
    if (!status) {
      return local || null
    }
    if (status.status === 'completed' || status.status === 'aborted') {
      clearRgbChunkPersist(taskId, fileRole)
      return null
    }
    const serverNumbers = status.uploadedChunkNumbers || []
    if (!local) {
      const fromServer: RgbChunkPersistState = {
        taskId,
        uploadSessionId: String(status.uploadSessionId),
        fileRole,
        fileName: status.originalName || 'image.tif',
        fileSize: status.fileSize || 0,
        fileLastModified: 0,
        partCount: status.partCount || 0,
        partSize: status.partSize || 16 * 1024 * 1024,
        completedChunkNumbers: serverNumbers,
        updatedAt: Date.now()
      }
      if (fromServer.uploadSessionId && fromServer.partCount) {
        saveRgbChunkPersist(fromServer)
      }
      return fromServer
    }
    const mergedNumbers = mergeChunkNumbers(local.completedChunkNumbers, serverNumbers)
    const merged: RgbChunkPersistState = {
      ...local,
      uploadSessionId: String(status.uploadSessionId || local.uploadSessionId),
      partCount: status.partCount || local.partCount,
      partSize: status.partSize || local.partSize,
      fileSize: status.fileSize || local.fileSize,
      fileName: status.originalName || local.fileName,
      completedChunkNumbers: mergedNumbers
    }
    saveRgbChunkPersist(merged)
    return merged
  } catch {
    return local || null
  }
}

function mergeChunkNumbers(local: number[] | undefined, server: number[] | undefined): number[] {
  const set = new Set<number>([...(local || []), ...(server || [])])
  return Array.from(set).sort((a, b) => a - b)
}
