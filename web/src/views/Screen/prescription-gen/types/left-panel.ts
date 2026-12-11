import type { PrescriptionAlgorithmMode } from '@/api/business/prescription-task/types'

/** 左栏互斥模式：同一时刻只开新增或某一个算法详情 */
export type PrescriptionLeftPanelMode = 'none' | 'create' | 'detail'

export type PrescriptionDetailAlgorithm = Extract<
  PrescriptionAlgorithmMode,
  'rgb' | 'satellite' | 'uav_multispectral'
>

export function resolveDetailAlgorithm(
  mode?: string | null
): PrescriptionDetailAlgorithm {
  if (mode === 'rgb') return 'rgb'
  if (mode === 'uav_multispectral') return 'uav_multispectral'
  return 'satellite'
}
