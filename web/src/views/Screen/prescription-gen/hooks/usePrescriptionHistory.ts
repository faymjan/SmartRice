import {
  deleteBusiPrescriptionTask,
  generateBusiPrescriptionTask,
  getBusiPrescriptionTaskById,
  getBusiPrescriptionTaskPage
} from '@/api/business/prescription-task/busi-api'
import { openBusiPrescriptionTaskEvents } from '@/api/business/prescription-task/progress-sse'
import type { PrescriptionTaskEventsSubscription } from '@/api/business/prescription-task/progress-sse'
import type { PrescriptionAlgorithmMode, PrescriptionTask } from '@/api/business/prescription-task/types'
import { screenMessageBoxConfirm } from '@/views/Screen/utils/screen-message-box'
import { BUSI_UAV_DEFER_MESSAGE, TASK_STATUS_MAP, isModeSupportedInP0 } from '../constants'
import { onBeforeUnmount, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import to from 'await-to-js'

type HistoryFilters = { taskName: string; algorithmMode: PrescriptionAlgorithmMode | '' }

const FALLBACK_POLL_INTERVAL_MS = 5000
const FALLBACK_POLL_MAX_DURATION_MS = 15 * 60 * 1000

/**
 * 历史列表 + 执行/删除 + 进度订阅（SSE；失败时降级低频轮询）。
 */

async function fetchTerminalTask(taskId: string, retries = 8): Promise<PrescriptionTask | null> {
  for (let i = 0; i < retries; i++) {
    const [err, res] = await to(getBusiPrescriptionTaskById(taskId))
    if (!err && res?.data) {
      const status = res.data.status
      if (status === 'success' || status === 'failed' || status === 'cancelled') return res.data
    }
    await new Promise((r) => setTimeout(r, 400))
  }
  const [err, res] = await to(getBusiPrescriptionTaskById(taskId))
  return !err && res?.data ? res.data : null
}

export function usePrescriptionHistory(options?: {
  onTaskProgress?: (task: PrescriptionTask) => void
  onTaskFinished?: (task: PrescriptionTask) => void
}) {
  const historyList = ref<PrescriptionTask[]>([])
  const historyLoading = ref(false)
  const pagination = reactive({ pageNum: 1, pageSize: 10, total: 0 })
  const historyFilters = reactive<HistoryFilters>({
    taskName: '',
    algorithmMode: ''
  })
  const analyzingTaskIds = ref<string[]>([])
  const taskSubs = new Map<string, PrescriptionTaskEventsSubscription>()
  const taskFallbackTimers = new Map<string, ReturnType<typeof setInterval>>()
  const taskFallbackStartedAt = new Map<string, number>()

  const buildHistoryQuery = () => ({
    pageNum: pagination.pageNum,
    pageSize: pagination.pageSize,
    taskName: historyFilters.taskName.trim() || undefined,
    algorithmMode: historyFilters.algorithmMode || undefined
  })

  const patchHistoryTaskItem = (task: Partial<PrescriptionTask>) => {
    const id = task.id
    if (!id) return
    const idText = String(id)
    const idx = historyList.value.findIndex((t) => String(t.id) === idText)
    if (idx >= 0) {
      const next = { ...historyList.value[idx], ...task, id: historyList.value[idx].id }
      // 终态时清掉本地「生成中」文案，避免 status 已 success 仍显示旧 statusLabel
      if (next.status === 'success' || next.status === 'failed' || next.status === 'cancelled') {
        next.statusLabel = TASK_STATUS_MAP[next.status]?.label || next.statusLabel
      }
      historyList.value[idx] = next
    }
  }

  const stopFallbackPoll = (taskId: string) => {
    const timer = taskFallbackTimers.get(taskId)
    if (timer) {
      clearInterval(timer)
      taskFallbackTimers.delete(taskId)
    }
    taskFallbackStartedAt.delete(taskId)
  }

  const stopTaskProgressPolling = (taskId: string) => {
    const sub = taskSubs.get(taskId)
    if (sub) {
      sub.close()
      taskSubs.delete(taskId)
    }
    stopFallbackPoll(taskId)
    analyzingTaskIds.value = analyzingTaskIds.value.filter((id) => id !== taskId)
  }

  const stopAllTaskProgressPolling = () => {
    ;[...taskSubs.keys(), ...taskFallbackTimers.keys()].forEach((id) => stopTaskProgressPolling(id))
  }

  const onTaskGenerateFinished = (data: PrescriptionTask) => {
    const id = data.id
    if (id) stopTaskProgressPolling(id)
    patchHistoryTaskItem(data)
    options?.onTaskFinished?.(data)
    if (data.status === 'success') {
      ElMessage.success(`任务「${data.taskName || ''}」处方生成完成，请点击历史列表「详情」查看结果`)
    } else if (data.status === 'failed') {
      ElMessage.error(data.errorMessage || '处方生成失败')
    }
  }

  const applyLiveProgress = (taskId: string, progress?: number | null, message?: string | null) => {
    const patch: Partial<PrescriptionTask> = {
      id: taskId,
      status: 'running',
      statusLabel: TASK_STATUS_MAP.running.label,
      progress: progress ?? undefined,
      progressMessage: message || undefined
    }
    patchHistoryTaskItem(patch)
    const merged = historyList.value.find((t) => t.id === taskId)
    if (merged) options?.onTaskProgress?.(merged)
  }

  const finalizeFromServer = async (taskId: string) => {
    const data = await fetchTerminalTask(taskId)
    if (data) {
      onTaskGenerateFinished(data)
      return
    }
    stopTaskProgressPolling(taskId)
  }

  const startFallbackPoll = (taskId: string) => {
    if (taskFallbackTimers.has(taskId)) return
    taskFallbackStartedAt.set(taskId, Date.now())
    const tick = async () => {
      const startedAt = taskFallbackStartedAt.get(taskId) || Date.now()
      if (Date.now() - startedAt >= FALLBACK_POLL_MAX_DURATION_MS) {
        stopFallbackPoll(taskId)
        ElMessage.warning('实时进度恢复超时，任务仍在后台运行；请稍后刷新历史列表')
        return
      }
      const [err, res] = await to(getBusiPrescriptionTaskById(taskId))
      if (err || !res?.data) return
      const data = res.data
      patchHistoryTaskItem(data)
      options?.onTaskProgress?.(data)
      if (data.status === 'success' || data.status === 'failed' || data.status === 'cancelled') {
        onTaskGenerateFinished(data)
      }
    }
    void tick()
    taskFallbackTimers.set(taskId, setInterval(tick, FALLBACK_POLL_INTERVAL_MS))
  }

  /** 对外仍用此名；内部改为 SSE，失败再降级 5s 轮询 */
  const startTaskProgressPolling = (taskId: string) => {
    if (taskSubs.has(taskId) || taskFallbackTimers.has(taskId)) return
    if (!analyzingTaskIds.value.includes(taskId)) {
      analyzingTaskIds.value = [...analyzingTaskIds.value, taskId]
    }

    const sub = openBusiPrescriptionTaskEvents(taskId, {
      onProgress: (ev) => {
        applyLiveProgress(taskId, ev.progress, ev.message)
      },
      onSucceeded: () => {
        const cur = taskSubs.get(taskId)
        if (cur) {
          cur.close()
          taskSubs.delete(taskId)
        }
        void finalizeFromServer(taskId)
      },
      onFailed: () => {
        const cur = taskSubs.get(taskId)
        if (cur) {
          cur.close()
          taskSubs.delete(taskId)
        }
        void finalizeFromServer(taskId)
      },
      onTransportError: () => {
        const existing = taskSubs.get(taskId)
        if (existing) {
          existing.close()
          taskSubs.delete(taskId)
        }
        // 先降级轮询，再立刻拉终态；finalize 成功会 stop 轮询
        startFallbackPoll(taskId)
        void finalizeFromServer(taskId)
      }
    })
    taskSubs.set(taskId, sub)
  }

  const fetchHistory = async () => {
    historyLoading.value = true
    const [err, res] = await to(getBusiPrescriptionTaskPage(buildHistoryQuery()))
    historyLoading.value = false
    if (err) return
    historyList.value = res?.rows || []
    pagination.total = Number(res?.total || 0)
    historyList.value.forEach((item) => {
      if (item.status === 'running' && item.id) {
        startTaskProgressPolling(item.id)
      }
    })
  }

  const refreshHistoryList = async () => {
    pagination.pageNum = 1
    await fetchHistory()
  }

  const executeHistoryTask = async (item: PrescriptionTask) => {
    if (!item.id) return
    if (!isModeSupportedInP0((item.algorithmMode || '') as PrescriptionAlgorithmMode)) {
      ElMessage.warning(BUSI_UAV_DEFER_MESSAGE)
      return
    }
    const id = item.id
    if (!['draft', 'scene_ready', 'failed', 'cancelled'].includes(item.status || '')) {
      ElMessage.warning('当前状态不可执行')
      return
    }
    const taskLabel = item.taskName?.trim() || id
    const [confirmErr] = await to(
      screenMessageBoxConfirm(`确认执行任务「${taskLabel}」并提交处方生成？`, '执行确认', { type: 'warning' })
    )
    if (confirmErr) return

    patchHistoryTaskItem({
      id,
      status: 'running',
      statusLabel: TASK_STATUS_MAP.running.label
    })

    const [err] = await to(generateBusiPrescriptionTask(id))
    if (err) {
      const [dErr, dRes] = await to(getBusiPrescriptionTaskById(id))
      if (!dErr && dRes?.data) patchHistoryTaskItem(dRes.data)
      return
    }
    ElMessage.success('处方生成任务已提交')
    startTaskProgressPolling(id)
  }

  const deleteHistoryTask = async (item: PrescriptionTask) => {
    if (!item.id) return null
    const [confirmErr] = await to(
      screenMessageBoxConfirm(`确认删除任务「${item.taskName}」？`, '删除确认', { type: 'warning' })
    )
    if (confirmErr) return null
    const id = item.id
    const [err] = await to(deleteBusiPrescriptionTask(id))
    if (err) return null
    ElMessage.success('删除成功')
    stopTaskProgressPolling(id)
    await fetchHistory()
    return id
  }

  onBeforeUnmount(() => {
    stopAllTaskProgressPolling()
  })

  return reactive({
    historyList,
    historyLoading,
    pagination,
    historyFilters,
    analyzingTaskIds,
    fetchHistory,
    refreshHistoryList,
    executeHistoryTask,
    deleteHistoryTask,
    startTaskProgressPolling,
    stopTaskProgressPolling,
    stopAllTaskProgressPolling,
    patchHistoryTaskItem
  })
}
