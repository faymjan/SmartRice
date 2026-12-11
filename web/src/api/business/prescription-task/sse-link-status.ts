import { computed, ref } from 'vue'

/**
 * 大屏头部 SSE 链路指示：任一任务进度通道 open 即为 online。
 */
const openTaskIds = new Set<string>()
const openCount = ref(0)

function syncCount() {
  openCount.value = openTaskIds.size
}

export function markPrescriptionSseOpen(taskId: string) {
  const id = String(taskId || '').trim()
  if (!id) return
  openTaskIds.add(id)
  syncCount()
}

export function markPrescriptionSseClosed(taskId: string) {
  const id = String(taskId || '').trim()
  if (!id) return
  if (openTaskIds.delete(id)) syncCount()
}

/** idle = 无通道；online = 已建立至少一条 */
export type PrescriptionSseLinkState = 'idle' | 'online'

export const prescriptionSseLinkState = computed<PrescriptionSseLinkState>(() =>
  openCount.value > 0 ? 'online' : 'idle'
)

export const prescriptionSseOpenCount = openCount
