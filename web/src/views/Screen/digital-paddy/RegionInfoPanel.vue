<template>
  <ScreenSidePanelShell
    container-class="region-panel shrink-0 rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.84)]"
    header-class="px-4 py-2"
    content-class="flex min-h-0 flex-col gap-3 px-4 pb-3"
  >
    <template #header>
      <div class="panel-title flex items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
        <el-icon :size="16"><Location /></el-icon>
        <span>区位信息</span>
      </div>
    </template>
    <template #content>
      <div class="region-summary" data-testid="location-business-summary">
        <div class="current-farm-row" data-testid="current-business-farm">
          <span class="summary-label">当前农场</span>
          <strong class="current-farm-value">{{ currentFarmName }}</strong>
        </div>
        <div class="business-summary-row">
          <div class="summary-stat" data-testid="business-field-total">
            <span class="summary-label">田块总数</span>
            <strong class="summary-value">{{ fieldStatistic.total }}</strong>
          </div>
          <div class="summary-stat summary-stat--area" data-testid="field-area-summary">
            <span class="summary-label">总面积</span>
            <strong class="summary-value">{{ formattedAreaMu }}<small>亩</small></strong>
          </div>
        </div>
      </div>

    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { Location } from '@element-plus/icons-vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import to from 'await-to-js';
import { getFieldStatistic } from '@/api/business/screen';
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { FieldStatistic } from '@/api/business/screen/types';
import EventBus, { EventType } from '@/utils/event-bus';
import { useFarmStore } from '@/store/modules/farm';

const farmStore = useFarmStore();
const currentFarmName = computed(() => farmStore.activeFarm?.farmName?.trim() || '—');
const fieldStatistic = ref<FieldStatistic>({
  total: 0,
  locatableTotal: 0,
  spatialIssueTotal: 0,
  totalArea: 0,
  areaScopeCount: 0,
  areaSource: 'BUSINESS_FIELD_AREA',
  areaLabel: '总面积',
});
const SQUARE_METERS_PER_MU = 666.6666667;
const formattedAreaMu = computed(() => {
  const areaSquareMeters = Number(fieldStatistic.value.totalArea ?? 0);
  const areaMu = Number.isFinite(areaSquareMeters) ? areaSquareMeters / SQUARE_METERS_PER_MU : 0;
  return new Intl.NumberFormat('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(areaMu);
});
const getData = async () => {
  const [err, res] = await to(getFieldStatistic());
  if(err || !res || res?.code !== 200){
    return;
  }
  const data = res.data || {};
  fieldStatistic.value.total = Number(data?.total ?? 0);
  fieldStatistic.value.locatableTotal = Number(data?.locatableTotal ?? 0);
  fieldStatistic.value.spatialIssueTotal = Number(data?.spatialIssueTotal ?? 0);
  const rawArea = Number(data?.totalArea ?? 0);
  fieldStatistic.value.totalArea = Number.isFinite(rawArea) ? Number(rawArea.toFixed(2)) : 0;
  fieldStatistic.value.areaScopeCount = Number(data?.areaScopeCount ?? 0);
  fieldStatistic.value.areaSource = String(data?.areaSource || 'BUSINESS_FIELD_AREA');
  fieldStatistic.value.areaLabel = String(data?.areaLabel || '已登记面积');
}
onMounted(() => {
  getData()
  EventBus.on(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD, getData)
})

onBeforeUnmount(() => {
  EventBus.off(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD, getData)
})
</script>

<style lang="scss" scoped>
.panel-title {
  font-size: 16px;
  font-weight: 600;
  line-height: 22px;
  text-shadow: 0 0 8px rgba(124, 197, 235, 0.4);
}

.region-panel {
  .region-summary {
    padding: 1px 2px 3px;
  }

  .current-farm-row,
  .summary-stat {
    display: flex;
    min-width: 0;
    justify-content: space-between;
    gap: 8px;
  }

  .current-farm-row {
    align-items: center;
    padding-bottom: 8px;
    border-bottom: 1px solid rgba(61, 117, 148, 0.32);
  }

  .summary-stat {
    align-items: baseline;
  }

  .business-summary-row {
    display: grid;
    grid-template-columns: minmax(70px, 0.8fr) minmax(116px, 1.25fr);
    align-items: baseline;
    gap: 8px;
    padding-top: 8px;
  }

  .summary-stat--area {
    padding-left: 8px;
    border-left: 1px solid rgba(61, 117, 148, 0.32);
  }

  .summary-label {
    color: #9fc3dc;
    font-size: 13px;
    font-weight: 500;
    line-height: 20px;
    white-space: nowrap;
  }

  .current-farm-value,
  .summary-value {
    color: #45d8ff;
    font-family: inherit;
    font-size: 16px;
    font-weight: 600;
    line-height: 20px;
    white-space: nowrap;
  }

  .summary-value {
    small {
      margin-left: 2px;
      color: inherit;
      font-family: inherit;
      font-size: 15px;
      font-weight: inherit;
      line-height: inherit;
      vertical-align: baseline;
    }
  }
}
</style>
