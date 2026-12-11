import { onMounted, ref, watch, type Ref } from 'vue'
import { districtSearch, districtTree } from '@/api/geo/geo-service'
import type { PlantingPlanInputParams } from '@/api/business/planting-plan/types'
import {
  buildDistrictTreeOptions,
  findDistrictOptionById,
  formatLocationPath,
  resolveDistrictKeyByLocation,
  type DistrictTreeOption
} from '../utils/district-tree.util'

export const usePlantingPlanDistrictHook = (inputParams: Ref<PlantingPlanInputParams>) => {
  const loading = ref(false)
  const districtTreeOptions = ref<DistrictTreeOption[]>([])
  const selectedDistrictId = ref('')

  const syncKeyFromLocation = () => {
    const key = resolveDistrictKeyByLocation(
      districtTreeOptions.value,
      String(inputParams.value.location || '')
    )
    if (key) {
      selectedDistrictId.value = key
    }
  }

  const loadDistrictTree = async () => {
    loading.value = true
    try {
      const resp = await districtTree()
      districtTreeOptions.value = buildDistrictTreeOptions(Array.isArray(resp?.data) ? resp.data : [])
      syncKeyFromLocation()
    } catch {
      districtTreeOptions.value = []
    } finally {
      loading.value = false
    }
  }

  const applyDistrictCenter = async (code: string) => {
    try {
      const resp = await districtSearch({
        keyword: code,
        childLevel: 0,
        extensions: false
      })
      const lng = resp?.data?.center?.lng
      const lat = resp?.data?.center?.lat
      if (Number.isFinite(lng) && Number.isFinite(lat)) {
        inputParams.value.longitude = Number(lng)
        inputParams.value.latitude = Number(lat)
      }
    } catch {
      // 坐标更新失败不影响地点选择
    }
  }

  const handleDistrictChange = (id: string | undefined) => {
    if (!id) return
    const node = findDistrictOptionById(districtTreeOptions.value, id)
    if (!node) return

    inputParams.value.location = formatLocationPath(node.path)
    void applyDistrictCenter(node.code)
  }

  watch(
    () => inputParams.value.location,
    () => {
      if (!districtTreeOptions.value.length) return
      const key = resolveDistrictKeyByLocation(
        districtTreeOptions.value,
        String(inputParams.value.location || '')
      )
      if (key && key !== selectedDistrictId.value) {
        selectedDistrictId.value = key
      }
    }
  )

  onMounted(() => {
    void loadDistrictTree()
  })

  return {
    loading,
    districtTreeOptions,
    selectedDistrictId,
    handleDistrictChange,
    loadDistrictTree,
    syncKeyFromLocation
  }
}
