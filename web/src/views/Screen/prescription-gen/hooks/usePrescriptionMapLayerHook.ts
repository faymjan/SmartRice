import { ref } from 'vue'
import {
  Cartographic,
  Cartesian2,
  Color,
  Entity,
  ImageryLayer,
  type ImageryProvider,
  Rectangle,
  Resource,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  Math as CesiumMath,
  UrlTemplateImageryProvider,
  Viewer,
  WebMapServiceImageryProvider,
  WebMercatorTilingScheme
} from 'cesium'
import to from 'await-to-js'
import {
  buildBusiRenderTileUrlTemplate,
  buildBusiTaskWmsUrl,
  getBusiPrescriptionRenderTilesMeta,
  getBusiPrescriptionTaskById
} from '@/api/business/prescription-task/busi-api'
import { getToken } from '@/utils/auth'
import { getStoredActiveFarmId } from '@/utils/farm-context'
import EventBus, { EventType } from '@/utils/event-bus'
import { appLogger } from '@/utils/logger'
import {
  extractMapServices,
  extractWmsBounds,
  paddedRectangleDegrees,
  type PrescriptionMapServiceItem
} from '@/views/Screen/prescription-gen/utils/wms.util'
import {
  buildM3MFeatureInfoQuery,
  extractM3MRateLegend,
  interpretM3MPixelRate,
  parseM3MFeatureInfo,
  type M3MRateLegend
} from '@/views/Screen/prescription-gen/utils/m3m-rate-legend.util'

const WMS_PARAMETERS = {
  SERVICE: 'WMS',
  VERSION: '1.1.1',
  REQUEST: 'GetMap',
  TRANSPARENT: true,
  FORMAT: 'image/png',
  STYLES: '',
  SRS: 'EPSG:4326'
} as const

type LayerEntry = {
  layer: ImageryLayer
  kind: 'wms' | 'tiles'
  meta?: PrescriptionMapServiceItem
}

function boundsToExtentGeoJson(bounds: number[]): string {
  const [west, south, east, north] = bounds
  return JSON.stringify({
    type: 'Feature',
    properties: { kind: 'prescription_extent' },
    geometry: {
      type: 'Polygon',
      coordinates: [
        [
          [west, south],
          [east, south],
          [east, north],
          [west, north],
          [west, south]
        ]
      ]
    }
  })
}

