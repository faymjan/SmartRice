import {
  abortBusiPrescriptionChunkUpload,
  completeBusiPrescriptionChunkUpload,
  getBusiPrescriptionChunkUploadStatus,
  initBusiPrescriptionChunkUpload,
  uploadBusiPrescriptionChunk
} from '@/api/business/prescription-task/busi-api'
import type { PrescriptionChunkCompleteResult } from '@/api/business/prescription-task/types'
import { RGB_CHUNK_DEFAULT_PART_SIZE } from '../constants'
import {
  calcUploadedBytes,
  clearRgbChunkPersist,
  fileMatchesPersist,
  loadRgbChunkPersist,
  refreshRgbChunkPersistFromServer,
  saveRgbChunkPersist,
  type RgbChunkPersistState
} from './rgb-local-chunk-upload-persist'

const UPLOAD_CONCURRENCY = 4
const CHUNK_POST_MAX_RETRIES = 2

export type RgbChunkUploadProgress = {
  percent: number
  message?: string
  resumed?: boolean
}

async function postChunkWithRetry(
  taskId: string,
  uploadSessionId: string,
  chunkIndex: number,
  chunk: Blob,
  onChunkProgress?: (percent: number) => void
): Promise<void> {
  let lastError: Error | null = null
  for (let attempt = 0; attempt <= CHUNK_POST_MAX_RETRIES; attempt += 1) {
    try {
      await uploadBusiPrescriptionChunk(taskId, {
        uploadSessionId,
        chunkIndex,
        file: chunk,
        onProgress: onChunkProgress
      })
      return
    } catch (error) {
      lastError = error instanceof Error ? error : new Error(String(error))
      if (attempt < CHUNK_POST_MAX_RETRIES) {
        await sleep(400 * (attempt + 1))
      }
    }
  }
  throw lastError || new Error('分片上传失败')
}

async function runConcurrent<T>(items: T[], concurrency: number, worker: (item: T) => Promise<void>): Promise<void> {
  const queue = [...items]
  const workerCount = Math.max(1, Math.min(concurrency, queue.length))
  await Promise.all(
    Array.from({ length: workerCount }, async () => {
      while (queue.length) {
        const item = queue.shift()
        if (item === undefined) return
        await worker(item)
      }
    })
  )
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function isSessionExpiredError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error)
  return /404|不存在|已过期|已结束|会话/.test(message)
}

async function initPersistState(taskId: string, file: File, fileRole = 'image'): Promise<RgbChunkPersistState> {
  const initRes = await initBusiPrescriptionChunkUpload(taskId, {
    originalName: file.name,
    fileSize: file.size,
    contentType: file.type || 'image/tiff',
    partSize: RGB_CHUNK_DEFAULT_PART_SIZE,
    fileRole
  })
  const init = initRes.data
  if (!init?.uploadSessionId || !init.partCount) {
    throw new Error(initRes.msg || '初始化分片上传失败')
  }

  const state: RgbChunkPersistState = {
    taskId,
    uploadSessionId: String(init.uploadSessionId),
    fileRole,
    fileName: file.name,
    fileSize: file.size,
    fileLastModified: file.lastModified,
    partCount: init.partCount,
    partSize: init.partSize || RGB_CHUNK_DEFAULT_PART_SIZE,
    completedChunkNumbers: [],
    updatedAt: Date.now()
  }
  saveRgbChunkPersist(state)
  return state
}

function resolvePersistState(taskId: string, file: File, fileRole = 'image'): RgbChunkPersistState | null {
  const cached = loadRgbChunkPersist(taskId, fileRole)
  if (!cached || !fileMatchesPersist(file, cached)) {
    return null
  }
  if (!cached.uploadSessionId || cached.completedChunkNumbers.length > cached.partCount) {
    return null
  }
  return cached
}

