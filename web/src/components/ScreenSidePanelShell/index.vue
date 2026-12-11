<template>
    <section class="screen-side-panel-shell" :class="containerClass" :style="cssVars">
      <div
        v-if="showHeader && $slots.header"
        class="screen-side-panel-shell__header"
        :class="headerClass"
      >
        <slot name="header" />
      </div>
      <div class="screen-side-panel-shell__content" :class="contentClass">
        <slot name="content" />
      </div>
    </section>
  </template>
  
  <script setup lang="ts">
  import { computed } from 'vue'
  import type { CSSProperties } from 'vue'
  import type { HTMLAttributes } from 'vue'
  
  interface Props {
    showHeader?: boolean
    containerClass?: HTMLAttributes['class']
    headerClass?: HTMLAttributes['class']
    contentClass?: HTMLAttributes['class']
    cornerSize?: string
    cornerBorderColor?: string
    panelShadow?: string
    panelHoverShadow?: string
    panelHoverBorderColor?: string
    headerDividerGradient?: string
  }
  
  const props = withDefaults(defineProps<Props>(), {
    showHeader: true,
    containerClass: '',
    headerClass: '',
    contentClass: '',
    cornerSize: '16px',
    cornerBorderColor: 'rgba(124, 197, 235, 0.78)',
    panelShadow: 'inset 0 0 18px rgba(82, 151, 187, 0.24), 0 6px 20px rgba(0, 0, 0, 0.28)',
    panelHoverShadow: 'inset 0 0 22px rgba(104, 183, 224, 0.3), 0 8px 24px rgba(0, 0, 0, 0.3)',
    panelHoverBorderColor: 'rgba(124, 197, 235, 0.92)',
    headerDividerGradient: 'linear-gradient(90deg, transparent 0%, rgba(124, 197, 235, 0.85) 30%, rgba(124, 197, 235, 0.85) 70%, transparent 100%)'
  })
  
  const cssVars = computed<CSSProperties>(() => ({
    '--ssp-corner-size': props.cornerSize,
    '--ssp-corner-border-color': props.cornerBorderColor,
    '--ssp-panel-shadow': props.panelShadow,
    '--ssp-panel-hover-shadow': props.panelHoverShadow,
    '--ssp-panel-hover-border-color': props.panelHoverBorderColor,
    '--ssp-header-divider-gradient': props.headerDividerGradient
  }))
  </script>
  
  <style scoped lang="scss">
  .screen-side-panel-shell {
    position: relative;
    backdrop-filter: blur(10px);
    box-shadow: var(--ssp-panel-shadow);
    transition: box-shadow 0.2s ease, border-color 0.2s ease;
  
    &:hover {
      border-color: var(--ssp-panel-hover-border-color);
      box-shadow: var(--ssp-panel-hover-shadow);
    }
  
    &::before,
    &::after {
      content: '';
      position: absolute;
      width: var(--ssp-corner-size);
      height: var(--ssp-corner-size);
      border: 2px solid var(--ssp-corner-border-color);
      pointer-events: none;
      z-index: 1;
    }
  
    &::before {
      left: 0;
      top: 0;
      border-right: none;
      border-bottom: none;
    }
  
    &::after {
      right: 0;
      bottom: 0;
      border-left: none;
      border-top: none;
    }
  }
  
  .screen-side-panel-shell__header {
    position: relative;
  
    &::after {
      content: '';
      position: absolute;
      bottom: 0;
      left: 0;
      width: 100%;
      height: 1px;
      background: var(--ssp-header-divider-gradient);
    }
  }
  
  .screen-side-panel-shell__content {
    min-height: 0;
  }
  </style>
  
  