import type { Entity, Viewer } from 'cesium'
import { Cartesian3, Color, HeightReference, PolygonHierarchy } from 'cesium'
import { ElMessage } from 'element-plus'
import {
  CesiumDrawManager,
  DrawGraphicType,
  type DrawCompletePayload
} from '@/components/ViewerMap/libs/cesium-draw'
import { parseGeoJsonTextToCartesianPositions } from '@/components/ViewerMap/libs/cesium-draw/geo-utils'
import EventBus, {
  EventType,
  type PrescriptionShowSelectionGeomPayload
} from '@/utils/event-bus'
import { appLogger } from '@/utils/logger'
import { setMapInteractionMode } from '@/hooks/useMapInteractionMode'

const SELECTION_LAYER = 'prescriptionAoiSelectLayer'
const REPLAY_ENTITY_ID = 'prescription-aoi-selection-replay'

/**
 * 处方生成 · 多边形选区绘制与回显（交互与种植方案绘制选区对齐）
 */
export function usePrescriptionAoiBoxSelectHook(getViewer: () => Viewer | undefined) {
  let drawManager: CesiumDrawManager | null = null
  let selectionEntity: Entity | null = null
  let replayEntity: Entity | null = null

  const ensureManager = (): CesiumDrawManager | null => {
    const viewer = getViewer()
    if (!viewer) {
      ElMessage.warning('地图尚未就绪，请稍后再试')
      return null
    }
    if (!drawManager) {
      drawManager = new CesiumDrawManager(viewer, {
        layerName: SELECTION_LAYER,
        clampToGround: true,
        style: {
          point: {
            pixelSize: 7,
            color: Color.fromCssColorString('#00d5ff'),
            outlineColor: Color.WHITE,
            outlineWidth: 2
          },
          polygon: {
            material: Color.fromCssColorString('#00d5ff').withAlpha(0.18),
            outline: true,
            outlineColor: Color.fromCssColorString('#e8fbff').withAlpha(0.95),
            outlineWidth: 2
          }
        }
      })
    }
    return drawManager
  }

  const removeSelectionEntity = () => {
    const manager = drawManager
    if (!manager) return
    manager.removeEntity(selectionEntity)
    selectionEntity = null
    getViewer()?.scene.requestRender()
  }

  const removeReplayEntity = () => {
    const manager = drawManager
    if (!manager || !replayEntity) return
    manager.removeEntity(replayEntity)
    replayEntity = null
    getViewer()?.scene.requestRender()
  }

  const showReplayPolygon = (geojson: string) => {
    const manager = ensureManager()
    const viewer = getViewer()
    if (!manager || !viewer) return

    const positions = parseGeoJsonTextToCartesianPositions(geojson)
    if (!positions?.length) return

    removeReplayEntity()
    // 贴地 Polygon 的 outline 在多数 WebGL 场景下不可见；用 polyline 画边框
    const first = positions[0]
    const last = positions[positions.length - 1]
    const ring = Cartesian3.equals(first, last) ? positions : [...positions, first]

    replayEntity = manager.dataSource.entities.add({
      id: REPLAY_ENTITY_ID,
      polygon: {
        hierarchy: new PolygonHierarchy(positions),
        material: Color.fromCssColorString('#00d5ff').withAlpha(0.16),
        outline: false,
        heightReference: HeightReference.CLAMP_TO_GROUND
      },
      polyline: {
        positions: ring,
        width: 3,
        material: Color.fromCssColorString('#e8fbff').withAlpha(0.98),
        clampToGround: true
      }
    })
    viewer.scene.requestRender()
  }

  const handleShowSelectionGeom = (payload: PrescriptionShowSelectionGeomPayload) => {
    removeSelectionEntity()
    removeReplayEntity()
    const geojson = payload?.geojson
    if (geojson) {
      showReplayPolygon(geojson)
    }
  }

  const handleDrawComplete = (payload: DrawCompletePayload) => {
    if (payload.type !== DrawGraphicType.POLYGON) return
    removeReplayEntity()
    removeSelectionEntity()
    selectionEntity = payload.entity ?? null

    EventBus.emit(EventType.PRESCRIPTION_AOI_BOX_SELECT_RESULT, { geojson: payload.geojson })
    setMapInteractionMode('normal')
  }

  const startPolygonSelect = () => {
    const manager = ensureManager()
    if (!manager) return

    if (manager.isDrawing) {
      manager.cancelDraw()
    }
    removeSelectionEntity()
    removeReplayEntity()

    manager.startDraw(
      DrawGraphicType.POLYGON,
      handleDrawComplete,
      (msg) => ElMessage.warning(msg)
    )
    setMapInteractionMode('field-drawing')
    ElMessage.info('请在地图上左键绘制顶点，右键结束（至少 3 个点）')
  }

  const cancelPolygonSelect = () => {
    drawManager?.cancelDraw()
    setMapInteractionMode('normal')
  }

  const clearPolygonSelect = () => {
    drawManager?.cancelDraw()
    removeSelectionEntity()
    removeReplayEntity()
    drawManager?.clearAll()
    setMapInteractionMode('normal')
  }

  const mount = () => {
    EventBus.on(EventType.PRESCRIPTION_AOI_BOX_SELECT_START, startPolygonSelect)
    EventBus.on(EventType.PRESCRIPTION_AOI_BOX_SELECT_CANCEL, cancelPolygonSelect)
    EventBus.on(EventType.PRESCRIPTION_AOI_SELECT_CLEAR, clearPolygonSelect)
    EventBus.on(EventType.PRESCRIPTION_SHOW_SELECTION_GEOM, handleShowSelectionGeom)
  }

  const unmount = () => {
    EventBus.off(EventType.PRESCRIPTION_AOI_BOX_SELECT_START, startPolygonSelect)
    EventBus.off(EventType.PRESCRIPTION_AOI_BOX_SELECT_CANCEL, cancelPolygonSelect)
    EventBus.off(EventType.PRESCRIPTION_AOI_SELECT_CLEAR, clearPolygonSelect)
    EventBus.off(EventType.PRESCRIPTION_SHOW_SELECTION_GEOM, handleShowSelectionGeom)
    clearPolygonSelect()
    try {
      drawManager?.destroy()
    } catch (e) {
      appLogger.warn('处方生成::polygonSelect destroy failed', e)
    }
    drawManager = null
    setMapInteractionMode('normal')
  }

  return { mount, unmount }
}
