import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getAuthorizedFarms } from '@/api/business/farm'
import type { AuthorizedFarm } from '@/api/business/farm/types'
import EventBus, { EventType } from '@/utils/event-bus'
import { ACTIVE_FARM_STORAGE_KEY } from '@/utils/farm-context'

export const useFarmStore = defineStore('farm', () => {
  const farms = ref<AuthorizedFarm[]>([])
  const activeFarmId = ref<string>(localStorage.getItem(ACTIVE_FARM_STORAGE_KEY) || '')
  const loading = ref(false)
  const initialized = ref(false)
  const activeFarm = computed(() => farms.value.find((farm) => String(farm.id) === activeFarmId.value) || null)

  async function initialize(force = false) {
    if (loading.value || (initialized.value && !force)) return
    loading.value = true
    try {
      const response = await getAuthorizedFarms()
      farms.value = Array.isArray(response.data) ? response.data : []
      const authorizedIds = new Set(farms.value.map((farm) => String(farm.id)))
      let next = authorizedIds.has(activeFarmId.value) ? activeFarmId.value : ''
      if (!next && farms.value.length) next = String(farms.value[0].id)
      setActiveFarm(next, false)
      initialized.value = true
    } finally {
      loading.value = false
    }
  }

  function setActiveFarm(farmId: string, notify = true) {
    const next = String(farmId || '')
    if (next && !farms.value.some((farm) => String(farm.id) === next)) {
      throw new Error('Selected Farm is not authorized')
    }
    const previousFarmId = activeFarmId.value
    activeFarmId.value = next
    if (next) localStorage.setItem(ACTIVE_FARM_STORAGE_KEY, next)
    else localStorage.removeItem(ACTIVE_FARM_STORAGE_KEY)
    if (notify && previousFarmId !== next) {
      EventBus.emit(EventType.ACTIVE_FARM_CHANGED, { previousFarmId, farmId: next })
    }
  }

  function clear() {
    farms.value = []
    initialized.value = false
    setActiveFarm('', true)
  }

  return { farms, activeFarmId, activeFarm, loading, initialized, initialize, setActiveFarm, clear }
})

export { ACTIVE_FARM_STORAGE_KEY }
