import { buildBusiEventsAuthHeaders, buildBusiPrescriptionEventsUrl } from './busi-api'

/**
 * 新栈 SSE URL / 鉴权头契约（纯函数，便于单测）。
 */
export function assertBusiEventsContract(taskId: string) {
  const url = buildBusiPrescriptionEventsUrl(taskId)
  const headers = buildBusiEventsAuthHeaders()
  if (!url.includes('/business/busi/prescription-task/')) {
    throw new Error('events url prefix mismatch')
  }
  if (!url.endsWith(`/events`) && !url.includes('/events')) {
    throw new Error('events path missing')
  }
  if (!headers.Authorization?.startsWith('Bearer ')) {
    throw new Error('Authorization Bearer required')
  }
  return { url, headers }
}
