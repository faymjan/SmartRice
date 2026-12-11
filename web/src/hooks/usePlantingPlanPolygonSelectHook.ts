import type { Entity, Viewer } from 'cesium'
import { Color, HeightReference, PolygonHierarchy } from 'cesium'
import { ElMessage } from 'element-plus'
import {
  CesiumDrawManager,
  DrawGraphicType,
  type DrawCompletePayload
} from '@/components/ViewerMap/libs/cesium-draw'
import { parseGeoJsonTextToCartesianPositions } from '@/components/ViewerMap/libs/cesium-draw/geo-utils'
import EventBus, { EventType, type PlantingPlanShowSelectionGeomPayload } from '@/utils/event-bus'
import { appLogger } from '@/utils/logger'
import { setMapInteractionMode } from '@/hooks/useMapInteractionMode'

const SELECTION_LAYER = 'plantingPlanSelectionLayer'
const REPLAY_ENTITY_ID = 'planting-plan-selection-replay'

/**
 * 种植规划 · 多边形选区绘制与回显（基于 CesiumDrawManager）
 */
export function usePlantingPlanPolygonSelectHook(getViewer: () => Viewer | undefined) {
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
    replayEntity = manager.dataSource.entities.add({
      id: REPLAY_ENTITY_ID,
      polygon: {
        hierarchy: new PolygonHierarchy(positions),
        material: Color.fromCssColorString('#00d5ff').withAlpha(0.18),
        outline: true,
        outlineColor: Color.fromCssColorString('#e8fbff').withAlpha(0.95),
        outlineWidth: 2,
        heightReference: HeightReference.CLAMP_TO_GROUND
      }
    })
    viewer.scene.requestRender()
  }

  const handleShowSelectionGeom = (payload: PlantingPlanShowSelectionGeomPayload) => {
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

    EventBus.emit(EventType.PLANTING_PLAN_BOX_SELECT_RESULT, { geojson: payload.geojson })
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
    EventBus.on(EventType.PLANTING_PLAN_BOX_SELECT_START, startPolygonSelect)
    EventBus.on(EventType.PLANTING_PLAN_BOX_SELECT_CANCEL, cancelPolygonSelect)
    EventBus.on(EventType.PLANTING_PLAN_BOX_SELECT_CLEAR, clearPolygonSelect)
    EventBus.on(EventType.PLANTING_PLAN_SHOW_SELECTION_GEOM, handleShowSelectionGeom)
  }

  const unmount = () => {
    EventBus.off(EventType.PLANTING_PLAN_BOX_SELECT_START, startPolygonSelect)
    EventBus.off(EventType.PLANTING_PLAN_BOX_SELECT_CANCEL, cancelPolygonSelect)
    EventBus.off(EventType.PLANTING_PLAN_BOX_SELECT_CLEAR, clearPolygonSelect)
    EventBus.off(EventType.PLANTING_PLAN_SHOW_SELECTION_GEOM, handleShowSelectionGeom)
    clearPolygonSelect()
    try {
      drawManager?.destroy()
    } catch (e) {
      appLogger.warn('种植规划::polygonSelect destroy failed', e)
    }
    drawManager = null
    setMapInteractionMode('normal')
  }

  return { mount, unmount }
}