export async function uploadRgbImageChunks(
  taskId: string,
  file: File,
  options?: {
    fileRole?: string
    onProgress?: (progress: RgbChunkUploadProgress) => void
  }
): Promise<PrescriptionChunkCompleteResult> {
  const onProgress = options?.onProgress
  const fileRole = options?.fileRole || 'image'

  let persist: RgbChunkPersistState | null = null
  let resumed = false

  const cached = resolvePersistState(taskId, file, fileRole)
  if (cached) {
    persist = (await refreshRgbChunkPersistFromServer(taskId, cached, fileRole)) || cached
    resumed = true
  } else {
    persist = await refreshRgbChunkPersistFromServer(taskId, null, fileRole)
    if (persist && fileMatchesPersist(file, persist)) {
      resumed = true
    } else {
      persist = null
    }
  }

  if (!persist) {
    clearRgbChunkPersist(taskId, fileRole)
    onProgress?.({ percent: 0, message: '初始化分片上传…' })
    persist = await initPersistState(taskId, file, fileRole)
  } else if (resumed) {
    onProgress?.({
      percent:
        file.size > 0
          ? Math.min(
              99,
              Math.round((calcUploadedBytes(file.size, persist.partSize, persist.completedChunkNumbers) / file.size) * 100)
            )
          : 0,
      message: `续传分片 ${persist.completedChunkNumbers.length}/${persist.partCount}`,
      resumed: true
    })
  }

  const uploadSessionId = persist.uploadSessionId
  const partSize = persist.partSize
  const partCount = persist.partCount
  const completedSet = new Set<number>(persist.completedChunkNumbers)

  const persistProgress = () => {
    persist!.completedChunkNumbers = Array.from(completedSet).sort((a, b) => a - b)
    saveRgbChunkPersist(persist!)
  }

  const reportProgress = (message?: string) => {
    const uploadedBytes = calcUploadedBytes(file.size, partSize, Array.from(completedSet))
    const percent = file.size > 0 ? Math.min(99, Math.round((uploadedBytes / file.size) * 100)) : 0
    onProgress?.({
      percent,
      message: message || `上传分片 ${completedSet.size}/${partCount}`,
      resumed
    })
  }

  const uploadOne = async (chunkIndex: number) => {
    if (completedSet.has(chunkIndex)) return
    const start = (chunkIndex - 1) * partSize
    const end = Math.min(start + partSize, file.size)
    const chunk = file.slice(start, end)

    try {
      await postChunkWithRetry(taskId, uploadSessionId, chunkIndex, chunk)
    } catch (error) {
      if (isSessionExpiredError(error)) {
        throw new Error('上传会话已过期，请重新保存以从头开始上传')
      }
      throw error
    }
    completedSet.add(chunkIndex)
    persistProgress()
    reportProgress()
  }

  try {
    const pendingChunks: number[] = []
    for (let chunkIndex = 1; chunkIndex <= partCount; chunkIndex += 1) {
      if (!completedSet.has(chunkIndex)) {
        pendingChunks.push(chunkIndex)
      }
    }
    await runConcurrent(pendingChunks, UPLOAD_CONCURRENCY, uploadOne)

    onProgress?.({ percent: 99, message: '合并分片…', resumed })

    const completeRes = await completeBusiPrescriptionChunkUpload(taskId, uploadSessionId)
    if (!completeRes.data?.fileId) {
      throw new Error(completeRes.msg || '完成分片上传失败')
    }

    clearRgbChunkPersist(taskId, fileRole)
    onProgress?.({ percent: 100, message: resumed ? '续传完成' : '上传完成', resumed })
    return completeRes.data
  } catch (error) {
    persistProgress()
    throw error
  }
}

export async function abortRgbImageChunks(taskId: string, uploadSessionId: string): Promise<void> {
  try {
    await abortBusiPrescriptionChunkUpload(taskId, uploadSessionId)
  } finally {
    clearRgbChunkPersist(taskId)
  }
}

export async function fetchRgbChunkUploadStatus(taskId: string, uploadSessionId?: string) {
  return getBusiPrescriptionChunkUploadStatus(taskId, uploadSessionId)
}
