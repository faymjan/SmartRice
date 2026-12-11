import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import to from 'await-to-js'
import { Rectangle } from 'cesium'
import {
  buildBusiPrescriptionAoiFromFields,
  clipBusiPrescriptionTaskInputs,
  createBusiPrescriptionTask,
  generateBusiPrescriptionTask,
  getBusiPrescriptionTaskById,
  updateBusiPrescriptionTask
} from '@/api/business/prescription-task/busi-api'
import type { PrescriptionAlgorithmMode, PrescriptionTask } from '@/api/business/prescription-task/types'
import type { PrescriptionChunkCompleteResult } from '@/api/business/prescription-task/types'
import type { ScreenSoilField } from '@/api/business/screen/types'
import { queryFieldsByPolygon } from '@/api/business/planting-plan'
import { classifyServiceAreaAoi } from '@/api/business/farm'
import { useFarmStore } from '@/store/modules/farm'
import EventBus, { EventType, type PrescriptionAoiBoxSelectResultPayload } from '@/utils/event-bus'
import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer'
import {
  defaultInputParams,
  isModeSupportedInP0,
  isRgbMode,
  isSatelliteMode,
  isUavMode,
  UAV_SINGLE_BAND_ROLES,
  type UavBandFileRole
} from '../constants'
import { uploadRgbImageChunks } from '../utils/rgb-local-chunk-upload'
import {
  clearRgbChunkPersist,
  fileMatchesPersist,
  loadRgbChunkPersist,
  refreshRgbChunkPersistFromServer,
  toPendingResume,
  type RgbChunkPendingResume
} from '../utils/rgb-local-chunk-upload-persist'
import {
  cancelRgbGeotiffExtentParse,
  formatBytesAsMb,
  parseRgbGeotiffExtent
} from '../utils/rgb-geotiff-extent'

export type UsePrescriptionCreateOptions = {
  onSaved?: (payload: { taskId: string; autoExecuted: boolean }) => void
  onRequestCloseOthers?: () => void
}

export type PrescriptionCreateFieldContext = Pick<ScreenSoilField, 'id' | 'name' | 'cropType' | 'area'>

export type PrescriptionCreateOpenOptions = {
  algorithmMode?: PrescriptionAlgorithmMode
  fieldContext?: PrescriptionCreateFieldContext | null
}

/**
 * 新增 / 编辑草稿（draft|failed|scene_ready）表单业务，与详情面板隔离。
 */
