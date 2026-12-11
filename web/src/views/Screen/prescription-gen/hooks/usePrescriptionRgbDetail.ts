import { createPrescriptionDetailHook, type PrescriptionDetailHookApi } from './usePrescriptionDetailBase'

export type { PrescriptionDetailHookApi }

/** RGB 成功/生成中详情业务入口 */
export function usePrescriptionRgbDetail(options?: { onRequestCloseOthers?: () => void }) {
  return createPrescriptionDetailHook({
    onRequestCloseOthers: options?.onRequestCloseOthers,
    enableMapLayer: true,
    enableDownloads: true
  })
}
