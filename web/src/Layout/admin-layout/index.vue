<template>
  <div class="admin-layout">
    <!-- 左侧边栏 -->
    <aside class="admin-sidebar" :class="{ collapsed: isCollapsed }">
      <div class="sidebar-header">
        <div class="logo">
          <el-icon :size="24">
            <Setting />
          </el-icon>
          <span v-if="!isCollapsed" class="logo-text">运维管理</span>
        </div>
      </div>

      <!-- 导航菜单 -->
      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapsed"
        :collapse-transition="false"
        router
        class="sidebar-menu"
        background-color="transparent"
        text-color="rgba(14, 51, 45, 0.78)"
        active-text-color="#16a394"
      >
        <el-menu-item index="/admin/dashboard">
          <el-icon><Odometer /></el-icon>
          <template #title>仪表盘</template>
        </el-menu-item>

        <el-sub-menu index="business">
          <template #title>
            <el-icon><Grid /></el-icon>
            <span>业务管理</span>
          </template>
          <el-menu-item index="/admin/system/business/soil-field">
            <template #title>作物地块</template>
          </el-menu-item>
          <el-menu-item index="/admin/system/business/wms-service">
            <template #title>WMS服务</template>
          </el-menu-item>
          <el-menu-item index="/admin/system/business/soil-nutrient">
            <template #title>土壤养分</template>
          </el-menu-item>
          <el-menu-item index="/admin/system/business/field-profile">
            <template #title>地块展示档案</template>
          </el-menu-item>
          <el-menu-item index="/admin/system/business/growth-stage-template">
            <template #title>生育期模板</template>
          </el-menu-item>
        </el-sub-menu>

        <el-sub-menu index="analysis">
          <template #title>
            <el-icon><DataAnalysis /></el-icon>
            <span>分析管理</span>
          </template>
          <el-menu-item index="/admin/system/analysis/prescription">
            <template #title>处方生成</template>
          </el-menu-item>
        </el-sub-menu>

        <!-- 系统管理子菜单 -->
        <el-sub-menu index="system">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>系统管理</span>
          </template>
          <el-menu-item index="/admin/system/users">
            <el-icon><User /></el-icon>
            <template #title>用户管理</template>
          </el-menu-item>
          <el-menu-item index="/admin/system/dict-type">
            <el-icon><List /></el-icon>
            <template #title>数据字典</template>
          </el-menu-item>
        </el-sub-menu>

        <!-- 任务管理子菜单 -->
        <el-sub-menu index="task">
          <template #title>
            <el-icon><Files /></el-icon>
            <span>任务管理</span>
          </template>
          <el-menu-item index="/admin/task/cog-transfer">
            <el-icon><Download /></el-icon>
            <template #title>文件转换</template>
          </el-menu-item>
        </el-sub-menu>

        <!-- 日志管理 -->
        <el-sub-menu index="log">
          <template #title>
            <el-icon><Document /></el-icon>
            <span>日志管理</span>
          </template>
          <el-menu-item index="/admin/log/prescription-cleanup">
            <el-icon><Tickets /></el-icon>
            <template #title>处方任务日志</template>
          </el-menu-item>
        </el-sub-menu>

        <el-menu-item index="/admin/system/config">
          <el-icon><Setting /></el-icon>
          <template #title>系统配置</template>
        </el-menu-item>
      </el-menu>

      <div class="sidebar-footer">
        <button
          type="button"
          class="return-home-action"
          title="返回首页"
          aria-label="返回首页"
          @click="returnHome"
        >
          <el-icon><House /></el-icon>
          <span v-if="!isCollapsed">返回首页</span>
        </button>
      </div>
    </aside>

    <!-- 主内容区 -->
    <div class="admin-main">
      <!-- 顶部栏 -->
      <header class="admin-header">
        <div class="header-left">
          <el-button
            :icon="isCollapsed ? Expand : Fold"
            circle
            text
            @click="toggleSidebar"
            class="collapse-btn"
          />
          <el-breadcrumb separator="/" class="breadcrumb">
            <el-breadcrumb-item
              v-for="item in breadcrumbList"
              :key="item.path"
              :to="item.path"
            >
              {{ item.title }}
            </el-breadcrumb-item>
          </el-breadcrumb>
        </div>

        <div class="header-right">
          <!-- 地图页面（新标签打开） -->
          <el-tooltip content="地图页面" placement="bottom">
            <el-button :icon="MapLocation" circle text @click="openMapPage" />
          </el-tooltip>

          <!-- 全屏按钮 -->
          <el-tooltip content="全屏" placement="bottom">
            <el-button :icon="FullScreen" circle text @click="toggleFullscreen" />
          </el-tooltip>

          <!-- 用户信息 -->
          <el-dropdown trigger="click" @command="handleUserCommand">
            <div class="user-info">
              <el-avatar :src="avatarUrl || legacyAvatarSource" :size="32">
                <el-icon><User /></el-icon>
              </el-avatar>
              <span class="username">{{ userStore.userInfo?.userName || '管理员' }}</span>
              <el-icon class="arrow-down"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">
                  <el-icon><User /></el-icon>
                  个人中心
                </el-dropdown-item>
                <el-dropdown-item command="settings">
                  <el-icon><Setting /></el-icon>
                  账户设置
                </el-dropdown-item>
                <el-dropdown-item divided command="logout">
                  <el-icon><SwitchButton /></el-icon>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <!-- 内容区域 -->
      <main class="admin-content">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Setting,
  Odometer,
  Fold,
  Expand,
  FullScreen,
  MapLocation,
  User,
  ArrowDown,
  SwitchButton,
  List,
  Grid,
  DataAnalysis,
  Files,
  Download,
  Document,
  Tickets,
  House
} from '@element-plus/icons-vue'
import { useUserStore } from '@/store/modules/user'
import { postUserLogout } from '@/api/auth'
import { removeToken } from '@/utils/auth'
import to from 'await-to-js'
//import { downloadRustFsFolderToLocal } from '@/api/system/rustfs'
import { previewRustFsObject } from '@/api/system/rustfs'
import { buildOptionalObjectSource } from '../avatarSource'