export function usePrescriptionMapLayerHook(getViewer: () => Viewer | undefined) {
  const layersByKind = new Map<string, LayerEntry>()
  const activeTaskId = ref<string | null>(null)
  const activeLayerKind = ref<'wms' | 'tiles' | 'extent' | 'multi' | null>(null)
  const INPUT_TILE_KIND = 'input_tile'
  const activeAlgorithmMode = ref<string | null>(null)
  let m3mLegend: M3MRateLegend | null = null
  let inspectHandler: ScreenSpaceEventHandler | null = null
  let inspectionEpoch = 0
  let layerLoadEpoch = 0
  const mutedBasemap = new Map<ImageryLayer, { saturation: number; brightness: number; show: boolean }>()
  let basemapVisible = true

  const restoreBasemap = (viewer: Viewer | undefined) => {
    for (const [layer, original] of mutedBasemap) {
      try {
        layer.saturation = original.saturation
        layer.brightness = original.brightness
        layer.show = original.show
      } catch { /* viewer may already be gone */ }
    }
    mutedBasemap.clear()
    viewer?.scene.requestRender()
  }

  const muteBasemap = (viewer: Viewer) => {
    for (let index = 0; index < viewer.imageryLayers.length; index++) {
      const layer = viewer.imageryLayers.get(index)
      if ([...layersByKind.values()].some((entry) => entry.layer === layer) || mutedBasemap.has(layer)) continue
      mutedBasemap.set(layer, { saturation: layer.saturation, brightness: layer.brightness, show: layer.show })
      layer.saturation = 0.35
      layer.brightness = 0.72
      layer.show = basemapVisible
    }
    viewer.scene.requestRender()
  }

  const setBasemapVisible = (visible: boolean) => {
    basemapVisible = visible
    if (activeAlgorithmMode.value !== 'uav_multispectral') return
    for (const layer of mutedBasemap.keys()) layer.show = visible
    getViewer()?.scene.requestRender()
  }

  const stopM3MInspection = () => {
    inspectionEpoch += 1
    inspectHandler?.destroy()
    inspectHandler = null
    m3mLegend = null
  }

  const startM3MInspection = (viewer: Viewer, taskId: string, legend: M3MRateLegend | null) => {
    stopM3MInspection()
    if (!legend || !legend.validBounds) return
    m3mLegend = legend
    const epoch = inspectionEpoch
    inspectHandler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    inspectHandler.setInputAction((event: { position: Cartesian2 }) => {
      const current = m3mLegend
      if (!current || activeTaskId.value !== taskId) return
      const point = viewer.camera.pickEllipsoid(event.position, viewer.scene.globe.ellipsoid)
      if (!point) return
      const coordinates = Cartographic.fromCartesian(point)
      const longitude = CesiumMath.toDegrees(coordinates.longitude)
      const latitude = CesiumMath.toDegrees(coordinates.latitude)
      const [west, south, east, north] = current.validBounds!
      if (longitude < west || longitude > east || latitude < south || latitude > north) {
        EventBus.emit(EventType.PRESCRIPTION_RATE_INSPECT, { taskId, status: 'nodata' })
        return
      }
      const query = buildM3MFeatureInfoQuery(current, longitude, latitude)
      if (!query) return
      const token = getToken()
      const farmId = getStoredActiveFarmId()
      const headers: Record<string, string> = {}
      if (token) headers.Authorization = `Bearer ${token}`
      if (farmId) headers['X-Farm-Id'] = farmId
      void fetch(`${buildBusiTaskWmsUrl(taskId)}?${query}`, { headers })
        .then(async (response) => {
          if (!response.ok) throw new Error(`GetFeatureInfo HTTP ${response.status}`)
          return response.json()
        })
        .then((response) => {
          if (epoch !== inspectionEpoch || activeTaskId.value !== taskId) return
          const rate = interpretM3MPixelRate(parseM3MFeatureInfo(response), current)
          EventBus.emit(EventType.PRESCRIPTION_RATE_INSPECT, rate.kind === 'rate'
            ? { taskId, status: 'rate', rawKgHa: rate.kgHa }
            : { taskId, status: 'nodata' })
        })
        .catch((error) => {
          if (epoch !== inspectionEpoch || activeTaskId.value !== taskId) return
          appLogger.warn('M3M::处方点击读值失败', error)
          EventBus.emit(EventType.PRESCRIPTION_RATE_INSPECT, { taskId, status: 'error' })
        })
    }, ScreenSpaceEventType.LEFT_CLICK)
  }

  const destroyImageryLayer = (viewer: Viewer | undefined, entry: LayerEntry | undefined) => {
    if (!entry) return
    const layer = entry.layer
    const provider = layer.imageryProvider as { destroy?: () => void; isDestroyed?: boolean }
    try {
      layer.show = false
    } catch {
      /* ignore */
    }
    if (viewer && !viewer.isDestroyed()) {
      try {
        viewer.imageryLayers.remove(layer, false)
      } catch (e) {
        appLogger.warn('处方生成::移除 imageryLayer 失败', e)
      }
      try {
        const layers = viewer.imageryLayers
        for (let i = layers.length - 1; i >= 0; i--) {
          const item = layers.get(i)
          if (item && item.imageryProvider === provider) {
            layers.remove(item, false)
          }
        }
      } catch {
        /* ignore */
      }
      viewer.scene.requestRender()
    }
    try {
      if (!provider?.isDestroyed) {
        provider?.destroy?.()
      }
    } catch {
      /* ignore */
    }
  }

  const removeLayer = () => {
    layerLoadEpoch += 1
    const viewer = getViewer()
    stopM3MInspection()
    restoreBasemap(viewer)
    for (const [kind, entry] of [...layersByKind.entries()]) {
      // 输入影像 COG 层由 removeInputLayers 单独管理，避免卸处方 WMS 时误清
      if (kind === INPUT_TILE_KIND) continue
      destroyImageryLayer(viewer, entry)
      layersByKind.delete(kind)
    }
    activeTaskId.value = null
    activeLayerKind.value = null
    activeAlgorithmMode.value = null
    basemapVisible = true
    viewer?.scene.requestRender()
  }

  const setVisible = (visible: boolean, layerKind?: string | null) => {
    const viewer = getViewer()
    if (layerKind) {
      const entry = layersByKind.get(layerKind)
      if (entry) {
        entry.layer.show = visible
        viewer?.scene.requestRender()
      }
      return
    }
    for (const entry of layersByKind.values()) {
      entry.layer.show = visible
    }
    viewer?.scene.requestRender()
  }

  const flyToBounds = (viewer: Viewer, bounds: number[]) => {
    const pad = paddedRectangleDegrees(bounds)
    viewer.camera.flyTo({
      destination: Rectangle.fromDegrees(pad.west, pad.south, pad.east, pad.north),
      duration: 0.9
    })
  }

  /** 无 WMS 时：飞向范围并画框，便于历史详情定位 */
  const renderExtentOnly = (viewer: Viewer, taskIdText: string, bounds: number[]): boolean => {
    if (!Array.isArray(bounds) || bounds.length < 4) return false
    if (bounds.some((n) => !Number.isFinite(Number(n)))) return false
    EventBus.emit(EventType.PRESCRIPTION_SHOW_SELECTION_GEOM, {
      geojson: boundsToExtentGeoJson(bounds)
    })
    flyToBounds(viewer, bounds)
    activeTaskId.value = taskIdText
    activeLayerKind.value = 'extent'
    viewer.scene.requestRender()
    appLogger.info('处方生成::无 WMS，已按 latLonBbox 定位并渲染范围框 taskId=%s', taskIdText)
    return true
  }

  const addWmsLayer = (
    viewer: Viewer,
    taskIdText: string,
    service: PrescriptionMapServiceItem,
    bounds: number[],
    options: { show: boolean }
  ): boolean => {
    if (!Array.isArray(bounds) || bounds.length < 4) {
      appLogger.warn('处方生成::拒绝无 bbox 的 WMS 加载 taskId=%s layer=%s', taskIdText, service.layerKind)
      return false
    }
    const rectangle = Rectangle.fromDegrees(bounds[0], bounds[1], bounds[2], bounds[3])
    try {
      const token = getToken()
      const farmId = getStoredActiveFarmId()
      const headers: Record<string, string> = {}
      if (token) headers.Authorization = `Bearer ${token}`
      if (farmId) headers['X-Farm-Id'] = farmId
      const provider = new WebMapServiceImageryProvider({
        url: new Resource({
          url: buildBusiTaskWmsUrl(taskIdText),
          headers
        }),
        layers: service.wmsGetmapLayers,
        parameters: WMS_PARAMETERS,
        rectangle
      })
      const layer = viewer.imageryLayers.addImageryProvider(provider)
      layer.alpha = service.layerKind === 'prescription_map' && activeAlgorithmMode.value === 'uav_multispectral'
        ? 1 : 0.82
      layer.show = options.show
      layersByKind.set(service.layerKind, { layer, kind: 'wms', meta: service })
      return true
    } catch (e) {
      appLogger.warn('处方生成::加载 WMS 图层失败 layer=%s', service.layerKind, e)
      return false
    }
  }

  const loadRenderTilesLayer = async (
    viewer: Viewer,
    taskIdText: string,
    fallbackBounds?: number[]
  ): Promise<boolean> => {
    const [err, res] = await to(getBusiPrescriptionRenderTilesMeta(taskIdText))
    if (err || !res?.data) return false

    const meta = res.data
    const token = getToken()
    const farmId = getStoredActiveFarmId()
    const headers: Record<string, string> = {}
    if (token) headers.Authorization = `Bearer ${token}`
    if (farmId) headers['X-Farm-Id'] = farmId
    const urlTemplate = buildBusiRenderTileUrlTemplate(taskIdText)

    let bounds =
      Array.isArray(meta.bounds) && meta.bounds.length >= 4
        ? (meta.bounds as number[]).map((v) => Number(v))
        : undefined
    if (!bounds || bounds.some((n) => !Number.isFinite(n))) {
      bounds = fallbackBounds
    }
    if (!bounds || bounds.length < 4) {
      appLogger.warn('处方生成::本地瓦片缺少 bbox，跳过加载 taskId=%s', taskIdText)
      return false
    }

    const rectangle = Rectangle.fromDegrees(bounds[0], bounds[1], bounds[2], bounds[3])

    try {
      const provider = new UrlTemplateImageryProvider({
        url: new Resource({
          url: urlTemplate,
          headers
        }),
        tilingScheme: new WebMercatorTilingScheme(),
        minimumLevel: Number(meta.min_zoom ?? 0),
        maximumLevel: Number(meta.max_zoom ?? 18),
        rectangle
      })
      const layer = viewer.imageryLayers.addImageryProvider(provider)
      layer.alpha = 0.82
      layersByKind.set('prescription_map', { layer, kind: 'tiles' })
      activeTaskId.value = taskIdText
      activeLayerKind.value = 'tiles'
      viewer.scene.requestRender()
      flyToBounds(viewer, bounds)
      return true
    } catch (e) {
      appLogger.warn('处方生成::加载本地瓦片图层失败', e)
      return false
    }
  }

  const loadLayer = async (taskId: string | number) => {
    const viewer = getViewer()
    if (!viewer) return false

    const taskIdText = String(taskId)
    if (activeTaskId.value === taskIdText && layersByKind.size > 0) {
      for (const entry of layersByKind.values()) {
        if (entry.meta?.defaultVisible !== false && entry.meta?.layerKind === 'prescription_map') {
          entry.layer.show = true
        }
      }
      viewer.scene.requestRender()
      return true
    }

    removeLayer()
    const loadEpoch = layerLoadEpoch
    // 换任务时清掉上次范围框，避免与 WMS 叠显
    EventBus.emit(EventType.PRESCRIPTION_AOI_SELECT_CLEAR)

    const [taskErr, taskRes] = await to(getBusiPrescriptionTaskById(taskIdText))
    if (loadEpoch !== layerLoadEpoch || viewer.isDestroyed()) return false
    const task = taskRes?.data
    const manifest = (task?.artifactManifest || null) as Record<string, unknown> | null
    const summary = (task?.resultSummary || null) as Record<string, unknown> | null
    const resultJson = (task?.resultJson || null) as Record<string, unknown> | null
    const algorithmMode = String(task?.algorithmMode || '').trim()
    activeAlgorithmMode.value = algorithmMode
    const services = extractMapServices(manifest)
    const sharedBounds = extractWmsBounds(manifest, summary, resultJson)
    const legend = algorithmMode === 'uav_multispectral' ? extractM3MRateLegend(summary, manifest) : null
    if (algorithmMode === 'uav_multispectral' && !legend?.validBounds) {
      appLogger.warn('M3M::缺少真实分级或主处方有效栅格范围，不显示替代图层 taskId=%s', taskIdText)
      return false
    }

    if (!taskErr && services.length) {
      let loaded = 0
      let flyBounds: number[] | undefined
      for (const service of services) {
        const bounds = service.latLonBbox || sharedBounds
        if (!bounds) {
          appLogger.warn(
            '处方生成::WMS 缺少有效 bbox，跳过 layer=%s taskId=%s',
            service.layerKind,
            taskIdText
          )
          continue
        }
        const visible =
          service.layerKind === 'prescription_map'
            ? true
            : Boolean(service.defaultVisible)
        if (addWmsLayer(viewer, taskIdText, service, bounds, { show: visible })) {
          loaded += 1
          if (!flyBounds || service.layerKind === 'prescription_map')
            flyBounds = service.layerKind === 'prescription_map' && legend?.validBounds
              ? legend.validBounds : bounds
        }
      }
      if (loaded > 0) {
        if (algorithmMode === 'uav_multispectral' && !layersByKind.has('prescription_map')) {
          removeLayer()
          appLogger.warn('M3M::主处方 WMS 未加载，拒绝只显示辅助图层 taskId=%s', taskIdText)
          return false
        }
        activeTaskId.value = taskIdText
        activeLayerKind.value = loaded > 1 ? 'multi' : 'wms'
        if (algorithmMode === 'uav_multispectral') {
          muteBasemap(viewer)
          const primary = layersByKind.get('prescription_map')
          if (primary) viewer.imageryLayers.raiseToTop(primary.layer)
          startM3MInspection(viewer, taskIdText, legend)
        }
        viewer.scene.requestRender()
        if (flyBounds) flyToBounds(viewer, flyBounds)
        return true
      }
      appLogger.warn('处方生成::全部 WMS 图层加载失败，尝试范围框/本地瓦片 taskId=%s', taskIdText)
    }

    if (algorithmMode === 'uav_multispectral') return false

    if (algorithmMode === 'rgb' || algorithmMode === 'satellite') {
      if (sharedBounds && renderExtentOnly(viewer, taskIdText, sharedBounds)) {
        return true
      }
      appLogger.warn(
        '处方生成::%s 任务无可用 WMS 且无 latLonBbox，跳过 render-tiles 回退 taskId=%s',
        algorithmMode || 'unknown',
        taskIdText
      )
      return false
    }

    // 其他模式：本地瓦片 → 仍失败则仅范围框
    if (await loadRenderTilesLayer(viewer, taskIdText, sharedBounds)) {
      if (loadEpoch !== layerLoadEpoch) { removeLayer(); return false }
      return true
    }
    if (sharedBounds) {
      return renderExtentOnly(viewer, taskIdText, sharedBounds)
    }
    return false
  }

  // ===== 输入影像（COG + TIFFImageryProvider 动态切片 + 范围框） =====
  let inputExtentEntity: Entity | null = null
  /** 关闭/卸载时递增，丢弃进行中的 fromUrl，避免关弹框后异步又挂上图层 */
  let inputTileLoadEpoch = 0

  const loadInputTileLayer = async (
    viewer: Viewer,
    cogUrl: string,
    bounds: number[],
    options: { show: boolean; alpha?: number; algorithmMode?: string }
  ): Promise<boolean> => {
    if (!Array.isArray(bounds) || bounds.length < 4) {
      appLogger.warn('处方生成::输入影像瓦片缺少 bbox，跳过加载')
      return false
    }
    // 先卸旧层，再开新一轮加载（含取消上一轮 in-flight）
    removeInputLayers()
    const epoch = ++inputTileLoadEpoch
    try {
      const { TIFFImageryProvider } = await import('@/vendor/tiff-imagery-provider')
      const token = getToken()
      const farmId = getStoredActiveFarmId()
      const headers: Record<string, string> = {}
      if (token) headers.Authorization = `Bearer ${token}`
      if (farmId) headers['X-Farm-Id'] = farmId
      // geotiff Range 请求不走 axios；经 requestOptions.headers 注入 Bearer
      const provider = await TIFFImageryProvider.fromUrl(cogUrl, {
        workerPoolSize: 0,
        // Untagged M3M bands have no proved natural-color order. Show the first
        // source band as monochrome coverage, never the vendor's default 1/2/3 RGB.
        ...(options.algorithmMode === 'uav_multispectral'
          ? { renderOptions: { single: { band: 1, colorScale: 'blackwhite' as const } } }
          : {}),
        requestOptions: {
          headers
        }
      })
      if (epoch !== inputTileLoadEpoch || viewer.isDestroyed()) {
        provider.destroy()
        return false
      }
      // dist-lib 类型未完整声明 ImageryProvider，运行时实现兼容
      const layer = viewer.imageryLayers.addImageryProvider(provider as unknown as ImageryProvider)
      layer.alpha = options.alpha ?? (activeAlgorithmMode.value === 'uav_multispectral' ? 0.35 : 0.85)
      layer.show = options.show
      layersByKind.set(INPUT_TILE_KIND, { layer, kind: 'tiles' })
      if (activeAlgorithmMode.value === 'uav_multispectral') {
        const primary = layersByKind.get('prescription_map')
        if (primary) viewer.imageryLayers.raiseToTop(primary.layer)
      }
      viewer.scene.requestRender()
      return true
    } catch (e) {
      if (epoch === inputTileLoadEpoch) {
        appLogger.warn('处方生成::加载输入影像 COG 瓦片失败', e)
      }
      return false
    }
  }

  const setInputTileVisible = (visible: boolean) => {
    const entry = layersByKind.get(INPUT_TILE_KIND)
    if (entry) {
      entry.layer.show = visible
      const viewer = getViewer()
      viewer?.scene.requestRender()
    }
  }

  const loadInputExtent = (viewer: Viewer, bounds: number[]): boolean => {
    if (!Array.isArray(bounds) || bounds.length < 4) return false
    removeInputExtent(viewer)
    try {
      inputExtentEntity = viewer.entities.add({
        rectangle: {
          coordinates: Rectangle.fromDegrees(
            Number(bounds[0]),
            Number(bounds[1]),
            Number(bounds[2]),
            Number(bounds[3])
          ),
          material: Color.fromCssColorString('#2fd6ff').withAlpha(0.08),
          outline: true,
          outlineColor: Color.fromCssColorString('#2fd6ff'),
          outlineWidth: 2,
          height: 0
        }
      })
      return true
    } catch (e) {
      appLogger.warn('处方生成::加载输入影像范围框失败', e)
      return false
    }
  }

  const removeInputExtent = (viewer?: Viewer) => {
    const v = viewer ?? getViewer()
    if (inputExtentEntity && v && !v.isDestroyed()) {
      v.entities.remove(inputExtentEntity)
    }
    inputExtentEntity = null
  }

  const setInputExtentVisible = (visible: boolean) => {
    if (inputExtentEntity) {
      inputExtentEntity.show = visible
    }
  }

  const removeInputLayers = () => {
    inputTileLoadEpoch += 1
    const viewer = getViewer()
    destroyImageryLayer(viewer, layersByKind.get(INPUT_TILE_KIND))
    layersByKind.delete(INPUT_TILE_KIND)
    removeInputExtent(viewer)
    viewer?.scene.requestRender()
  }

  return {
    getActiveLayer: () => layersByKind.get('prescription_map')?.layer ?? null,
    activeTaskId,
    activeLayerKind,
    activeAlgorithmMode,
    setBasemapVisible,
    loadLayer,
    removeLayer,
    setVisible,
    loadInputTileLayer,
    setInputTileVisible,
    loadInputExtent,
    setInputExtentVisible,
    removeInputLayers
  }
}
