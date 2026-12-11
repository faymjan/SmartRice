import type { PrescriptionAlgorithmMode, PrescriptionInputParams } from '@/api/business/prescription-task/types'

export const FERTILIZER_TYPE_OPTIONS = [
  { value: 'urea', label: '尿素 (46% 氮)', nitrogenPercent: 46 },
  { value: 'ammonium_bicarbonate', label: '碳酸氢铵 (17% 氮)', nitrogenPercent: 17 },
  { value: 'custom', label: '自定义肥料', nitrogenPercent: null }
]

export const defaultInputParams = (): PrescriptionInputParams => ({
  fertilizerType: 'urea',
  nitrogenPercent: 46,
  ns: 100,
  dat: 30,
  rProduct: 15,
  cropType: 'rice',
  dateStart: '',
  dateEnd: '',
  maxCloudCover: 15,
  targetFertilizationDate: '',
  maxSceneAgeDays: 10,
  qualitativeCloudThreshold: 25,
  uploadMode: 'multi_band',
  levels: 5,
  classificationMode: 'quantile',
  vegIndexMode: 'auto',
  bandOrder: 'AUTO',
  regionCode: ''
})

export const TASK_STATUS_MAP: Record<string, { label: string; type: '' | 'success' | 'warning' | 'info' | 'danger' }> = {
  draft: { label: '草稿', type: 'info' },
  scene_ready: { label: '已检索影像', type: 'info' },
  running: { label: '生成中', type: 'warning' },
  success: { label: '成功', type: 'success' },
  failed: { label: '失败', type: 'danger' },
  cancelled: { label: '已取消', type: 'info' }
}

export const isUploadMode = (mode: PrescriptionAlgorithmMode) => mode === 'rgb' || mode === 'uav_multispectral'

export const isSatelliteMode = (mode: PrescriptionAlgorithmMode) => mode === 'satellite'

export const isRgbMode = (mode: PrescriptionAlgorithmMode) => mode === 'rgb'

export const isUavMode = (mode: PrescriptionAlgorithmMode) => mode === 'uav_multispectral'

/** 与 BusiAlgorithmFacade 对齐：RGB / 卫星 / UAV 均已消息化开放 */
export const isModeSupportedInP0 = (mode: PrescriptionAlgorithmMode) =>
  mode === 'rgb' || mode === 'satellite' || mode === 'uav_multispectral'

/** @deprecated 历史暂缓文案；P0 已开放 UAV，保留常量避免旧引用编译失败 */
export const BUSI_UAV_DEFER_MESSAGE = '当前算法模式暂未开放'

/** @deprecated 兼容旧引用 */
export const BUSI_RGB_ONLY_MESSAGE = BUSI_UAV_DEFER_MESSAGE

export const UAV_SINGLE_BAND_ROLES = ['image_r', 'image_g', 'image_re', 'image_nir'] as const
export type UavBandFileRole = (typeof UAV_SINGLE_BAND_ROLES)[number]

export const UAV_BAND_ROLE_LABELS: Record<UavBandFileRole, string> = {
  image_r: 'R 波段',
  image_g: 'G 波段',
  image_re: 'RE 红边',
  image_nir: 'NIR 近红外'
}

/** 本地分片上传单片大小（与后端 rice-algorithms.prescription.chunk-part-size 对齐） */
export const RGB_CHUNK_DEFAULT_PART_SIZE = 16 * 1024 * 1024
