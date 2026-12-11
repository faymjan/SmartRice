import { readonly, ref } from 'vue'

/** 大屏地图交互模式：绘制/框选/顶点编辑时禁用田块点选与右键菜单 */
export type MapInteractionMode = 'normal' | 'field-drawing' | 'field-vertex-edit' | 'box-select'

const modeRef = ref<MapInteractionMode>('normal')

export function setMapInteractionMode(mode: MapInteractionMode) {
  modeRef.value = mode
}

export function getMapInteractionMode(): MapInteractionMode {
  return modeRef.value
}

/** 是否允许田块左键点选、右键菜单等常规交互 */
export function isFieldMapInteractionEnabled(): boolean {
  return modeRef.value === 'normal'
}

export function useMapInteractionMode() {
  return {
    mode: readonly(modeRef),
    setMapInteractionMode,
    isFieldMapInteractionEnabled
  }
}