// downloadRustFsFolderToLocal('/images');

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

//minio基础路径
const minioImageBasePath = computed(() => '/oss-server/' + import.meta.env.VITE_MINIO_BUCKET_NAME);
const legacyAvatarSource = computed(() =>
  buildOptionalObjectSource(minioImageBasePath.value, userStore.userInfo?.userAvatar)
)

// 用户头像（优先使用 RustFS 预签名 URL）
const avatarUrl = ref<string>('')
const refreshAvatarUrl = async () => {
  const objectName = userStore.userInfo?.userAvatar
  if (!objectName) {
    avatarUrl.value = ''
    return
  }
  const [preErr, preRes] = await to(previewRustFsObject(String(objectName)))
  if (!preErr && preRes && Number(preRes.code) === 200) {
    avatarUrl.value = String(preRes.data?.url || '')
  } else {
    avatarUrl.value = ''
  }
}

watch(
  () => userStore.userInfo?.userAvatar,
  () => { refreshAvatarUrl() },
  { immediate: true }
)

// 侧边栏折叠状态
const isCollapsed = ref(false)

// 当前激活的菜单
const activeMenu = computed(() => route.path)

// 面包屑列表
const breadcrumbList = computed(() => {
  const matched = route.matched.filter(item => item.meta && item.meta.title)
  const list = [{ path: '/admin', title: '首页' }]
  
  matched.forEach(item => {
    if (item.path !== '/admin' && item.meta?.title) {
      list.push({
        path: item.path,
        title: item.meta.title as string
      })
    }
  })
  
  return list
})

// 切换侧边栏
const toggleSidebar = () => {
  isCollapsed.value = !isCollapsed.value
}

// 返回明确的 Smart Rice 主系统首页，不依赖浏览器历史栈。
const returnHome = () => {
  router.push('/screen/digital-paddy')
}

// 全屏切换
const toggleFullscreen = () => {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen()
  } else {
    document.exitFullscreen()
  }
}

/** 新标签打开大屏地图首页（数字稻田） */
const openMapPage = () => {
  const mapUrl = `${window.location.origin}/screen/digital-paddy`
  window.open(mapUrl, '_blank', 'noopener,noreferrer')
}

// 用户操作
const handleUserCommand = async (command: string) => {
  switch (command) {
    case 'profile':
      ElMessage.info('个人中心功能开发中...')
      break
    case 'settings':
      ElMessage.info('账户设置功能开发中...')
      break
    case 'logout':
      await handleLogout()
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
    } else {
      // 接口调用成功
      if (response && String(response.code) === '200') {
        // 清除 token
        removeToken()
        // 清除用户状态
        userStore.logout()
        ElMessage.success('已退出登录')
        // 跳转到登录页
        router.push('/login')
      } else {
        // 接口返回失败，仍然清除本地状态
        removeToken()
        userStore.logout()
        ElMessage.warning(response?.msg || '退出登录失败，已清除本地登录状态')
        router.push('/login')
      }
    }
  } catch {
    // 用户取消
  }
}
</script>

<style lang="scss" scoped>
.admin-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: radial-gradient(circle at 18% 12%, rgba(22, 163, 148, 0.08), transparent 38%),
    radial-gradient(circle at 86% 82%, rgba(56, 189, 248, 0.08), transparent 40%),
    linear-gradient(135deg, #f7fbfa 0%, #f6f9ff 100%);
  padding: 12px;
  gap: 12px;
}

