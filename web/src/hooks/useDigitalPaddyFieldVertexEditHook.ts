import type { Viewer } from 'cesium'
import { ElMessage } from 'element-plus'
import {
  CesiumPolygonVertexEditor,
  parseGeoJsonTextToCartesianPositions
} from '@/components/ViewerMap/libs/cesium-draw'
import EventBus, {
  EventType,
  type DigitalPaddyFieldVertexEditPayload
} from '@/utils/event-bus'
import { appLogger } from '@/utils/logger'
import { getMapInteractionMode, setMapInteractionMode } from '@/hooks/useMapInteractionMode'

const VERTEX_EDIT_LAYER = 'digitalPaddyFieldVertexEditLayer'

/**
 * 数字稻田 · 编辑田块时地图顶点拖拽改范围。
 */
export function useDigitalPaddyFieldVertexEditHook(getViewer: () => Viewer | undefined) {
  let editor: CesiumPolygonVertexEditor | null = null

  const ensureEditor = (): CesiumPolygonVertexEditor | null => {
    const viewer = getViewer()
    if (!viewer) return null
    if (!editor) {
      editor = new CesiumPolygonVertexEditor(viewer, VERTEX_EDIT_LAYER)
    }
    return editor
  }

  const stopVertexEdit = () => {
    editor?.stop()
    if (getMapInteractionMode() === 'field-vertex-edit') {
      setMapInteractionMode('normal')
    }
  }

  const startVertexEdit = (payload: DigitalPaddyFieldVertexEditPayload) => {
    const geojson = String(payload?.geojson ?? '').trim()
    if (!geojson) {
      stopVertexEdit()
      return
    }

    const viewer = getViewer()
    if (!viewer) {
      ElMessage.warning('地图尚未就绪，请稍后再试')
      return
    }

    const positions = parseGeoJsonTextToCartesianPositions(geojson)
    if (!positions?.length) {
      appLogger.warn('数字稻田::顶点编辑::无法解析地块范围 GeoJSON')
      ElMessage.warning('当前地块范围无法解析，请使用绘制范围重新标绘')
      stopVertexEdit()
      return
    }

    const instance = ensureEditor()
    if (!instance) return

    instance.start(
      positions,
      (change) => {
        EventBus.emit(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_CHANGE, change)
      },
      {
        onWarning: (message) => ElMessage.warning(message)
      }
    )
    setMapInteractionMode('field-vertex-edit')
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR)
    ElMessage.info('拖动顶点调整范围；边线单击插入顶点；顶点右键删除')
  }

  const mount = () => {
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_START, startVertexEdit)
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP, stopVertexEdit)
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_DRAW_START, stopVertexEdit)
  }

  const unmount = () => {
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_START, startVertexEdit)
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP, stopVertexEdit)
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_DRAW_START, stopVertexEdit)
    try {
      editor?.destroy()
    } catch (e) {
      appLogger.warn('数字稻田::vertexEdit destroy failed', e)
    }
    editor = null
    if (getMapInteractionMode() === 'field-vertex-edit') {
      setMapInteractionMode('normal')
    }
  }

  return { mount, unmount }
}
