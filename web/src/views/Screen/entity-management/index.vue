<template>
  <div class="entity-management" v-loading="loading" element-loading-text="Loading..."
    element-loading-svg-view-box="-10, -10, 50, 50"
    element-loading-background="rgba(122, 122, 122, 0.8)">
    <!-- 页面头部 -->
    <!-- <div class="page-header">
      <h1>🏢 实体管理</h1>
      <p>管理系统中的各种军事装备实体，包括进攻型、防御型装备及人员组织等，实现红蓝双方实体类型平衡</p>
    </div> -->

    <!-- 主要内容区域 -->
    <div class="flex min-h-0 flex-1 flex-row justify-between gap-x-5 overflow-hidden">
      <!-- 左侧红色实体类型面板 -->
      <entity-group-list ref="redPanelRef" class="h-full min-h-0 w-72" @entity-selected="handleEntitySelect">
      </entity-group-list>

      <!-- 中间统计看板（卡片 / 图表） -->
      <stats-board class="h-full min-h-0 flex-1 overflow-hidden" />
    </div>

  </div>
</template>
<script lang="ts" setup>
import EntityGroupList from './side-entity-list/EntityGroupList.vue';
import StatsBoard from './components/StatsBoard.vue';
import { onMounted, ref } from 'vue';

//panel-ref
const redPanelRef = ref<InstanceType<typeof EntityGroupList>>();

//ref
const loading = ref(false);

const currentSelectedEntity = ref<Record<string, any> | null>(null);

const handleEntitySelect = (_side: string, entity?: Record<string, any>) => {
  currentSelectedEntity.value = entity || null;
}

//>>获取实体列表（可接入真实接口；当前占位）
const getList = async (_params?: any) => {
  //start loading
  loading.value = true;
  try {
    await redPanelRef.value?.reloadEntityList(_params);
    //stop loading
    loading.value = false;
  } catch (error) {
    loading.value = false;
  }
}

//>>init
onMounted(()=>{
  getList();
})

</script>

<style scoped lang="scss">
// 导入动画样式
@import '@/views/Screen/animations.scss';

.entity-management {
  height: 100%;
  min-height: 0;
  background: linear-gradient(135deg, #0c1c2a 0%, #1a2e47 100%);
  color: #ffffff;
  display: flex;
  flex-direction: column;
  padding: 8px;
  gap: 20px;
  overflow: hidden;
}

.page-header {
  background: rgba(12, 28, 42, 0.85);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(64, 158, 255, 0.6);
  padding: 16px;
  border-radius: 4px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
  position: relative;
  
  // 左上角和右下角装饰
  &::before,
  &::after {
    content: '';
    position: absolute;
    width: 20px;
    height: 20px;
    border: 2px solid rgba(64, 158, 255, 0.8);
    z-index: 1;
  }
  
  &::before {
    top: 0;
    left: 0;
    border-right: none;
    border-bottom: none;
  }
  
  &::after {
    bottom: 0;
    right: 0;
    border-left: none;
    border-top: none;
  }
}

.page-header h1 {
  margin: 0 0 8px 0;
  color: #ffffff;
  font-size: 24px;
  font-weight: 600;
  text-shadow: 0 0 10px rgba(64, 158, 255, 0.5);
  letter-spacing: 1px;
}

.page-header p {
  margin: 0;
  color: #b8c6db;
  font-size: 16px;
}

</style> 