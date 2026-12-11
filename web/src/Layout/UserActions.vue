<template>
  <div class="user-actions">
    <!-- 用户信息下拉菜单 -->
    <el-dropdown trigger="hover" placement="bottom-end" :popper-class="'user-dropdown-menu'">
      <div class="user-info">
        <el-avatar :size="24" :src="avatar" class="user-avatar">
          <el-icon>
            <User />
          </el-icon>
        </el-avatar>
        <span class="username">{{ username || '用户' }}</span>
      </div>
      <template #dropdown>
        <el-dropdown-menu class="user-dropdown-menu">
          <!-- 用户信息头部 -->
          <el-dropdown-item class="dropdown-header" disabled>
            <el-avatar :size="20" :src="avatar" class="header-avatar">
              <el-icon>
                <User />
              </el-icon>
            </el-avatar>
            <span class="header-username">{{ username || '用户' }}</span>
          </el-dropdown-item>
          <el-dropdown-item @click="handleMenuItemClick('homepage')">
            <el-icon class="menu-icon">
              <User />
            </el-icon>
            <span>个人主页</span>
          </el-dropdown-item>
          <el-dropdown-item @click="handleMenuItemClick('courses')">
            <el-icon class="menu-icon">
              <Notebook />
            </el-icon>
            <span>我的课程</span>
          </el-dropdown-item>
          <el-dropdown-item @click="handleMenuItemClick('favorites')">
            <el-icon class="menu-icon">
              <Star />
            </el-icon>
            <span>我的收藏</span>
          </el-dropdown-item>
          <el-dropdown-item class="invite-item" @click="handleMenuItemClick('invite')">
            <el-icon class="menu-icon">
              <Money />
            </el-icon>
            <span>邀请有赏</span>
          </el-dropdown-item>
          <el-dropdown-item v-if="canAccessAdmin" divided @click="handleMenuItemClick('admin')">
            <el-icon class="menu-icon">
              <Setting />
            </el-icon>
            <span>运维管理</span>
          </el-dropdown-item>
          <el-dropdown-item divided @click="handleLogout">
            <el-icon class="menu-icon">
              <SwitchButton />
            </el-icon>
            <span>退出登录</span>
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { User, Notebook, Star, Money, SwitchButton, Setting } from '@element-plus/icons-vue'
import { useUserStore } from '@/store/modules/user'
import { UserRole } from '@/api/types'
import { postUserLogout } from '@/api/auth'
import { removeToken } from '@/utils/auth'
import to from 'await-to-js'
import { buildOptionalObjectSource } from './avatarSource'

const userStore = useUserStore()

const minioImageBasePath = computed(() => '/oss-server/' + import.meta.env.VITE_MINIO_BUCKET_NAME);
const avatar = computed(() => buildOptionalObjectSource(minioImageBasePath.value, userStore.userInfo?.userAvatar))
const username = computed(() => userStore.userInfo?.userName)
const canAccessAdmin = computed(() => {
  const role = userStore.userRole || userStore.userInfo?.userRole || 'guest'
  return role === UserRole.ADMIN
})

const handleMenuItemClick = (key: string) => {
  switch (key) {
    case 'homepage':
      ElMessage.info('个人主页功能开发中...')
      // TODO: 跳转到个人主页
      // router.push('/user/profile')
      break
    case 'courses':
      ElMessage.info('我的课程功能开发中...')
      // TODO: 跳转到我的课程
      // router.push('/user/courses')
      break
    case 'favorites':
      ElMessage.info('我的收藏功能开发中...')
      // TODO: 跳转到我的收藏
      // router.push('/user/favorites')
      break
    case 'invite':
      ElMessage.info('邀请有赏功能开发中...')
      // TODO: 跳转到邀请有赏页面
      // router.push('/user/invite')
      break
    case 'admin':
      // 在新标签页打开运维管理页面
      const adminUrl = `${window.location.origin}/admin`
      window.open(adminUrl, '_blank')
      break
  }
}

// 退出登录
const handleLogout = async () => {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })

    // 调用真实退出登录接口
    const [error, response] = await to(postUserLogout())

    if (error) {
      // 接口调用失败，仍然清除本地状态
      removeToken()
      userStore.logout()
      ElMessage.warning('退出登录失败，已清除本地登录状态')
      return
    }

    // 接口调用成功
    if (response && response.code === 200) {
      // 清除 token
      removeToken()
      // 清除用户状态
      userStore.logout()
      ElMessage.success('已退出登录')
      // 可以跳转到首页
      // router.push('/')
    } else {
      // 接口返回失败，仍然清除本地状态
      removeToken()
      userStore.logout()
      ElMessage.warning(response?.msg || '退出登录失败，已清除本地登录状态')
    }
  } catch {
    // 用户取消
  }
}
</script>

<style lang="scss" scoped>
.user-actions {
  display: flex;
  align-items: center;
  gap: $spacing-md;

  .user-info {
    display: flex;
    align-items: center;
    gap: $spacing-sm;
    cursor: pointer;
    padding: $spacing-xs $spacing-sm;
    border-radius: $radius-md;
    transition: background-color 0.2s ease;

    &:hover {
      background-color: $bg-page;
    }

    .user-avatar {
      flex-shrink: 0;
      border: 2px solid $border-base;
      transition: border-color 0.2s ease;
    }

    .username {
      font-size: 14px;
      font-weight: 500;
      color: $text-primary;
      max-width: 120px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }
}

/* 全局覆盖 Element Plus 下拉框聚焦样式 */
:deep(.el-tooltip__trigger:focus-visible) {
  outline: unset;
 }

// 用户下拉菜单样式
:deep(.user-dropdown-menu) {
  padding: 0;
  border-radius: $radius-md;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border: 1px solid $border-base;
  min-width: 240px;
  overflow: hidden;

  .el-dropdown-menu__item {
    padding: $spacing-md $spacing-lg;
    display: flex;
    align-items: center;
    gap: $spacing-md;
    font-size: 14px;
    color: $text-primary;
    transition: background-color 0.2s ease;
    cursor: pointer;

    &:hover:not(.dropdown-header) {
      background-color: $bg-page;
    }

    .menu-icon {
      font-size: 18px;
      color: $text-secondary;
      flex-shrink: 0;
    }

    &.invite-item {
      color: #ff6b35; // 橙色

      .menu-icon {
        color: #ff6b35;
      }

      &:hover {
        background-color: rgba(255, 107, 53, 0.1);
      }
    }

    &.is-divided {
      border-top: 1px solid $border-base;
      margin-top: $spacing-xs;
      padding-top: $spacing-md;
    }

    // 用户信息头部样式
    &.dropdown-header {
      display: flex;
      align-items: center;
      gap: $spacing-md;
      padding: $spacing-lg;
      border-bottom: 1px solid $border-base;
      background-color: $bg-page;
      cursor: default;
      opacity: 1;

      &:hover {
        background-color: $bg-page;
      }

      .header-avatar {
        flex-shrink: 0;
        border: 2px solid $border-base;
      }

      .header-username {
        font-size: 14px;
        font-weight: 500;
        color: $text-primary;
        flex: 1;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }
  }
}

// 响应式适配
@media (max-width: 768px) {
  .user-actions {
    gap: $spacing-sm;

    .user-info {
      .username {
        display: none;
      }
    }
  }
}
</style>
