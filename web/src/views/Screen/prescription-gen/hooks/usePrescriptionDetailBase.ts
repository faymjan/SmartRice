import { onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import to from 'await-to-js'
import { Rectangle } from 'cesium'
import {
  downloadBusiPrescriptionPdf,
  downloadBusiPrescriptionTif,
  downloadBusiPrescriptionZip,
  getBusiPrescriptionInputPreview,
  getBusiPrescriptionTaskById,
  getBusiPrescriptionTifPresignUrl,
  getBusiPrescriptionZipPresignUrl
} from '@/api/business/prescription-task/busi-api'
import { openBusiPrescriptionTaskEvents } from '@/api/business/prescription-task/progress-sse'
import type { PrescriptionInputPreview, PrescriptionTask } from '@/api/business/prescription-task/types'
import type { PrescriptionTaskEventsSubscription } from '@/api/business/prescription-task/progress-sse'
import EventBus, { EventType } from '@/utils/event-bus'
import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer'
import { extractWmsBounds } from '../utils/wms.util'

const FALLBACK_POLL_INTERVAL_MS = 5000
const FALLBACK_POLL_MAX_DURATION_MS = 15 * 60 * 1000

export type PrescriptionDetailHookApi = {
  visible: boolean
  task: PrescriptionTask | null
  taskId: string | null
  overlayLayerVisible: boolean
  downloading: boolean
  reportLoading: boolean
  generateState: {
    running: boolean
    progress: number
    message: string
  }
  /** 输入影像预览（RGB：元数据 + COG 转换状态 + Range 下载 URL） */
  inputPreview: PrescriptionInputPreview | null
  inputTileVisible: boolean
  inputExtentVisible: boolean
  open: (taskId: string) => Promise<void>
  close: () => void
  handleDownloadZip: () => Promise<void>
  handleDownloadTif: () => Promise<void>
  handleDownloadPdf: () => Promise<void>
  handleOpenPdf: () => Promise<void>
  handleLocate: () => void
  handleLocateInput: () => void
  applyProgress: (data: PrescriptionTask) => void
  setMapLayerVisible: (layerKind: string, visible: boolean) => void
  setInputTileVisible: (visible: boolean) => void
  setInputExtentVisible: (visible: boolean) => void
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

async function triggerPresignedDownload(url: string, filename: string): Promise<boolean> {
  try {
    const response = await fetch(url)
    if (!response.ok) return false
    const blob = await response.blob()
    if (!blob.size || blob.type.includes('application/json') || blob.type.includes('text/html')) return false
    downloadBlob(blob, filename)
    return true
  } catch {
    return false
  }
}

async function downloadWithPresignFallback(
  filename: string,
  fetchBlob: () => Promise<Blob>,
  fetchPresign: () => Promise<{ data?: { url?: string } }>,
  options?: { preferBlob?: boolean; skipPresign?: boolean }
): Promise<boolean> {
  const tryBlob = async (): Promise<boolean> => {
    const [err, blob] = await to(fetchBlob())
    if (err || !blob) return false
    // 业务错误有时仍以 JSON blob 返回，避免存成假 zip
    if (blob.type && blob.type.includes('application/json')) return false
    if (blob.size < 64) {
      // 过小可能是错误体；再读前缀判断
      try {
        const head = await blob.slice(0, 32).text()
        if (head.trimStart().startsWith('{') || head.includes('"code"')) return false
      } catch {
        /* ignore */
      }
    }
    downloadBlob(blob, filename)
    return true
  }

  // ZIP：优先预签名（算法异步上传 MinIO）；失败再回退 blob
  if (options?.preferBlob) {
    if (await tryBlob()) return true
  }

  const [presignErr, presignRes] = await to(fetchPresign())
  const url = (presignRes as { data?: { url?: string } } | undefined)?.data?.url
  if (!presignErr && url) {
    if (await triggerPresignedDownload(url, filename)) return true
  }

  if (!options?.preferBlob) {
    return tryBlob()
  }
  return false
}

export type CreateDetailHookOptions = {
  onRequestCloseOthers?: () => void
  enableMapLayer?: boolean
  enableDownloads?: boolean
}

/** 详情 hook 基建（非业务域入口；RGB/卫星/UAV 各自文件调用） */
export function createPrescriptionDetailHook(options: CreateDetailHookOptions): PrescriptionDetailHookApi {
  const { getScreenViewer } = useScreenCesiumViewer()
  const visible = ref(false)
  const task = ref<PrescriptionTask | null>(null)
  const taskId = ref<string | null>(null)
  const overlayLayerVisible = ref(true)
  const downloading = ref(false)
  const reportLoading = ref(false)
  const inputPreview = ref<PrescriptionInputPreview | null>(null)
  const inputTileVisible = ref(true)
  const inputExtentVisible = ref(true)
  const generateState = reactive({
    running: false,
    progress: 0,
    message: ''
  })
  let progressSub: PrescriptionTaskEventsSubscription | null = null
  let progressFallbackTimer: ReturnType<typeof setInterval> | null = null
  let progressFallbackStartedAt = 0

  const loadInputPreview = async (id: string) => {
    const [err, res] = await to(getBusiPrescriptionInputPreview(id))
    if (taskId.value !== id || !visible.value) return
    if (err || !res?.data) {
      inputPreview.value = null
      return
    }
    inputPreview.value = res.data
    const preview = res.data
    const bounds = preview.cogMeta?.bbox
    // COG 转换完成才加载瓦片图层（Range 直读）；转换中/失败仅展示状态
    if (preview.cogStatus === 'success' && preview.cogUrl && bounds && bounds.length >= 4) {
      // cogUrl 为后端相对路径，需拼前端 API 前缀（/api），与 request.ts 一致，走 Vite/nginx 代理
      const base = import.meta.env.VITE_BASE_API || '/api'
      const cogUrl = preview.cogUrl.startsWith('/') ? `${base}${preview.cogUrl}` : preview.cogUrl
      EventBus.emit(EventType.PRESCRIPTION_INPUT_TILE_LOAD, {
        taskId: id,
        algorithmMode: task.value?.algorithmMode,
        tileUrl: cogUrl,
        bounds,
        visible: inputTileVisible.value
      })
    } else {
      EventBus.emit(EventType.PRESCRIPTION_INPUT_LAYER_REMOVE)
    }
  }

  const setInputTileVisible = (visible: boolean) => {
    inputTileVisible.value = visible
    EventBus.emit(EventType.PRESCRIPTION_INPUT_TILE_VISIBLE, { visible })
  }

  const setInputExtentVisible = (visible: boolean) => {
    inputExtentVisible.value = visible
    EventBus.emit(EventType.PRESCRIPTION_INPUT_EXTENT_VISIBLE, { visible })
  }

  const clearInputPreview = () => {
    inputPreview.value = null
    inputTileVisible.value = true
    inputExtentVisible.value = true
    EventBus.emit(EventType.PRESCRIPTION_INPUT_LAYER_REMOVE)
  }

  const clearPrescriptionMapLayer = () => {
    EventBus.emit(EventType.PRESCRIPTION_MAP_LAYER_REMOVE)
  }

  const clearMapOverlay = () => {
    EventBus.emit(EventType.PRESCRIPTION_AOI_SELECT_CLEAR)
    EventBus.emit(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, { fieldIds: [] })
  }

  const stopProgress = () => {
    if (progressSub) {
      progressSub.close()
      progressSub = null
    }
    if (progressFallbackTimer) {
      clearInterval(progressFallbackTimer)
      progressFallbackTimer = null
    }
    progressFallbackStartedAt = 0
    generateState.running = false
  }

  const applyProgress = (data: PrescriptionTask) => {
    if (!data.id || data.id !== taskId.value) return
    task.value = { ...(task.value || {}), ...data }
    generateState.progress = data.progress ?? (data.status === 'success' ? 100 : generateState.progress)
    generateState.message = data.progressMessage || data.errorMessage || ''
    generateState.running = data.status === 'running'
    if (data.status === 'success' && options.enableMapLayer !== false && data.id) {
      overlayLayerVisible.value = true
      EventBus.emit(EventType.PRESCRIPTION_MAP_LAYER_LOAD, { taskId: data.id })
    }
  }

  const fetchTerminalTask = async (id: string, retries = 8): Promise<PrescriptionTask | null> => {
    for (let i = 0; i < retries; i++) {
      const [err, res] = await to(getBusiPrescriptionTaskById(id))
      if (!err && res?.data) {
        const status = res.data.status
        if (status === 'success' || status === 'failed' || status === 'cancelled') return res.data
      }
      await new Promise((r) => setTimeout(r, 400))
    }
    const [err, res] = await to(getBusiPrescriptionTaskById(id))
    return !err && res?.data ? res.data : null
  }

  const startFallbackProgressPoll = (id: string) => {
    if (progressFallbackTimer) return
    progressFallbackStartedAt = Date.now()
    const tick = async () => {
      if (Date.now() - progressFallbackStartedAt >= FALLBACK_POLL_MAX_DURATION_MS) {
        stopProgress()
        ElMessage.warning('实时进度恢复超时，任务仍在后台运行；请稍后重新打开详情')
        return
      }
      const [err, res] = await to(getBusiPrescriptionTaskById(id))
      if (err || !res?.data) return
      applyProgress(res.data)
      if (res.data.status === 'success' || res.data.status === 'failed' || res.data.status === 'cancelled') {
        stopProgress()
        if (res.data.status === 'failed') {
          ElMessage.error(res.data.errorMessage || '处方生成失败')
        }
      }
    }
    void tick()
    progressFallbackTimer = setInterval(tick, FALLBACK_POLL_INTERVAL_MS)
  }

  const startProgressIfRunning = (id: string) => {
    stopProgress()
    generateState.running = true
    generateState.progress = 0
    generateState.message = '处方生成任务处理中…'
    progressSub = openBusiPrescriptionTaskEvents(id, {
      onProgress: (ev) => {
        if (id !== taskId.value) return
        if (typeof ev.progress === 'number') generateState.progress = ev.progress
        if (ev.message) generateState.message = ev.message
        generateState.running = true
        if (task.value) {
          task.value = {
            ...task.value,
            status: 'running',
            progress: generateState.progress,
            progressMessage: generateState.message
          }
        }
      },
      onSucceeded: async () => {
        if (progressSub) {
          progressSub.close()
          progressSub = null
        }
        const data = await fetchTerminalTask(id)
        if (data) applyProgress(data)
        stopProgress()
      },
      onFailed: async (ev) => {
        if (progressSub) {
          progressSub.close()
          progressSub = null
        }
        const data = await fetchTerminalTask(id)
        if (data) {
          applyProgress(data)
          ElMessage.error(data.errorMessage || ev.message || '处方生成失败')
        } else {
          ElMessage.error(ev.message || '处方生成失败')
        }
        stopProgress()
      },
      onTransportError: () => {
        if (progressSub) {
          progressSub.close()
          progressSub = null
        }
        startFallbackProgressPoll(id)
      }
    })
  }

  const close = () => {
    stopProgress()
    visible.value = false
    task.value = null
    taskId.value = null
    downloading.value = false
    reportLoading.value = false
    generateState.progress = 0
    generateState.message = ''
    overlayLayerVisible.value = true
    clearInputPreview()
    clearPrescriptionMapLayer()
    clearMapOverlay()
  }

  const open = async (id: string) => {
    options.onRequestCloseOthers?.()
    close()
    visible.value = true
    const [err, res] = await to(getBusiPrescriptionTaskById(id))
    if (err || !res?.data) {
      ElMessage.error('加载任务详情失败')
      visible.value = false
      return
    }
    const data = res.data
    task.value = data
    taskId.value = data.id ?? id
    if (data.status === 'running') {
      startProgressIfRunning(taskId.value)
    }
    if (data.status === 'success' && options.enableMapLayer !== false && taskId.value) {
      overlayLayerVisible.value = true
      EventBus.emit(EventType.PRESCRIPTION_MAP_LAYER_LOAD, { taskId: taskId.value })
    } else if (
      options.enableMapLayer !== false &&
      taskId.value &&
      data.algorithmMode === 'rgb'
    ) {
      // 历史/草稿：即便未 SUCCESS，若已有 latLonBbox 也定位渲染范围框
      const bounds = extractWmsBounds(
        (data.artifactManifest || null) as Record<string, unknown> | null,
        (data.resultSummary || null) as Record<string, unknown> | null,
        (data.resultJson || null) as Record<string, unknown> | null
      )
      if (bounds && bounds.length >= 4) {
        EventBus.emit(EventType.PRESCRIPTION_MAP_LAYER_LOAD, { taskId: taskId.value })
      }
    }
    // M3M 的输入影像为对照图层，默认隐藏；RGB 保留已有默认显示合同。
    if (data.algorithmMode === 'uav_multispectral') {
      inputTileVisible.value = false
      inputExtentVisible.value = false
    }
    if ((data.algorithmMode === 'rgb' || data.algorithmMode === 'uav_multispectral') && taskId.value) {
      void loadInputPreview(taskId.value)
    }
  }

  watch(overlayLayerVisible, (visibleLayer) => {
    EventBus.emit(EventType.PRESCRIPTION_MAP_LAYER_VISIBLE, {
      visible: visibleLayer,
      taskId: taskId.value,
      layerKind: 'prescription_map'
    })
  })

  const setMapLayerVisible = (layerKind: string, visible: boolean) => {
    if (layerKind === 'prescription_map') {
      overlayLayerVisible.value = visible
    }
    EventBus.emit(EventType.PRESCRIPTION_MAP_LAYER_VISIBLE, {
      visible,
      taskId: taskId.value,
      layerKind
    })
  }

  const handleDownloadZip = async () => {
    if (!taskId.value || options.enableDownloads === false) {
      ElMessage.info('当前算法暂不支持下载')
      return
    }
    const zipState = task.value as { zipPackageStatus?: string; zipPackageError?: string } | null
    const status = zipState?.zipPackageStatus
    if (status && status !== 'ready') {
      if (status === 'pending' || status === 'running') {
        ElMessage.warning('ZIP 正在生成中，请稍后重试')
      } else if (status === 'failed') {
        if (zipState?.zipPackageError === 'LOCAL_OBJECT_MISSING_SOURCE_UNAVAILABLE') {
          ElMessage.error('ZIP 产物不可用：历史源资产缺失')
        } else {
          ElMessage.error('ZIP 生成失败，请在运维中重建')
        }
      } else {
        ElMessage.warning('ZIP 尚未生成，请稍后重试')
      }
      return
    }
    downloading.value = true
    try {
      const ok = await downloadWithPresignFallback(
        `prescription-${taskId.value}.zip`,
        () => downloadBusiPrescriptionZip(taskId.value!) as Promise<Blob>,
        () => getBusiPrescriptionZipPresignUrl(taskId.value!) as Promise<{ data?: { url?: string } }>
      )
      if (!ok) {
        ElMessage.error('ZIP 下载失败：可能尚未生成完成，请稍后重试')
      }
    } finally {
      downloading.value = false
    }
  }

  const handleDownloadTif = async () => {
    if (!taskId.value || options.enableDownloads === false) {
      ElMessage.info('当前算法暂不支持下载')
      return
    }
    downloading.value = true
    try {
      await downloadWithPresignFallback(
        `prescription-${taskId.value}.tif`,
        () => downloadBusiPrescriptionTif(taskId.value!) as Promise<Blob>,
        () => getBusiPrescriptionTifPresignUrl(taskId.value!) as Promise<{ data?: { url?: string } }>
      )
    } finally {
      downloading.value = false
    }
  }

  const fetchPdfBlob = async (id: string): Promise<Blob | null> => {
    const [err, blob] = await to(downloadBusiPrescriptionPdf(id))
    if (err || !blob) return null
    return blob as Blob
  }

  const handleOpenPdf = async () => {
    if (!taskId.value || options.enableDownloads === false) {
      ElMessage.info('当前算法暂不支持报告')
      return
    }
    reportLoading.value = true
    try {
      const blob = await fetchPdfBlob(taskId.value)
      if (!blob) return
      window.open(URL.createObjectURL(blob), '_blank')
    } finally {
      reportLoading.value = false
    }
  }

  const handleDownloadPdf = async () => {
    if (!taskId.value || options.enableDownloads === false) {
      ElMessage.info('当前算法暂不支持报告')
      return
    }
    reportLoading.value = true
    try {
      const blob = await fetchPdfBlob(taskId.value)
      if (!blob) return
      downloadBlob(blob, `prescription-${taskId.value}-report.pdf`)
    } finally {
      reportLoading.value = false
    }
  }

  const handleLocate = () => {
    const viewer = getScreenViewer()
    if (!viewer) {
      ElMessage.warning('地图尚未就绪')
      return
    }
    const bounds = extractWmsBounds(
      (task.value?.artifactManifest || null) as Record<string, unknown> | null,
      (task.value?.resultSummary || null) as Record<string, unknown> | null,
      (task.value?.resultJson || null) as Record<string, unknown> | null
    )
    if (!bounds || bounds.length < 4) {
      ElMessage.warning('暂无可用定位范围')
      return
    }
    const [west, south, east, north] = bounds
    const padLon = Math.max((east - west) * 0.25, 0.0003)
    const padLat = Math.max((north - south) * 0.25, 0.0003)
    viewer.camera.flyTo({
      destination: Rectangle.fromDegrees(west - padLon, south - padLat, east + padLon, north + padLat),
      duration: 0.9
    })
  }

  /** 自动定位到输入影像范围（COG 转换后元数据 bbox，EPSG:4326） */
  const handleLocateInput = () => {
    const viewer = getScreenViewer()
    const bounds = inputPreview.value?.cogMeta?.bbox
    if (!viewer) {
      ElMessage.warning('地图尚未就绪')
      return
    }
    if (!bounds || bounds.length < 4) {
      ElMessage.warning('暂无输入影像范围（请等待 COG 转换完成）')
      return
    }
    const [west, south, east, north] = bounds
    const padLon = Math.max((east - west) * 0.25, 0.0003)
    const padLat = Math.max((north - south) * 0.25, 0.0003)
    viewer.camera.flyTo({
      destination: Rectangle.fromDegrees(west - padLon, south - padLat, east + padLon, north + padLat),
      duration: 0.9
    })
  }

  onBeforeUnmount(() => {
    stopProgress()
  })

  return reactive({
    visible,
    task,
    taskId,
    overlayLayerVisible,
    downloading,
    reportLoading,
    generateState,
    inputPreview,
    inputTileVisible,
    inputExtentVisible,
    open,
    close,
    handleDownloadZip,
    handleDownloadTif,
    handleDownloadPdf,
    handleOpenPdf,
    handleLocate,
    handleLocateInput,
    applyProgress,
    setMapLayerVisible,
    setInputTileVisible,
    setInputExtentVisible
  })
}
