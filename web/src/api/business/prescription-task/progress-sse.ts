import { fetchEventSource } from '@microsoft/fetch-event-source'
import { getToken } from '@/utils/auth'
import { getStoredActiveFarmId } from '@/utils/farm-context'
import type { AlgorithmProgressEvent } from './types'
import { markPrescriptionSseClosed, markPrescriptionSseOpen } from './sse-link-status'

export type PrescriptionTaskEventsHandlers = {
  onProgress?: (event: AlgorithmProgressEvent) => void
  onSucceeded?: (event: AlgorithmProgressEvent) => void
  onFailed?: (event: AlgorithmProgressEvent) => void
  /** SSE 不可用时回调；调用方可自行降级轮询 */
  onTransportError?: () => void
}

export type PrescriptionTaskEventsSubscription = {
  close: () => void
}

/** 抛出后 fetch-event-source 停止自动重试 */
class FatalSseError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'FatalSseError'
  }
}

const BUSI_EVENTS_BASE = '/business/busi/prescription-task'

function buildEventsUrl(taskId: string, apiBasePath?: string): string {
  const base = (import.meta.env.VITE_BASE_API || '/api').replace(/\/$/, '')
  const path = (apiBasePath || BUSI_EVENTS_BASE).replace(/\/$/, '')
  return `${base}${path}/${encodeURIComponent(taskId)}/events`
}

function parseEventData(raw: string): AlgorithmProgressEvent | null {
  try {
    return JSON.parse(raw) as AlgorithmProgressEvent
  } catch {
    return null
  }
}

/**
 * 订阅处方任务算法进度 SSE（Java → 前端）。
 * 使用 @microsoft/fetch-event-source，Bearer 鉴权与 axios 一致。
 */
export function openPrescriptionTaskEvents(
  taskId: string,
  handlers: PrescriptionTaskEventsHandlers,
  options?: { apiBasePath?: string }
): PrescriptionTaskEventsSubscription {
  const id = String(taskId)
  let closed = false
  let transportFailed = false
  let linkOpen = false
  let terminalReceived = false
  const abort = new AbortController()
  let retryCount = 0
  const maxRetry = 5
  const apiBasePath = options?.apiBasePath
  const activeFarmId = getStoredActiveFarmId()

  const releaseLink = () => {
    if (!linkOpen) return
    linkOpen = false
    markPrescriptionSseClosed(id)
  }

  const dispatch = (name: string, raw: string) => {
    if (closed) return
    const data = parseEventData(raw)
    if (!data) return
    // 兼容 envelope：Python/Java 可能用 event 或 action
    const eventName = (data.event || data.action || name || '').toLowerCase()
    if (eventName === 'progress') {
      handlers.onProgress?.(data)
      return
    }
    if (eventName === 'connected') return
    if (eventName === 'heartbeat') return
    if (eventName === 'succeeded') {
      terminalReceived = true
      handlers.onSucceeded?.(data)
      return
    }
    if (eventName === 'failed' || eventName === 'cancelled') {
      terminalReceived = true
      handlers.onFailed?.(data)
    }
  }

  const failTransport = () => {
    if (closed || transportFailed) return
    transportFailed = true
    releaseLink()
    handlers.onTransportError?.()
  }

  void fetchEventSource(buildEventsUrl(id, apiBasePath), {
    method: 'GET',
    headers: {
      Accept: 'text/event-stream',
      Authorization: `Bearer ${getToken() || ''}`,
      ...(activeFarmId ? { 'X-Farm-Id': activeFarmId } : {})
    },
    signal: abort.signal,
    openWhenHidden: true,
    async onopen(response) {
      if (response.ok && response.headers.get('content-type')?.includes('text/event-stream')) {
        retryCount = 0
        if (!closed && !linkOpen) {
          linkOpen = true
          markPrescriptionSseOpen(id)
        }
        return
      }
      if (response.status >= 400 && response.status < 500 && response.status !== 429) {
        throw new FatalSseError(`SSE open failed: HTTP ${response.status}`)
      }
      throw new Error(`SSE open failed: HTTP ${response.status}`)
    },
    onmessage(msg) {
      if (closed || !msg.data) return
      dispatch(msg.event || 'message', msg.data)
    },
    onclose() {
      releaseLink()
      if (terminalReceived) return
      // 服务端静默关流时库未必走 onerror；未主动 close 则按传输失败降级拉终态
      if (!closed) {
        failTransport()
      }
    },
    onerror(err) {
      if (closed) throw new FatalSseError('closed')
      if (terminalReceived) throw new FatalSseError('terminal received')
      releaseLink()
      if (err instanceof FatalSseError) {
        failTransport()
        throw err
      }
      retryCount += 1
      if (retryCount > maxRetry) {
        failTransport()
        throw new FatalSseError('SSE retry exhausted')
      }
      return Math.min(1000 * 2 ** (retryCount - 1), 8000)
    }
  }).catch(() => {
    if (!closed && !terminalReceived) failTransport()
  })

  return {
    close: () => {
      closed = true
      releaseLink()
      abort.abort()
    }
  }
}

/** 新栈 busi SSE（默认前缀已是 busi） */
export function openBusiPrescriptionTaskEvents(
  taskId: string,
  handlers: PrescriptionTaskEventsHandlers
): PrescriptionTaskEventsSubscription {
  return openPrescriptionTaskEvents(taskId, handlers)
}