export function usePrescriptionCreate(options?: UsePrescriptionCreateOptions) {
  const { getScreenViewer } = useScreenCesiumViewer()
  const farmStore = useFarmStore()

  const visible = ref(false)
  const taskName = ref('')
  const taskDesc = ref('')
  const algorithmMode = ref<PrescriptionAlgorithmMode>('rgb')
  const inputParams = reactive(defaultInputParams())
  const editingTaskId = ref<string | null>(null)
  const editingTask = ref<PrescriptionTask | null>(null)
  const loadError = ref('')

  const rgbImageFile = ref<File | null>(null)
  const rgbImageUploaded = ref(false)
  const rgbUploading = ref(false)
  const rgbUploadProgress = ref(0)
  const rgbUploadMessage = ref('')
  const rgbPendingResume = ref<RgbChunkPendingResume | null>(null)
  const rgbFileCanResume = ref(false)
  const rgbExtentParsing = ref(false)
  const rgbExtentParseMessage = ref('')
  const rgbExtentParseStatus = ref<'idle' | 'parsing' | 'success' | 'error' | 'too_large' | 'cancelled'>(
    'idle'
  )

  const uavMultiFile = ref<File | null>(null)
  const uavMultiUploaded = ref(false)
  const uavSingleBandUploaded = ref(false)
  const uavBandFiles = ref<Partial<Record<UavBandFileRole, File | null>>>({})
  const uavUploading = ref(false)
  const uavUploadProgress = ref(0)
  const uavUploadMessage = ref('')

  const aoiGeojson = ref('')
  const selectedFields = ref<ScreenSoilField[]>([])
  const candidateScenes = ref<Array<Record<string, unknown>>>([])
  const areaSelectActive = ref(false)
  const submitting = ref(false)
  const autoExecute = ref(false)
  const generateState = reactive({
    running: false,
    progress: 0,
    message: ''
  })

  const panelTitle = computed(() => (editingTaskId.value ? '编辑处方任务' : '新增处方任务'))
  const showAutoExecuteOption = computed(
    () =>
      isModeSupportedInP0(algorithmMode.value) &&
      (!editingTask.value ||
        editingTask.value.status === 'draft' ||
        editingTask.value.status === 'failed' ||
        editingTask.value.status === 'scene_ready')
  )

  const syncMapFieldHighlight = (fields: ScreenSoilField[]) => {
    EventBus.emit(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, {
      fieldIds: fields.map((f) => f.id).filter((id): id is string => Boolean(id))
    })
  }

  const syncMapSelectionGeom = (geom: string | null) => {
    EventBus.emit(EventType.PRESCRIPTION_SHOW_SELECTION_GEOM, { geojson: geom })
  }

  const clearMapOverlay = () => {
    EventBus.emit(EventType.PRESCRIPTION_AOI_SELECT_CLEAR)
    EventBus.emit(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, { fieldIds: [] })
  }

  const clearRgbExtentPreview = () => {
    cancelRgbGeotiffExtentParse()
    syncMapSelectionGeom(null)
  }

  const resetRgbExtentParseUi = () => {
    rgbExtentParsing.value = false
    rgbExtentParseStatus.value = 'idle'
    rgbExtentParseMessage.value = ''
  }

  const syncRgbPendingResume = async (taskId?: string | null) => {
    rgbPendingResume.value = null
    rgbFileCanResume.value = false
    if (!taskId) return
    let persist = loadRgbChunkPersist(taskId)
    persist = await refreshRgbChunkPersistFromServer(taskId, persist)
    if (!persist) return
    rgbPendingResume.value = toPendingResume(persist)
  }

  const refreshRgbFileResumeFlag = async (file: File | null) => {
    rgbFileCanResume.value = false
    if (!file || !editingTaskId.value) return
    let persist = loadRgbChunkPersist(editingTaskId.value)
    persist = await refreshRgbChunkPersistFromServer(editingTaskId.value, persist)
    rgbFileCanResume.value = Boolean(
      persist && fileMatchesPersist(file, persist) && persist.completedChunkNumbers.length < persist.partCount
    )
  }

  const previewRgbGeotiffExtent = async (file: File | null) => {
    clearRgbExtentPreview()
    if (!file || !isRgbMode(algorithmMode.value)) {
      resetRgbExtentParseUi()
      return
    }
    rgbExtentParsing.value = true
    rgbExtentParseStatus.value = 'parsing'
    rgbExtentParseMessage.value = '正在解析影像空间范围，请稍候…'
    try {
      const outcome = await parseRgbGeotiffExtent(file)
      if (outcome.status === 'too_large') {
        rgbExtentParseStatus.value = 'too_large'
        rgbExtentParseMessage.value = `影像超过 ${formatBytesAsMb(outcome.maxBytes)}，无法本地预览范围（仍可上传生成）`
        ElMessage.info(rgbExtentParseMessage.value)
        return
      }
      if (outcome.status === 'error') {
        if (outcome.message.includes('已取消')) {
          rgbExtentParseStatus.value = 'cancelled'
          rgbExtentParseMessage.value = '解析已取消'
          return
        }
        rgbExtentParseStatus.value = 'error'
        rgbExtentParseMessage.value = `解析失败：${outcome.message}`
        ElMessage.warning(rgbExtentParseMessage.value)
        return
      }
      const { extent } = outcome
      syncMapSelectionGeom(extent.geojson)
      const viewer = getScreenViewer()
      if (!viewer) {
        rgbExtentParseStatus.value = 'success'
        rgbExtentParseMessage.value = '范围解析成功；地图未就绪，请稍后再次点击「自动解析」定位'
        ElMessage.success(rgbExtentParseMessage.value)
        return
      }
      const padLon = Math.max((extent.east - extent.west) * 0.25, 0.0003)
      const padLat = Math.max((extent.north - extent.south) * 0.25, 0.0003)
      viewer.camera.flyTo({
        destination: Rectangle.fromDegrees(
          extent.west - padLon,
          extent.south - padLat,
          extent.east + padLon,
          extent.north + padLat
        ),
        duration: 0.9
      })
      rgbExtentParseStatus.value = 'success'
      const engineHint =
        outcome.engine === 'whitebox'
          ? 'whitebox'
          : outcome.engine === 'tail-ifd'
            ? '尾IFD'
            : 'geotiff.js'
      const srcHint =
        extent.sourceEpsg && extent.sourceEpsg !== 4326 ? `（源 EPSG:${extent.sourceEpsg}→4326）` : ''
      rgbExtentParseMessage.value = `解析成功（${engineHint}），已定位到影像范围${srcHint}`
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err)
      rgbExtentParseStatus.value = 'error'
      rgbExtentParseMessage.value = `解析失败：${message || '未知错误'}`
      ElMessage.warning(rgbExtentParseMessage.value)
    } finally {
      rgbExtentParsing.value = false
    }
  }

  const handleRgbFileChange = (file: File | null) => {
    void refreshRgbFileResumeFlag(file)
    if (!file) {
      resetRgbExtentParseUi()
      clearRgbExtentPreview()
      return
    }
    void previewRgbGeotiffExtent(file)
  }

  const handleRgbParseExtent = () => {
    if (!rgbImageFile.value) {
      ElMessage.warning('请先选择 RGB TIFF 影像')
      return
    }
    void previewRgbGeotiffExtent(rgbImageFile.value)
  }

  const handleRgbClearPending = () => {
    if (editingTaskId.value) clearRgbChunkPersist(editingTaskId.value)
    rgbPendingResume.value = null
    rgbFileCanResume.value = false
    clearRgbExtentPreview()
  }

  const uavSingleBandReadyFromTask = (task: PrescriptionTask) => {
    const roles = new Set((task.files || []).map((f) => f.fileRole).filter(Boolean))
    return UAV_SINGLE_BAND_ROLES.every((role) => roles.has(role))
  }

  const resetUavUploadState = () => {
    uavMultiFile.value = null
    uavMultiUploaded.value = false
    uavSingleBandUploaded.value = false
    uavBandFiles.value = {}
    uavUploading.value = false
    uavUploadProgress.value = 0
    uavUploadMessage.value = ''
  }

  const uploadUavInputs = async (taskId: string) => {
    const completed: PrescriptionChunkCompleteResult[] = []
    if (inputParams.uploadMode === 'multi_band') {
      if (!uavMultiFile.value) return
      uavUploading.value = true
      uavUploadProgress.value = 0
      uavUploadMessage.value = '准备上传多波段影像…'
      try {
        const [uploadErr, uploadResult] = await to(
          uploadRgbImageChunks(taskId, uavMultiFile.value, {
            fileRole: 'image',
            onProgress: ({ percent, message }) => {
              uavUploadProgress.value = percent
              if (message) uavUploadMessage.value = message
            }
          })
        )
        if (uploadErr) throw uploadErr
        if (uploadResult) completed.push(uploadResult)
        if (!(await confirmScopedInputs(taskId, completed))) return false
        uavMultiUploaded.value = true
        uavMultiFile.value = null
      } finally {
        uavUploading.value = false
        uavUploadProgress.value = 0
        uavUploadMessage.value = ''
      }
      return true
    }

    const pendingRoles = UAV_SINGLE_BAND_ROLES.filter((role) => uavBandFiles.value[role])
    if (!pendingRoles.length) return

    uavUploading.value = true
    try {
      for (let index = 0; index < pendingRoles.length; index += 1) {
        const role = pendingRoles[index]
        const file = uavBandFiles.value[role]
        if (!file) continue
        uavUploadMessage.value = `上传 ${role}（${index + 1}/${pendingRoles.length}）…`
        const [uploadErr, uploadResult] = await to(
          uploadRgbImageChunks(taskId, file, {
            fileRole: role,
            onProgress: ({ percent, message }) => {
              const base = Math.round((index / pendingRoles.length) * 100)
              uavUploadProgress.value = Math.min(99, base + Math.round(percent / pendingRoles.length))
              if (message) uavUploadMessage.value = message
            }
          })
        )
        if (uploadErr) throw uploadErr
        if (uploadResult) completed.push(uploadResult)
        uavBandFiles.value = { ...uavBandFiles.value, [role]: null }
      }
      uavSingleBandUploaded.value = true
      if (!(await confirmScopedInputs(taskId, completed))) return false
      uavUploadProgress.value = 100
      uavUploadMessage.value = '波段上传完成'
    } finally {
      uavUploading.value = false
      uavUploadProgress.value = 0
      uavUploadMessage.value = ''
    }
    return true
  }

  const confirmScopedInputs = async (taskId: string, completed: PrescriptionChunkCompleteResult[]) => {
    const rejected = completed.find((item) => item.scopeStatus === 'OUTSIDE' || item.scopeStatus === 'UNKNOWN')
    if (rejected) {
      ElMessage.error(
        rejected.scopeStatus === 'OUTSIDE'
          ? '影像完全位于上海市服务范围之外，禁止执行'
          : '无法确认影像 CRS/覆盖范围，禁止执行'
      )
      return false
    }
    if (!completed.some((item) => item.scopeStatus === 'PARTIAL_OVERLAP')) return true
    try {
      await ElMessageBox.confirm(
        '影像覆盖范围部分超出上海市。本任务只能使用上海市服务范围内数据。是否按上海市范围裁剪后继续？',
        '影像越界',
        { confirmButtonText: '按上海市范围裁剪后继续', cancelButtonText: '取消', type: 'warning' }
      )
      await clipBusiPrescriptionTaskInputs(taskId)
      ElMessage.success('已生成上海市服务范围裁剪副本，原始影像保持不变')
      return true
    } catch {
      ElMessage.warning('未确认裁剪，任务不会执行')
      return false
    }
  }

  const reset = () => {
    if (generateState.running) {
      ElMessage.warning('生成进行中，请稍候')
      return false
    }
    taskName.value = ''
    taskDesc.value = ''
    algorithmMode.value = 'rgb'
    Object.assign(inputParams, defaultInputParams())
    editingTaskId.value = null
    editingTask.value = null
    loadError.value = ''
    aoiGeojson.value = ''
    selectedFields.value = []
    candidateScenes.value = []
    generateState.progress = 0
    generateState.message = ''
    autoExecute.value = false
    rgbImageFile.value = null
    rgbImageUploaded.value = false
    rgbUploading.value = false
    rgbUploadProgress.value = 0
    rgbUploadMessage.value = ''
    rgbPendingResume.value = null
    rgbFileCanResume.value = false
    resetUavUploadState()
    cancelRgbGeotiffExtentParse()
    resetRgbExtentParseUi()
    clearMapOverlay()
    return true
  }

  const close = () => {
    if (areaSelectActive.value) cancelAreaSelect()
    visible.value = false
    reset()
  }

  const applyFieldContext = async (
    fieldContext: PrescriptionCreateFieldContext,
    mode: PrescriptionAlgorithmMode
  ) => {
    const fieldId = String(fieldContext.id || '').trim()
    if (!fieldId) return
    selectedFields.value = [{ ...fieldContext, id: fieldId }]
    syncMapFieldHighlight(selectedFields.value)
    if (!isSatelliteMode(mode)) return

    const [err, res] = await to(buildBusiPrescriptionAoiFromFields({ fieldIds: [fieldId] }))
    if (err || !res?.data?.aoiGeojson) {
      ElMessage.warning('已带入田块，但未能构建 AOI，请在地图上重新选择区域')
      return
    }
    aoiGeojson.value = res.data.aoiGeojson
    syncMapSelectionGeom(aoiGeojson.value)
  }

  const openNew = async (openOptions: PrescriptionCreateOpenOptions = {}) => {
    options?.onRequestCloseOthers?.()
    if (!reset()) return
    algorithmMode.value = openOptions.algorithmMode || 'rgb'
    visible.value = true
    if (openOptions.fieldContext) {
      await applyFieldContext(openOptions.fieldContext, algorithmMode.value)
    }
  }

  const openEdit = async (taskId: string) => {
    options?.onRequestCloseOthers?.()
    if (!reset()) return
    visible.value = true
    const [err, res] = await to(getBusiPrescriptionTaskById(taskId))
    if (err || !res?.data) {
      ElMessage.error('加载任务失败')
      loadError.value = '访问资源不存在或当前账号无权访问；任务详情未加载。'
      return
    }
    const task = res.data
    const status = task.status || ''
    if (status === 'success' || status === 'running') {
      ElMessage.warning('成功/生成中的任务请使用详情面板查看')
      visible.value = false
      return
    }
    editingTask.value = task
    editingTaskId.value = task.id ?? null
    taskName.value = task.taskName || ''
    taskDesc.value = task.taskDesc || ''
    algorithmMode.value = (task.algorithmMode as PrescriptionAlgorithmMode) || 'rgb'
    Object.assign(inputParams, defaultInputParams(), task.inputParams || {})
    aoiGeojson.value = task.aoiGeojson || ''
    candidateScenes.value = (task.candidateScenes as Array<Record<string, unknown>>) || []
    if (task.fields?.length) {
      selectedFields.value = task.fields.map((f) => ({
        id: f.fieldId,
        name: f.fieldName,
        cropType: f.cropType,
        area: String(f.area ?? 0)
      }))
    }
    syncMapFieldHighlight(selectedFields.value)
    syncMapSelectionGeom(task.aoiGeojson || null)
    if (isRgbMode(algorithmMode.value) && task.id) {
      // 以服务端文件账本为准，禁止「有任务 id 就当成已上传」
      rgbImageUploaded.value = Boolean(task.hasInputImage)
      await syncRgbPendingResume(task.id)
      if (rgbPendingResume.value) {
        rgbImageUploaded.value = false
      }
    }
    if (isUavMode(algorithmMode.value)) {
      if (inputParams.uploadMode === 'multi_band') {
        uavMultiUploaded.value = Boolean(task.hasInputImage)
      } else {
        uavSingleBandUploaded.value = uavSingleBandReadyFromTask(task)
      }
    }
  }

  const validateBeforeSubmit = () => {
    if (rgbUploading.value || uavUploading.value) {
      ElMessage.warning('影像正在上传，请稍候')
      return false
    }
    if (!taskName.value.trim()) {
      ElMessage.warning('请填写任务名称')
      return false
    }
    if (!isModeSupportedInP0(algorithmMode.value)) {
      ElMessage.warning('当前算法模式暂未开放')
      return false
    }
    if (isSatelliteMode(algorithmMode.value)) {
      if (!aoiGeojson.value) {
        ElMessage.warning('请先绘制选区并锁定 AOI 区域')
        return false
      }
      if (!inputParams.dateStart || !inputParams.dateEnd) {
        ElMessage.warning('请填写影像检索起止日期')
        return false
      }
      if (inputParams.ns == null || inputParams.dat == null) {
        ElMessage.warning('请填写 Ns 与 DAT')
        return false
      }
    }
    if (isRgbMode(algorithmMode.value)) {
      if (inputParams.ns == null || inputParams.dat == null) {
        ElMessage.warning('请填写 Ns 与 DAT')
        return false
      }
      if (!rgbImageFile.value && !rgbImageUploaded.value) {
        ElMessage.warning('请先上传 RGB 主影像')
        return false
      }
    }
    if (isUavMode(algorithmMode.value)) {
      if (inputParams.ns == null || inputParams.dat == null) {
        ElMessage.warning('请填写 Ns 与 DAT')
        return false
      }
      if (inputParams.uploadMode === 'multi_band') {
        if (!uavMultiFile.value && !uavMultiUploaded.value) {
          ElMessage.warning('请先上传多波段 TIFF 主影像')
          return false
        }
      } else {
        const missing = UAV_SINGLE_BAND_ROLES.filter((role) => !uavBandFiles.value[role])
        if (missing.length && !uavSingleBandUploaded.value) {
          ElMessage.warning('请先上传 R/G/RE/NIR 四个波段文件')
          return false
        }
      }
    }
    return true
  }

  const collectFieldIds = (): string[] =>
    selectedFields.value.map((f) => f.id).filter((id): id is string => Boolean(id))

  const buildPayload = () => ({
    farmId: farmStore.activeFarmId || undefined,
    taskName: taskName.value.trim(),
    taskDesc: taskDesc.value.trim(),
    algorithmMode: algorithmMode.value,
    fieldIds: collectFieldIds(),
    aoiGeojson: aoiGeojson.value || undefined,
    inputParams: { ...inputParams }
  })

  const submit = async () => {
    if (!validateBeforeSubmit()) return
    submitting.value = true
    const payload = buildPayload()
    const shouldAutoExecute = autoExecute.value
    const creatingNew = !editingTaskId.value
    const isRgbFlow = isRgbMode(algorithmMode.value)
    const isUavFlow = isUavMode(algorithmMode.value)
    let taskId = editingTaskId.value

    try {
      if (
        taskId &&
        !creatingNew &&
        (editingTask.value?.status === 'draft' ||
          editingTask.value?.status === 'failed' ||
          editingTask.value?.status === 'scene_ready')
      ) {
        const [uErr] = await to(updateBusiPrescriptionTask(taskId, { ...payload }))
        if (uErr) return
      } else if (creatingNew) {
        const [cErr, cRes] = await to(createBusiPrescriptionTask({ ...payload }))
        if (cErr || !cRes?.data) return
        taskId = cRes.data
        // 创建成功后立即绑定编辑态，避免后续上传/生成失败再点保存时重复建任务
        editingTaskId.value = taskId
        editingTask.value = {
          id: taskId,
          status: 'draft',
          taskName: payload.taskName,
          taskDesc: payload.taskDesc,
          algorithmMode: payload.algorithmMode
        }
        await syncRgbPendingResume(null)
      } else {
        ElMessage.warning('当前任务状态不可保存')
        return
      }

      if (!taskId) return

      if (isRgbFlow && rgbImageFile.value) {
        const file = rgbImageFile.value
        rgbUploading.value = true
        rgbUploadProgress.value = 0
        rgbUploadMessage.value = '准备分片上传…'
        try {
          const [uploadErr, uploadResult] = await to(
            uploadRgbImageChunks(taskId, file, {
              onProgress: ({ percent, message }) => {
                rgbUploadProgress.value = percent
                if (message) rgbUploadMessage.value = message
              }
            })
          )
          if (uploadErr) return
          if (!uploadResult || !(await confirmScopedInputs(taskId, [uploadResult]))) return
          rgbImageUploaded.value = true
          rgbImageFile.value = null
          rgbPendingResume.value = null
          rgbFileCanResume.value = false
        } finally {
          rgbUploading.value = false
          rgbUploadProgress.value = 0
          rgbUploadMessage.value = ''
        }
      }

      if (isUavFlow && (uavMultiFile.value || UAV_SINGLE_BAND_ROLES.some((role) => uavBandFiles.value[role]))) {
        try {
          if (!(await uploadUavInputs(taskId))) return
        } catch {
          return
        }
      }

      if (shouldAutoExecute) {
        const [genErr] = await to(generateBusiPrescriptionTask(taskId))
        if (genErr) return
      }

      ElMessage.success(shouldAutoExecute ? '任务已保存并开始生成' : '任务已保存')
      options?.onSaved?.({ taskId, autoExecuted: shouldAutoExecute })
      visible.value = false
      reset()
    } finally {
      submitting.value = false
    }
  }

  const handleAoiReset = () => {
    inputParams.dateStart = ''
    inputParams.dateEnd = ''
    inputParams.maxCloudCover = 15
    inputParams.targetFertilizationDate = ''
    inputParams.maxSceneAgeDays = 10
    aoiGeojson.value = ''
    selectedFields.value = []
    candidateScenes.value = []
    clearMapOverlay()
  }

  const startAreaSelect = () => {
    areaSelectActive.value = true
    EventBus.emit(EventType.PRESCRIPTION_AOI_BOX_SELECT_START)
  }

  const cancelAreaSelect = () => {
    areaSelectActive.value = false
    EventBus.emit(EventType.PRESCRIPTION_AOI_BOX_SELECT_CANCEL)
  }

  const handleAreaSelectResult = async (payload: PrescriptionAoiBoxSelectResultPayload) => {
    let scopedGeojson = payload.geojson
    const [scopeErr, scopeRes] = await to(classifyServiceAreaAoi({
      geojson: payload.geojson,
      clipConfirmed: false
    }))
    if (scopeErr || !scopeRes?.data) {
      areaSelectActive.value = false
      clearMapOverlay()
      return
    }
    if (scopeRes.data.classification === 'PARTIAL_OVERLAP') {
      try {
        await ElMessageBox.confirm(
          '选区部分超出上海市服务范围。是否按上海市服务范围裁剪后继续？',
          'AOI 越界',
        { confirmButtonText: '按上海市范围裁剪', cancelButtonText: '重新绘制', type: 'warning' }
        )
      } catch {
        areaSelectActive.value = false
        clearMapOverlay()
        return
      }
      const [clipErr, clipRes] = await to(classifyServiceAreaAoi({
        geojson: payload.geojson,
        clipConfirmed: true
      }))
      if (clipErr || !clipRes?.data?.scopedGeojson) return
      scopedGeojson = clipRes.data.scopedGeojson
    } else if (!scopeRes.data.eligible) {
      ElMessage.error(scopeRes.data.reason || '选区不在上海市服务范围内')
      areaSelectActive.value = false
      clearMapOverlay()
      return
    }
    aoiGeojson.value = scopedGeojson
    syncMapSelectionGeom(scopedGeojson)
    const [err, res] = await to(queryFieldsByPolygon({ geoJson: scopedGeojson }))
    areaSelectActive.value = false
    if (err) return
    selectedFields.value = res?.data || []
    if (!selectedFields.value.length) {
      ElMessage.warning('选区范围内无田块')
      return
    }
    const fieldIds = collectFieldIds()
    const [aoiErr, aoiRes] = await to(buildBusiPrescriptionAoiFromFields({ fieldIds }))
    if (!aoiErr && aoiRes?.data?.aoiGeojson) {
      aoiGeojson.value = aoiRes.data.aoiGeojson
      syncMapSelectionGeom(aoiRes.data.aoiGeojson)
    }
    syncMapFieldHighlight(selectedFields.value)
    ElMessage.success(`已选中 ${selectedFields.value.length} 块田`)
  }

  onMounted(() => {
    EventBus.on(EventType.PRESCRIPTION_AOI_BOX_SELECT_RESULT, handleAreaSelectResult)
  })

  onBeforeUnmount(() => {
    EventBus.off(EventType.PRESCRIPTION_AOI_BOX_SELECT_RESULT, handleAreaSelectResult)
    cancelRgbGeotiffExtentParse()
    if (areaSelectActive.value) cancelAreaSelect()
  })

  return reactive({
    visible,
    panelTitle,
    taskName,
    taskDesc,
    algorithmMode,
    inputParams,
    editingTaskId,
    editingTask,
    loadError,
    rgbImageFile,
    rgbImageUploaded,
    rgbUploading,
    rgbUploadProgress,
    rgbUploadMessage,
    rgbPendingResume,
    rgbFileCanResume,
    rgbExtentParsing,
    rgbExtentParseMessage,
    rgbExtentParseStatus,
    uavMultiFile,
    uavMultiUploaded,
    uavSingleBandUploaded,
    uavBandFiles,
    uavUploading,
    uavUploadProgress,
    uavUploadMessage,
    aoiGeojson,
    selectedFields,
    candidateScenes,
    areaSelectActive,
    submitting,
    autoExecute,
    generateState,
    showAutoExecuteOption,
    openNew,
    openEdit,
    close,
    reset,
    submit,
    handleRgbFileChange,
    handleRgbParseExtent,
    handleRgbClearPending,
    handleAoiReset,
    startAreaSelect,
    cancelAreaSelect
  })
}
