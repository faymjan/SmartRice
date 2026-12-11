import type { Cartesian3, Viewer } from 'cesium'

/** 大屏沙盘 Cesium Viewer（ScreenMainContent 注册，子页面只读） */
let screenViewer: Viewer | undefined

/** 田块详情弹窗锚点（世界坐标，plain 存储） */
let fieldPopupAnchor: Cartesian3 | undefined

/** 田块中心点边界 [west, south, east, north]，供底图切换时定位到田块 */
let fieldCenterBounds: [number, number, number, number] | undefined

export function useScreenCesiumViewer() {
  const setScreenViewer = (viewer: Viewer | undefined) => {
    screenViewer = viewer
  }

  const getScreenViewer = () => screenViewer

  const setFieldPopupAnchor = (anchor: Cartesian3 | undefined) => {
    fieldPopupAnchor = anchor
  }

  const getFieldPopupAnchor = () => fieldPopupAnchor

  const setFieldCenterBounds = (bounds: [number, number, number, number] | undefined) => {
    fieldCenterBounds = bounds
  }

  const getFieldCenterBounds = () => fieldCenterBounds

  return {
    setScreenViewer,
    getScreenViewer,
    setFieldPopupAnchor,
    getFieldPopupAnchor,
    setFieldCenterBounds,
    getFieldCenterBounds
  }
}
