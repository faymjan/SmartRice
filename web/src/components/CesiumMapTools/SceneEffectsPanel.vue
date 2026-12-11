<template>
  <div class="scene-effects-panel w-[220px] overflow-hidden rounded-[10px]">
    <div class="scene-effects-panel__header">
      <span>场景特效</span>
      <button
        type="button"
        class="scene-effects-panel__close"
        aria-label="关闭场景特效面板"
        @mousedown.stop.prevent
        @click.stop.prevent="handleClose"
      >
        <i class="fas fa-xmark"></i>
      </button>
    </div>
    <div class="scene-effects-panel__body app-scrollbar">
      <button
        v-for="_effect in effects"
        :key="_effect.id"
        type="button"
        class="scene-effects-panel__item"
        :class="{ 'is-active': _effect.active }"
        @click="handleToggle(_effect.id)"
      >
        <i :class="_effect.iconClass"></i>
        <span>{{ _effect.label }}</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Viewer } from "cesium";
import { useSceneEffectsHook } from "./useSceneEffectsHook";

interface IProps {
  getViewer?: () => Viewer | undefined;
}

const props = defineProps<IProps>();
const emit = defineEmits<{
  close: [];
}>();

const { effects, handleToggle } = useSceneEffectsHook({
  getViewer: props.getViewer
});

const handleClose = () => {
  window.setTimeout(() => {
    emit("close");
  }, 0);
};
</script>

<style scoped lang="scss">
.scene-effects-panel {
  background: rgba(12, 28, 42, 0.9);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(64, 158, 255, 0.6);
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(64, 158, 255, 0.3),
    inset 0 0 20px rgba(64, 158, 255, 0.08);

  &__header {
    height: 42px;
    padding: 0 10px 0 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: rgba(230, 240, 255, 0.95);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.04em;
    border-bottom: 1px solid rgba(64, 158, 255, 0.28);
    text-shadow: 0 0 6px rgba(64, 158, 255, 0.35);
  }

  &__close {
    width: 24px;
    height: 24px;
    border: 0;
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.85);
    background: transparent;
    cursor: pointer;
    transition: background-color 150ms ease, color 150ms ease;
    &:hover {
      background: rgba(64, 158, 255, 0.16);
      color: #ffffff;
    }
  }

  &__body {
    padding: 8px;
    max-height: 340px;
    overflow-y: auto;
  }

  &__item {
    width: 100%;
    border: 0;
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.95);
    background: transparent;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    cursor: pointer;
    transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
    border: 1px solid transparent;
    margin-bottom: 4px;

    i {
      width: 14px;
      text-align: center;
      color: rgba(190, 220, 255, 0.95);
    }

    span {
      font-size: 14px;
      line-height: 1.25;
    }

    &:hover {
      background: rgba(64, 158, 255, 0.15);
      border-color: rgba(64, 158, 255, 0.38);
    }

    &.is-active {
      background: rgba(64, 158, 255, 0.22);
      border-color: rgba(64, 158, 255, 0.65);
      color: #ffffff;
      box-shadow: inset 0 0 10px rgba(64, 158, 255, 0.2);
    }
  }
}
</style>

