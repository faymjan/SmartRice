import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
//layout-component
import ScreenLayout from '@/Layout/screen-layout/index.vue'
import AdminLayout from '@/Layout/admin-layout/index.vue'

/** 大屏子路由统一 meta，便于权限守卫与标题 */
const screenChildMeta = (title: string) => ({
  title,
  requiresAuth: true,
  requiresAdmin: false
})

/** 管理端子路由统一 meta */
const adminChildMeta = (title: string) => ({
  title,
  requiresAuth: true,
  requiresAdmin: true
})

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    component: ScreenLayout,
    name: 'Screen',
    redirect: '/screen/digital-paddy',
    meta: {
      title: 'WebGIS应用与项目展示平台',
      requiresAuth: true,
      requiresAdmin: false
    },
    children: [
      {
        path: 'screen/3d-sandbox',
        name: 'ThreeDSandbox',
        component: () => import('@/views/Screen/sandbox-map/Map3DView.vue'),
        meta: screenChildMeta('三维地图')
      },
      {
        path: 'screen/digital-paddy',
        name: 'DigitalPaddy',
        component: () => import('@/views/Screen/digital-paddy/index.vue'),
        meta: screenChildMeta('数字稻田')
      },
      {
        path: 'screen/full-area-paddy-condition',
        name: 'FullAreaPaddyCondition',
        component: () => import('@/views/Screen/full-area-paddy-condition/index.vue'),
        meta: screenChildMeta('全域稻情')
      },
      {
        path: 'screen/planting-plan',
        name: 'PlantingPlan',
        component: () => import('@/views/Screen/planting-plan/index.vue'),
        meta: screenChildMeta('播栽方案')
      },
      {
        path: 'screen/prescription/uav',
        name: 'UavPrescription',
        component: () => import('@/views/Screen/prescription-gen/index.vue'),
        meta: {
          ...screenChildMeta('无人机处方'),
          prescriptionWorkflow: 'uav'
        }
      },
      {
        path: 'screen/prescription/satellite',
        name: 'SatellitePrescription',
        component: () => import('@/views/Screen/prescription-gen/index.vue'),
        meta: {
          ...screenChildMeta('卫星处方'),
          prescriptionWorkflow: 'satellite'
        }
      },
      {
        path: 'screen/prescription-gen',
        name: 'PrescriptionGenLegacy',
        redirect: (to) => ({
          name: 'UavPrescription',
          query: to.query,
          hash: to.hash
        }),
        meta: screenChildMeta('处方生成')
      },
      {
        path: 'screen/entity-management',
        name: 'EntityManagement',
        component: () => import('@/views/Screen/entity-management/index.vue'),
        meta: screenChildMeta('军事实体')
      },
      {
        path: 'screen/task/task-strategy',
        name: 'TaskStrategy',
        component: () => import('@/views/Screen/task-management/strategy/index.vue'),
        meta: screenChildMeta('方案样本生成')
      }
    ]
  },
  {
    path: '/admin',
    component: AdminLayout, //() => import('@/Layout/AdminLayout.vue'),
    meta: {
      title: '运维管理',
      requiresAuth: true,
      requiresAdmin: true
    },
    children: [
      {
        path: '',
        redirect: '/admin/dashboard'
      },
      {
        path: 'dashboard',
        name: 'AdminDashboard',
        component: () => import('@/views/monitor/dashboard/index.vue'),
        meta: adminChildMeta('仪表盘')
      },
      {
        path: 'system/users',
        name: 'AdminUsers',
        component: () => import('@/views/system/user/index.vue'),
        meta: adminChildMeta('用户管理')
      },
      {
        path: 'system/dict-type',
        name: 'AdminDictType',
        component: () => import('@/views/system/dict-type/index.vue'),
        meta: adminChildMeta('字典类型管理')
      },
      {
        path: 'system/dict-data',
        name: 'AdminDictData',
        component: () => import('@/views/system/dict-data/index.vue'),
        meta: adminChildMeta('字典数据管理')
      },
      {
        path: 'system/config',
        name: 'AdminConfig',
        component: () => import('@/views/system/config/index.vue'),
        meta: adminChildMeta('系统配置')
      },
      {
        path: 'system/business/soil-field',
        name: 'AdminSoilField',
        component: () => import('@/views/system/business/soil-field/index.vue'),
        meta: adminChildMeta('作物地块管理')
      },
      {
        path: 'system/business/wms-service',
        name: 'AdminWmsService',
        component: () => import('@/views/system/business/wms-service/index.vue'),
        meta: adminChildMeta('WMS服务管理')
      },
      {
        path: 'system/business/soil-nutrient',
        name: 'AdminSoilNutrient',
        component: () => import('@/views/system/business/soil-nutrient/index.vue'),
        meta: adminChildMeta('土壤养分管理')
      },
      {
        path: 'system/business/field-profile',
        name: 'AdminFieldProfile',
        component: () => import('@/views/system/business/field-profile/index.vue'),
        meta: adminChildMeta('地块展示档案')
      },
      {
        path: 'system/business/growth-stage-template',
        name: 'AdminGrowthStageTemplate',
        component: () => import('@/views/system/business/growth-stage-template/index.vue'),
        meta: adminChildMeta('生育期模板')
      },
      {
        path: 'system/analysis/prescription',
        name: 'AdminAnalysisPrescription',
        component: () => import('@/views/system/business/analysis/prescription/index.vue'),
        meta: adminChildMeta('处方生成')
      },
      {
        path: 'task/cog-transfer',
        name: 'AdminCogTransfer',
        component: () => import('@/views/system/task/cog-transfer/index.vue'),
        meta: adminChildMeta('文件转换')
      },
      {
        path: 'log/prescription-cleanup',
        name: 'AdminPrescriptionCleanupLog',
        component: () => import('@/views/system/log/prescription-cleanup/index.vue'),
        meta: adminChildMeta('处方任务日志')
      },
    ]
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/auth/index.vue'),
    meta: {
      title: '登录/注册',
      hideHeader: true
    }
  },
  {
    path: '/m/field/detail',
    name: 'MobileFieldDetail',
    component: () => import('@/views/mobile/field-detail/index.vue'),
    meta: {
      title: '田块详情',
      requiresAuth: false,
      hideHeader: true
    }
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound/index.vue'),
    meta: {
      title: '404'
    }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    } else {
      return { top: 0 }
    }
  }
})

export default router

