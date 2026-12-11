<template>
  <header class="app-header" :class="{ scrolled: isScrolled }">
    <div class="container flex-between">
      <!-- Logo -->
      <div class="logo">
        <!-- <el-icon :size="24">
          <Aim />
        </el-icon> -->
        <i class="fas fa-globe-americas"></i>
        <RouterLink to="/" class="logo-text">农业水稻种植智能体应用</RouterLink>
      </div>

      <!-- 右侧操作区 -->
      <div class="header-actions flex-center gap-4">

        <!-- 未登录：显示登录按钮 -->
        <template v-if="!userStore.isLoggedIn">
          <el-button type="primary" icon="Setting" plain @click="goAdminPage">
            运维管理
          </el-button>
        </template>

        <!-- 已登录：显示通知和用户信息 -->
        <template v-else>
          <UserActions />
        </template>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useUserStore } from '@/store/modules/user'
import UserActions from './UserActions.vue'
import { useRouter } from 'vue-router'

const userStore = useUserStore()
const isScrolled = ref(false)
const router = useRouter()

const goAdminPage = () => {
  router.push('/admin')
}
</script>

<style lang="scss" scoped>
.app-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: $header-height;
  background-color: $bg-white;
  box-shadow: $shadow-sm;
  z-index: 1000;
  transition: all 0.3s ease;

  &.scrolled {
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  }

  .container {
    height: 100%;
    width: 100%;
    max-width: 100% !important;
  }

  .logo {
    display: flex;
    align-items: center;
    gap: $spacing-sm;
    font-size: 18px;
    font-weight: 600;
    color: $primary-color;

    .logo-text {
      color: inherit;
    }
  }

  .nav-menu {
    display: flex;
    gap: $spacing-lg;

    .nav-item {
      font-size: 15px;
      font-weight: 500;
      color: $text-secondary;
      position: relative;
      padding-bottom: $spacing-xs;
      transition: color 0.2s ease;

      &:hover {
        color: $primary-color;
      }

      &.active {
        color: $primary-color;

        &::after {
          content: '';
          position: absolute;
          bottom: 0;
          left: 0;
          right: 0;
          height: 2px;
          background-color: $primary-color;
        }
      }
    }
  }

  .header-actions {
    .search-box {
      position: relative;
      width: 240px;

      .search-icon {
        position: absolute;
        left: 12px;
        top: 50%;
        transform: translateY(-50%);
        color: $text-quaternary;
        z-index: 1;
        pointer-events: none;
      }

      :deep(.search-input) {
        .el-input__wrapper {
          padding-left: 36px;
          border-radius: 18px;
          background-color: $bg-page;
          box-shadow: none;

          &:hover {
            box-shadow: none;
          }

          &.is-focus {
            box-shadow: 0 0 0 1px $primary-color inset;
            background-color: $bg-white;
          }
        }

        .el-input__inner {
          font-size: 14px;
        }
      }
    }

  }
}

@media (max-width: 768px) {
  .app-header {
    .nav-menu {
      display: none;
    }

    .header-actions {
      .search-box {
        width: 180px;
      }

    }
  }

}
</style>
