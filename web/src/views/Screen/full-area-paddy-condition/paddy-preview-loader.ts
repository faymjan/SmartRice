import request from '@/utils/request'

export const MAX_PREFETCH_ASSETS = 2

export type DecodedPaddyPreview = {
  sourceUrl: string
  objectUrl: string
  image: HTMLImageElement
}

let cancelScheduledPrefetch: (() => void) | null = null
const prefetchControllers = new Set<AbortController>()

const connectionIsConstrained = () => {
  const connection = (navigator as Navigator & {
    connection?: { saveData?: boolean; effectiveType?: string }
  }).connection
  return Boolean(connection?.saveData || connection?.effectiveType === 'slow-2g' || connection?.effectiveType === '2g')
}

export const fetchPaddyAssetBlob = async (url: string, signal?: AbortSignal) => {
  const blob = await request.get<unknown, Blob>(url, {
    // Override the normal /api base while preserving the shared auth interceptors.
    baseURL: '/',
    responseType: 'blob',
    signal,
    headers: {
      skipFarmContext: true
    }
  })
  const contentType = blob.type.split(';', 1)[0]?.trim().toLowerCase()
  if (contentType !== 'image/jpeg') throw new Error(`Unexpected paddy asset content type: ${contentType || 'missing'}`)
  return blob
}

export const loadDecodedPaddyPreview = async (url: string, signal?: AbortSignal) => {
  const blob = await fetchPaddyAssetBlob(url, signal)
  signal?.throwIfAborted()
  const objectUrl = URL.createObjectURL(blob)
  const image = new Image()
  image.decoding = 'async'
  image.src = objectUrl
  try {
    await image.decode()
    signal?.throwIfAborted()
    return { sourceUrl: url, objectUrl, image }
  } catch (error) {
    URL.revokeObjectURL(objectUrl)
    throw error
  }
}

export const schedulePaddyPreviewPrefetch = (urls: string[]) => {
  cancelScheduledPrefetch?.()
  cancelScheduledPrefetch = null
  if (connectionIsConstrained()) return

  const candidates = [...new Set(urls)]
    .filter(Boolean)
    .slice(0, MAX_PREFETCH_ASSETS)
  if (candidates.length === 0) return

  const run = () => {
    cancelScheduledPrefetch = null
    for (const url of candidates) {
      const controller = new AbortController()
      prefetchControllers.add(controller)
      void fetchPaddyAssetBlob(url, controller.signal)
        .finally(() => prefetchControllers.delete(controller))
        .catch(() => undefined)
    }
  }
  if ('requestIdleCallback' in window) {
    const idleId = window.requestIdleCallback(run, { timeout: 1500 })
    cancelScheduledPrefetch = () => window.cancelIdleCallback(idleId)
  } else {
    const timeoutId = globalThis.setTimeout(run, 250)
    cancelScheduledPrefetch = () => globalThis.clearTimeout(timeoutId)
  }
}

export const cancelPaddyPreviewPrefetch = () => {
  cancelScheduledPrefetch?.()
  cancelScheduledPrefetch = null
  for (const controller of prefetchControllers) controller.abort()
  prefetchControllers.clear()
}

export const downloadPaddyOriginal = async (url: string, filename: string) => {
  const blob = await fetchPaddyAssetBlob(url)
  const objectUrl = URL.createObjectURL(blob)
  try {
    const link = document.createElement('a')
    link.href = objectUrl
    link.download = filename
    link.click()
  } finally {
    globalThis.setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
  }
}
