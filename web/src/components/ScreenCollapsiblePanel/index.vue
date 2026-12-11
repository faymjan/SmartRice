<template>
  <div
    class="screen-collapsible-panel pointer-events-none"
    :class="[
      `screen-collapsible-panel--${side}`,
      { 'is-collapsed': !expanded, 'is-absolute': absolute }
    ]"
    :style="wrapperStyle"
  >
    <transition
      :enter-active-class="enterActiveClass"
      :leave-active-class="leaveActiveClass"
    >
      <div
        v-if="expanded"
        class="screen-collapsible-panel__content pointer-events-auto"
        :class="panelClass"
        :style="contentStyle"
      >
        <slot />
      </div>
    </transition>

    <button
      type="button"
      class="screen-collapsible-panel__toggle pointer-events-auto"
      :class="{ 'is-bottom': toggleAlign === 'bottom' }"
      :aria-label="expanded ? '收起面板' : '展开面板'"
      @click="toggleExpanded"
    >
      <i :class="chevronIconClass" />
    </button>
  </div>
</template>

<script setup lang="ts">
import 'animate.css'
import { computed } from 'vue'

type PanelSide = 'left' | 'right'

const props = withDefaults(
  defineProps<{
    side?: PanelSide
    /** 面板宽度（px） */
    width?: number
    /** 面板内容额外 class */
    panelClass?: string | Record<string, boolean> | Array<string | Record<string, boolean>>
    /** 绝对定位（用于数字稻田图例等） */
    absolute?: boolean
    /** 伸缩按钮垂直对齐：center 居中 / bottom 靠下（图例面板） */
    toggleAlign?: 'center' | 'bottom'
  }>(),
  {
    side: 'left',
    width: 400,
    panelClass: '',
    absolute: false,
    toggleAlign: 'center'
  }
)

const expanded = defineModel<boolean>('expanded', { default: true })

const contentStyle = computed(() => ({
  width: `${props.width}px`,
  maxWidth: `${props.width}px`
}))

const wrapperStyle = computed(() => {
  if (!props.absolute) return undefined
  return { width: expanded.value ? `${props.width}px` : '0px' }
})

const enterActiveClass = computed(() =>
  props.side === 'left'
    ? 'animate__animated animate__faster animate__slideInLeft'
    : 'animate__animated animate__faster animate__slideInRight'
)

const leaveActiveClass = computed(() =>
  props.side === 'left'
    ? 'animate__animated animate__faster animate__slideOutLeft'
    : 'animate__animated animate__faster animate__slideOutRight'
)

const chevronIconClass = computed(() => {
  if (props.side === 'left') {
    return expanded.value ? 'fas fa-chevron-left' : 'fas fa-chevron-right'
  }
  return expanded.value ? 'fas fa-chevron-right' : 'fas fa-chevron-left'
})

const toggleExpanded = () => {
  expanded.value = !expanded.value
}
</script>

<style scoped lang="scss">
.screen-collapsible-panel {
  position: relative;
  display: flex;
  height: 100%;
  flex-shrink: 0;
  min-height: 0;

  &.is-absolute {
    position: absolute;
    height: auto;
    min-height: 0;
    overflow: visible;
  }

  &__content {
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }

  &__toggle {
    position: absolute;
    top: 50%;
    z-index: 31;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 14px;
    height: 52px;
    margin: 0;
    padding: 0;
    border: 1px solid rgba(124, 197, 235, 0.38);
    background: rgba(12, 28, 42, 0.82);
    color: #d8e8f5;
    font-size: 10px;
    line-height: 1;
    cursor: pointer;
    transform: translateY(-50%);
    transition:
      background 0.2s ease,
      border-color 0.2s ease,
      color 0.2s ease;

    &:hover {
      background: rgba(20, 46, 63, 0.95);
      border-color: rgba(150, 218, 252, 0.55);
      color: #f0f8ff;
    }

    &.is-bottom {
      top: auto;
      bottom: 12px;
      transform: none;
    }
  }

  &--left {
    .screen-collapsible-panel__toggle {
      right: -14px;
      border-radius: 0 6px 6px 0;
    }

    &.is-collapsed .screen-collapsible-panel__toggle {
      left: 0;
      right: auto;
    }

    /* 绝对定位图例：收起后保留在面板原位置，避免被左侧工具栏遮挡 */
    &.is-absolute.is-collapsed .screen-collapsible-panel__toggle {
      left: auto;
      right: -14px;
    }
  }

  &--right {
    .screen-collapsible-panel__toggle {
      left: -14px;
      border-radius: 6px 0 0 6px;
    }

    &.is-collapsed .screen-collapsible-panel__toggle {
      right: 0;
      left: auto;
    }
  }
}
</style>
