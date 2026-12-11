import { ref } from 'vue'

export const isFullAreaPaddyPanelOpen = ref(false)

export const openFullAreaPaddyPanel = () => {
  isFullAreaPaddyPanelOpen.value = true
}

export const closeFullAreaPaddyPanel = () => {
  isFullAreaPaddyPanelOpen.value = false
}

export const toggleFullAreaPaddyPanel = () => {
  isFullAreaPaddyPanelOpen.value = !isFullAreaPaddyPanelOpen.value
}
