import type { Viewer } from 'cesium'
import {
  CesiumDrawManager,
  type CesiumDrawManagerOptions,
  type DrawCompleteCallback,
  type DrawMode
} from '@/components/ViewerMap/libs/cesium-draw'

/**
 * 按 Viewer 复用 CesiumDrawManager 实例（point / polyline / polygon 标绘）。
 */
export function useCesiumDrawHook(getViewer: () => Viewer | undefined, options?: CesiumDrawManagerOptions) {
  let manager: CesiumDrawManager | null = null

  const ensureManager = (): CesiumDrawManager | null => {
    const viewer = getViewer()
    if (!viewer) return null
    if (!manager) {
      manager = new CesiumDrawManager(viewer, options)
    }
    return manager
  }

  const startDraw = (
    mode: DrawMode,
    onComplete: DrawCompleteCallback,
    onAbort?: (message: string) => void
  ) => {
    const m = ensureManager()
    if (!m) return false
    m.startDraw(mode, onComplete, onAbort)
    return true
  }

  const cancelDraw = () => {
    manager?.cancelDraw()
  }

  const clearAll = () => {
    manager?.clearAll()
  }

  const destroy = () => {
    manager?.destroy()
    manager = null
  }

  return {
    ensureManager,
    startDraw,
    cancelDraw,
    clearAll,
    destroy,
    get isDrawing() {
      return manager?.isDrawing ?? false
    }
  }
}