/* 左侧边栏 */
.admin-sidebar {
  width: 200px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(8px);
  border: 1px solid rgba(15, 23, 42, 0.08);
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
  transition: width 0.3s ease;
  display: flex;
  flex-direction: column;
  overflow: hidden;

  &.collapsed {
    width: 64px;
  }

  .sidebar-header {
    height: 64px;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 $spacing-md;
    border-bottom: 1px solid rgba(15, 23, 42, 0.06);

    .logo {
      display: flex;
      align-items: center;
      gap: $spacing-sm;
      color: rgba(14, 51, 45, 0.92);
      font-size: 18px;
      font-weight: 600;

      .logo-text {
        white-space: nowrap;
        overflow: hidden;
      }
    }
  }

  .sidebar-menu {
    flex: 1;
    border-right: none;
    overflow-y: auto;
    overflow-x: hidden;
    padding: 8px;

    :deep(.el-menu-item),
    :deep(.el-sub-menu__title) {
      height: 48px;
      line-height: 48px;
      border-radius: 12px;
      margin: 4px 0;
      color: rgba(14, 51, 45, 0.8);
    }

    :deep(.el-sub-menu__title:hover),
    :deep(.el-menu-item:hover) {
      background-color: rgba(22, 163, 148, 0.06) !important;
      color: rgba(14, 51, 45, 0.92) !important;
    }

    :deep(.el-menu-item.is-active) {
      background-color: rgba(22, 163, 148, 0.1) !important;
      color: #0e332d !important;
      font-weight: 600;
      position: relative;
    }

    :deep(.el-menu-item.is-active)::before {
      content: '';
      position: absolute;
      left: 6px;
      top: 10px;
      bottom: 10px;
      width: 3px;
      border-radius: 3px;
      background: #16a394;
    }

    :deep(.el-menu-item.is-active .el-icon),
    :deep(.el-sub-menu.is-active > .el-sub-menu__title .el-icon) {
      color: #16a394 !important;
    }

    :deep(.el-menu) {
      border-right: none;
    }
  }

  .sidebar-footer {
    flex: 0 0 auto;
    padding: 8px;
    border-top: 1px solid rgba(15, 23, 42, 0.06);
  }

  .return-home-action {
    width: 100%;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: flex-start;
    gap: $spacing-sm;
    padding: 0 16px;
    border: 0;
    border-radius: 12px;
    background: transparent;
    color: rgba(14, 51, 45, 0.72);
    font: inherit;
    cursor: pointer;
    white-space: nowrap;
    transition: color 0.2s ease, background-color 0.2s ease;

    &:hover,
    &:focus-visible {
      color: rgba(14, 51, 45, 0.92);
      background-color: rgba(22, 163, 148, 0.06);
      outline: none;
    }

    &:focus-visible {
      box-shadow: 0 0 0 2px rgba(22, 163, 148, 0.2);
    }

    .el-icon {
      flex: 0 0 auto;
      font-size: 18px;
    }
  }

  &.collapsed .return-home-action {
    justify-content: center;
    padding: 0;
  }
}

/* 主内容区 */
.admin-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-width: 0;
}

/* 顶部栏 */
.admin-header {
  height: 64px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(8px);
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-radius: 16px;
  box-shadow: 0 8px 22px rgba(15, 23, 42, 0.05);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 $spacing-lg;
  z-index: 100;

  .header-left {
    display: flex;
    align-items: center;
    gap: $spacing-md;

    .collapse-btn {
      font-size: 18px;
    }

    .breadcrumb {
      :deep(.el-breadcrumb__inner) {
        color: rgba(14, 51, 45, 0.65);
        font-weight: 400;

        &.is-link {
          color: rgba(14, 51, 45, 0.92);
          cursor: pointer;

          &:hover {
            color: #16a394;
          }
        }
      }
    }
  }

  .header-right {
    display: flex;
    align-items: center;
    gap: $spacing-md;

    .user-info {
      display: flex;
      align-items: center;
      gap: $spacing-sm;
      padding: $spacing-xs $spacing-sm;
      border-radius: $radius-md;
      cursor: pointer;
      transition: background-color 0.2s;

      &:hover {
        background-color: rgba(22, 163, 148, 0.08);
      }

      .username {
        font-size: 14px;
        color: rgba(14, 51, 45, 0.92);
        font-weight: 500;
      }

      .arrow-down {
        font-size: 12px;
        color: rgba(14, 51, 45, 0.5);
      }
    }
  }
}

/* 内容区域 */
.admin-content {
  flex: 1;
  overflow-y: auto;
  padding: $spacing-lg;
  margin-top: 12px;
  background: rgba(255, 255, 255, 0.86);
  backdrop-filter: blur(8px);
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-radius: 16px;
  box-shadow: 0 8px 22px rgba(15, 23, 42, 0.04);
}
</style>
