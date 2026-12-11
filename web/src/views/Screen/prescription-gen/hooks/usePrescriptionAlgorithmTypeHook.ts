import { computed, toRefs } from 'vue'
import { useDict } from '@/utils/dict'
import type { PrescriptionAlgorithmMode } from '@/api/business/prescription-task/types'

export const PRESCRIPTION_ALGORITHM_DICT_TYPE = 'sys_prescription_gen_algorithm_type'

export function usePrescriptionAlgorithmTypeDict() {
  const { sys_prescription_gen_algorithm_type } = toRefs(useDict(PRESCRIPTION_ALGORITHM_DICT_TYPE))

  const algorithmModeOptions = computed<Array<{ value: PrescriptionAlgorithmMode; label: string }>>(() =>
    (sys_prescription_gen_algorithm_type.value || [])
      .map((item: { value?: string; label?: string }) => ({
        value: String(item.value) as PrescriptionAlgorithmMode,
        label: item.label || String(item.value)
      }))
      .filter((item) => Boolean(item.value))
  )

  const resolveAlgorithmModeLabel = (mode?: string) => {
    if (!mode) return '-'
    const opt = (sys_prescription_gen_algorithm_type.value || []).find(
      (item: { value?: string }) => String(item.value) === String(mode)
    )
    return opt?.label || mode
  }

  return {
    sys_prescription_gen_algorithm_type,
    algorithmModeOptions,
    resolveAlgorithmModeLabel
  }
}
