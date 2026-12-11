<template>
  <teleport to="body">
    <div
      v-if="visible"
      ref="menuRef"
      class="soil-field-map-context-menu pointer-events-auto"
      :style="{ left: `${x}px`, top: `${y}px` }"
      @contextmenu.prevent
    >
      <button type="button" class="menu-item" @click="emit('edit')">
        <el-icon class="menu-item__icon" :size="14"><Edit /></el-icon>
        <span>编辑</span>
      </button>
      <button type="button" class="menu-item menu-item--danger" @click="emit('delete')">
        <el-icon class="menu-item__icon" :size="14"><Delete /></el-icon>
        <span>删除</span>
      </button>
    </div>
  </teleport>
</template>

<script setup lang="ts">
import { Delete, Edit } from '@element-plus/icons-vue'
import { ref } from 'vue'

defineProps<{
  visible: boolean
  x: number
  y: number
  fieldId: string | null
  fieldName: string
}>()

const emit = defineEmits<{
  (e: 'edit'): void
  (e: 'delete'): void
  (e: 'close'): void
}>()

const menuRef = ref<HTMLElement | null>(null)

defineExpose({ menuRef })
</script>

<style scoped lang="scss">
.soil-field-map-context-menu {
  position: fixed;
  z-index: 100010;
  min-width: 112px;
  padding: 6px 0;
  border-radius: 8px;
  background: rgba(10, 28, 42, 0.94);
  border: 1px solid rgba(111, 201, 255, 0.38);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35), 0 0 16px rgba(71, 201, 255, 0.15);
  backdrop-filter: blur(6px);
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 9px 14px;
  border: none;
  background: transparent;
  color: #d7efff;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;

  &__icon {
    flex-shrink: 0;
    color: #7ec8f0;
    transition: color 0.15s ease;
  }

  &:hover {
    background: rgba(71, 201, 255, 0.12);
    color: #ffffff;

    .menu-item__icon {
      color: #b8e8ff;
    }
  }

  &--danger {
    color: #ffb4b4;

    .menu-item__icon {
      color: #ff8a8a;
    }

    &:hover {
      background: rgba(255, 96, 96, 0.14);
      color: #ffe0e0;

      .menu-item__icon {
        color: #ffc4c4;
      }
    }
  }
}
</style>
