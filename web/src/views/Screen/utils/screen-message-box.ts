import { ElMessageBox, type ElMessageBoxOptions } from 'element-plus'

export const SCREEN_MESSAGE_BOX_CLASS = 'screen-message-box'

type ScreenConfirmOptions = Omit<ElMessageBoxOptions, 'customClass'>

/** 大屏地图页统一确认框（深色面板风格，teleport 至 body） */
export function screenMessageBoxConfirm(message: string, title = '提示', options?: ScreenConfirmOptions) {
  return ElMessageBox.confirm(message, title, {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    customClass: SCREEN_MESSAGE_BOX_CLASS,
    confirmButtonClass: 'screen-message-box-btn screen-message-box-btn--primary',
    cancelButtonClass: 'screen-message-box-btn screen-message-box-btn--default',
    ...options
  })
}
