import { GeographicTilingScheme, ImageryLayer, Rectangle, Resource, Viewer, WebMapServiceImageryProvider } from 'cesium'
import { getToken } from '@/utils/auth'
import { getStoredActiveFarmId } from '@/utils/farm-context'

export type WmsLayerManagerOptions = {
  /** WMS 服务地址，例如 `${VITE_GEOSERVER_API}/smart-rice/wms` */
  url: string
  /** 图层命名空间，默认 smart-rice */
  namespace?: string
}

const defaultWmsParameters = {
  SERVICE: 'WMS',
  REQUEST: 'GetMap',
  TRANSPARENT: true,
  FORMAT: 'image/png',
  STYLES: '',
  SRS: 'EPSG:4326',
  WIDTH: 256,
  HEIGHT: 256
} as const

/**
 * 单实例 WMS 图层管理：
 * - 切换时先隐藏并延迟移除旧图层，再添加新图层，避免与 Globe 瓦片渲染竞态
 * - 仅通过 imageryLayers.remove(layer, false) 移除，不主动调用 layer.destroy()
 * - 支持传空图层名执行清空
 */
export const useWmsLayerManagerHook = (options: WmsLayerManagerOptions) => {
  const namespace = options.namespace ?? 'smart-rice'
  let activeLayer: ImageryLayer | null = null
  let activeSelectionKey = ''
  let switchToken = 0

  const isViewerDestroyed = (viewer: Viewer) => Boolean((viewer as any).isDestroyed?.())
  const isLayerDestroyed = (layer: ImageryLayer) => Boolean((layer as any).isDestroyed?.())

  const detachLayer = (viewer: Viewer, layer: ImageryLayer) => {
    if (isViewerDestroyed(viewer) || isLayerDestroyed(layer)) return
    if (!viewer.imageryLayers.contains(layer)) return
    layer.show = false
    viewer.imageryLayers.remove(layer, false)
    viewer.scene.requestRender()
  }

  const waitNextFrame = (viewer: Viewer): Promise<void> =>
    new Promise((resolve) => {
      if (isViewerDestroyed(viewer)) {
        resolve()
        return
      }
      const removeListener = viewer.scene.postRender.addEventListener(() => {
        removeListener()
        resolve()
      })
      viewer.scene.requestRender()
    })

  const removeActiveLayer = (viewer?: Viewer | null) => {
    if (!viewer || isViewerDestroyed(viewer)) {
      activeLayer = null
      activeSelectionKey = ''
      return Promise.resolve()
    }

    const layer = activeLayer
    activeLayer = null

    if (!layer || isLayerDestroyed(layer)) {
      return Promise.resolve()
    }

    layer.show = false
    viewer.scene.requestRender()

    return waitNextFrame(viewer).then(() => {
      detachLayer(viewer, layer)
    })
  }

  const switchLayerByName = (
    viewer: Viewer | null | undefined,
    layerName: string,
    styleName = '',
    bbox?: readonly [number, number, number, number]
  ) => {
    if (!viewer || isViewerDestroyed(viewer)) return

    const name = String(layerName || '').trim()
    const validBbox = Array.isArray(bbox)
      && bbox.length === 4
      && bbox.every(Number.isFinite)
      && bbox[0] < bbox[2]
      && bbox[1] < bbox[3]
    const selectionKey = name && validBbox
      ? JSON.stringify([name, styleName, ...bbox])
      : ''
    if (selectionKey && selectionKey === activeSelectionKey && activeLayer && !isLayerDestroyed(activeLayer)) return

    const token = ++switchToken
    activeSelectionKey = selectionKey

    void removeActiveLayer(viewer).then(() => {
      if (token !== switchToken) return
      if (!viewer || isViewerDestroyed(viewer)) return
      if (!name || !validBbox || !bbox) return

      const coverageRectangle = Rectangle.fromDegrees(bbox[0], bbox[1], bbox[2], bbox[3])
      const coverageTilingScheme = new GeographicTilingScheme({
        rectangle: coverageRectangle,
        numberOfLevelZeroTilesX: 1,
        numberOfLevelZeroTilesY: 1
      })

      activeLayer = viewer.imageryLayers.addImageryProvider(
        new WebMapServiceImageryProvider({
          url: new Resource({
            url: options.url,
            headers: {
              Authorization: `Bearer ${getToken() || ''}`,
              satoken: getToken() || '',
              'X-Farm-Id': getStoredActiveFarmId()
            }
          }),
          layers: name.includes(':') ? name : `${namespace}:${name}`,
          parameters: { ...defaultWmsParameters, STYLES: styleName },
          rectangle: coverageRectangle,
          tilingScheme: coverageTilingScheme
        })
      )
      viewer.scene.requestRender()
    })
  }

  return {
    getActiveLayer: () => activeLayer,
    switchLayerByName,
    removeActiveLayer
  }
}
