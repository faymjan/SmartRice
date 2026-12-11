import { createPrescriptionDetailHook, type PrescriptionDetailHookApi } from './usePrescriptionDetailBase'

export type { PrescriptionDetailHookApi }

/** 卫星处方详情业务入口 */
export function usePrescriptionSatelliteDetail(options?: { onRequestCloseOthers?: () => void }) {
  return createPrescriptionDetailHook({
    onRequestCloseOthers: options?.onRequestCloseOthers,
    enableMapLayer: true,
    enableDownloads: true
  })
}
