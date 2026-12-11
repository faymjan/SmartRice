import { createPrescriptionDetailHook, type PrescriptionDetailHookApi } from './usePrescriptionDetailBase'

export type { PrescriptionDetailHookApi }

/** 无人机多光谱详情业务入口 */
export function usePrescriptionUavDetail(options?: { onRequestCloseOthers?: () => void }) {
  return createPrescriptionDetailHook({
    onRequestCloseOthers: options?.onRequestCloseOthers,
    enableMapLayer: true,
    enableDownloads: true
  })
}
