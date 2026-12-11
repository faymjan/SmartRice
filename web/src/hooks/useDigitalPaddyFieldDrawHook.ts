import type { Entity, Viewer } from 'cesium'
import { ElMessage } from 'element-plus'
import {
  CesiumDrawManager,
  DrawGraphicType,
  type DrawCompletePayload,
  type DrawMode
} from '@/components/ViewerMap/libs/cesium-draw'
import EventBus, {
  EventType,
  type DigitalPaddyFieldDrawResultPayload,
  type DigitalPaddyFieldDrawStartPayload
} from '@/utils/event-bus'
import { appLogger } from '@/utils/logger'
import { setMapInteractionMode } from '@/hooks/useMapInteractionMode'

const DRAFT_LAYER = 'digitalPaddyFieldDraftLayer'

/**
 * 数字稻田 · 新增田块范围绘制（polygon）
 * 基于 CesiumDrawManager，经 EventBus 与 AddSoilFieldPanel 协作。
 */
export function useDigitalPaddyFieldDrawHook(getViewer: () => Viewer | undefined) {
  let drawManager: CesiumDrawManager | null = null
  let draftEntity: Entity | null = null

  const ensureManager = (): CesiumDrawManager | null => {
    const viewer = getViewer()
    if (!viewer) {
      ElMessage.warning('地图尚未就绪，请稍后再试')
      return null
    }
    if (!drawManager) {
      drawManager = new CesiumDrawManager(viewer, {
        layerName: DRAFT_LAYER,
        clampToGround: true,
        style: {
          polygon: {
            outline: true
          }
        }
      })
    }
    return drawManager
  }

  const removeDraftGraphics = () => {
    const manager = drawManager
    if (!manager) return
    manager.removeEntity(draftEntity)
    draftEntity = null
    getViewer()?.scene.requestRender()
  }

  const handleDrawComplete = (payload: DrawCompletePayload) => {
    if (payload.type !== DrawGraphicType.POLYGON) return
    removeDraftGraphics()
    draftEntity = payload.entity ?? null

    const result: DigitalPaddyFieldDrawResultPayload = {
      geojson: payload.geojson,
      geometryType: 'Polygon'
    }
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_DRAW_RESULT, result)
    setMapInteractionMode('normal')
    ElMessage.success('田块范围已绘制，可继续填写并提交')
  }

  const startPolygonDraw = (payload?: DigitalPaddyFieldDrawStartPayload) => {
    const manager = ensureManager()
    if (!manager) return

    if (manager.isDrawing) {
      manager.cancelDraw()
    }

    if (payload?.replace !== false) {
      removeDraftGraphics()
    }

    manager.startDraw(
      (payload?.mode ?? DrawGraphicType.POLYGON) as DrawMode,
      handleDrawComplete,
      (msg) => ElMessage.warning(msg)
    )
    setMapInteractionMode('field-drawing')
    ElMessage.info('请在地图上左键绘制顶点，右键结束（至少 3 个点）')
  }

  const cancelDraw = () => {
    drawManager?.cancelDraw()
    setMapInteractionMode('normal')
  }

  const clearDraft = () => {
    drawManager?.cancelDraw()
    removeDraftGraphics()
    drawManager?.clearAll()
    setMapInteractionMode('normal')
  }

  const mount = () => {
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_DRAW_START, startPolygonDraw)
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_DRAW_CANCEL, cancelDraw)
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR, clearDraft)
  }

  const unmount = () => {
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_DRAW_START, startPolygonDraw)
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_DRAW_CANCEL, cancelDraw)
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR, clearDraft)
    clearDraft()
    try {
      drawManager?.destroy()
    } catch (e) {
      appLogger.warn('数字稻田::fieldDraw destroy failed', e)
    }
    drawManager = null
    setMapInteractionMode('normal')
  }

  return { mount, unmount }
}
