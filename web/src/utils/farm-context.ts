export const ACTIVE_FARM_STORAGE_KEY = 'SmartRice-ActiveFarmId'

export function getStoredActiveFarmId(): string {
  if (typeof localStorage === 'undefined') return ''
  return localStorage.getItem(ACTIVE_FARM_STORAGE_KEY) || ''
}
