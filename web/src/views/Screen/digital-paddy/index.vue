<template>

  <div class="common-page-wrapper flex h-full w-full justify-between text-white">

    <div v-if="showFarmContextNotice" class="farm-context-notice pointer-events-none" role="status">
      <div class="farm-context-notice__title">需要农场业务上下文</div>
      <div class="farm-context-notice__description">
        当前账号需要农场授权才能访问生产经营数据。
      </div>
    </div>

    <div class="left left-panel relative flex min-h-0 flex-1 items-stretch pointer-events-none">

      <transition

        enter-active-class="animate__animated animate__faster animate__slideInLeft"

        leave-active-class="animate__animated animate__faster animate__slideOutLeft"

      >

        <AddSoilFieldPanel

          v-if="addSoilFieldVisible"

          v-model:visible="addSoilFieldVisible"

          :field-id="editFieldId"

          class="h-full min-h-0 shrink-0 z-[9999]"

          @close="editFieldId = null"

        />

      </transition>



      <cesium-map-tools

        class="map-tools-wrap pointer-events-auto absolute bottom-1 left-2 z-10"

        :get-viewer="getScreenViewer"

      />




    </div>



    <ScreenCollapsiblePanel

      class="digital-field-sidebar"

      v-model:expanded="rightPanelExpanded"

      side="right"

      :width="SCREEN_SIDE_PANEL_WIDTH"

      panel-class="right-panel pointer-events-auto flex h-full flex-col gap-3 overflow-hidden p-3"

    >

      <RegionInfoPanel />

      <FieldInfoPanel class="min-h-0 flex-1" @add-field="handleAddField" />

      <RiceGrowthTimelinePanel />

    </ScreenCollapsiblePanel>

  </div>

</template>



<script setup lang="ts">

import 'animate.css'

import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import EventBus, { EventType, type DigitalPaddyFieldEditPayload } from '@/utils/event-bus'
import { useFarmStore } from '@/store/modules/farm'

import CesiumMapTools from '@/components/CesiumMapTools/index.vue'

import ScreenCollapsiblePanel from '@/components/ScreenCollapsiblePanel/index.vue'

import { SCREEN_SIDE_PANEL_WIDTH } from '@/views/Screen/constants/panel-layout'

import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer'

import AddSoilFieldPanel from './AddSoilFieldPanel.vue'

import FieldInfoPanel from './FieldInfoPanel.vue'


import RiceGrowthTimelinePanel from './RiceGrowthTimelinePanel.vue'

import RegionInfoPanel from './RegionInfoPanel.vue'



const addSoilFieldVisible = ref(false)

const editFieldId = ref<string | null>(null)


const rightPanelExpanded = ref(true)
const farmStore = useFarmStore()
const showFarmContextNotice = computed(() => farmStore.initialized && !farmStore.activeFarmId)

const { getScreenViewer } = useScreenCesiumViewer()

const handleAddField = () => {
  editFieldId.value = null
  addSoilFieldVisible.value = true
}

const handleFieldEdit = (payload: DigitalPaddyFieldEditPayload) => {
  editFieldId.value = payload.fieldId
  addSoilFieldVisible.value = true
}

onMounted(() => {
  EventBus.on(EventType.DIGITAL_PADDY_FIELD_EDIT, handleFieldEdit)
  if (!farmStore.initialized) void farmStore.initialize().catch(() => undefined)
})

onBeforeUnmount(() => {
  EventBus.off(EventType.DIGITAL_PADDY_FIELD_EDIT, handleFieldEdit)
})

</script>



<style lang="scss" scoped>

.common-page-wrapper {

  .farm-context-notice {
    position: absolute;
    top: 1rem;
    left: 50%;
    z-index: 30;
    width: min(34rem, calc(100% - 3rem));
    transform: translateX(-50%);
    border: 1px solid rgba(251, 191, 36, 0.42);
    border-radius: 0.75rem;
    background: rgba(20, 31, 42, 0.92);
    box-shadow: 0 0.75rem 2rem rgba(0, 0, 0, 0.28);
    padding: 0.75rem 1rem;
    backdrop-filter: blur(10px);
  }

  .farm-context-notice__title {
    color: #fcd34d;
    font-size: 0.95rem;
    font-weight: 600;
  }

  .farm-context-notice__description {
    margin-top: 0.25rem;
    color: rgba(255, 255, 255, 0.84);
    font-size: 0.8rem;
    line-height: 1.5;
  }

  .left-panel :deep(.panel-title),

  .right-panel :deep(.panel-title) {

    text-shadow: 0 0 8px rgba(124, 197, 235, 0.4);

  }

}

@media (max-width: 640px) {
  .common-page-wrapper {
    position: relative;

    .left-panel {
      position: static;
    }

    .digital-field-sidebar {
      height: calc(100% - 60px);

      &:not(.is-collapsed) {
        width: calc(100% - 24px);
      }

      :deep(.screen-collapsible-panel__content) {
        width: 100% !important;
        max-width: 100% !important;
      }
    }

    .map-tools-wrap {
      max-width: calc(100vw - 16px);

      :deep(> div:first-child) {
        flex-direction: column-reverse;
        align-items: flex-start;
      }

      :deep(.map-toolbar) {
        flex-direction: row;
        max-width: calc(100vw - 16px);
        overflow-x: auto;
        scrollbar-width: thin;
      }

      :deep(.map-toolbar__btn) {
        flex: 0 0 44px;
      }
    }
  }
}
</style>

