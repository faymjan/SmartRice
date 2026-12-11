<template>
  <ScreenSidePanelShell
    container-class="field-panel rounded border border-[rgba(96,173,214,0.68)] bg-[rgba(10,28,42,0.82)] flex flex-col"
    header-class="px-3 py-2" content-class="flex min-h-0 flex-1 flex-col gap-2 px-2 pb-2"
    >
    <template #header>
      <div class="flex items-center justify-between ">
        <div class="panel-title flex items-center gap-2 text-[15px] font-semibold text-[#d8f0ff]">
          <el-icon :size="16">
            <Grid />
          </el-icon>
          <span>田块信息</span>
        </div>
        <div class="flex items-center gap-2">
          <el-button circle size="small" class="panel-icon-btn" :icon="isFieldPanelVisible ? Hide : View"
            @click="isFieldPanelVisible = !isFieldPanelVisible" />
        </div>
      </div>
    </template>

    <template #content>
      <div
        class="table-action-bar flex items-center gap-2 rounded border border-[#2f627e]/70 bg-[rgba(12,28,42,0.9)] px-2 py-1">
        <el-input v-model="searchText" type="text" size="small" clearable word-limit-position="inside"
          :prefix-icon="Search" placeholder="查找范围：地块编号、地块名称、种植类型" class="table-filter-input flex-1"
          @keydown.enter="handleSearch" @clear="handleReset" />
        <div class="flex items-center gap-2">
          <el-button size="small" class="field-action-btn field-action-btn--primary" @click="handleSearch">
            查找
          </el-button>
          <el-button size="small" class="field-action-btn" @click="handleReset">清空</el-button>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col gap-1">
        <CommonGridList :columns="gridColumns" :rows="pagedTableData" :start-index="(currentPage - 1) * pageSize"
          :grid-template="gridTemplate" :highlight-current-row="true" />
        <div
          class="pagination-wrap mt-2 flex shrink-0 items-center justify-between rounded border border-[#26556f]/65 bg-[rgba(11,27,40,0.9)] px-2 py-1.5 text-xs text-[#a9c8de]">
          <el-pagination size="small" :background="false" :pager-count="5" layout="prev, pager, next, ->, jumper, total"
            :total="filteredTableData.length" v-model:page-size="pageSize" v-model:current-page="currentPage"
            :page-sizes="[10, 20, 30, 50]" />
        </div>
      </div>
    </template>
  </ScreenSidePanelShell>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Grid, Hide, Search, View } from '@element-plus/icons-vue'
import ScreenSidePanelShell from '@/components/ScreenSidePanelShell/index.vue'
import CommonGridList from './CommonGridList.vue'
import to from 'await-to-js'
import { getSoilFieldPageList } from '@/api/business/soil-field'
import logger from '@/plugins/logger'
import { SoilField, SoilFieldPageQueryParams } from '@/api/business/soil-field/types'

interface FieldRow {
  id: string
  name: string
  cropType: string
  area: string
}

interface GridColumnConfig {
  key: keyof FieldRow
  label: string
  headerClass?: string
  cellClass?: string
}

const cropTypes = ['小麦', '水稻', '玉米', '大豆', '油菜'] as const

const tableData: FieldRow[] = Array.from({ length: 50 }, (_, index) => {
  const seq = String(index + 1).padStart(3, '0')
  const areaValue = (220 + ((index * 37) % 980) + ((index % 7) * 0.35)).toFixed(2)
  return {
    id: `321B1001${seq}`,
    name: `地块${seq}号`,
    cropType: cropTypes[index % cropTypes.length],
    area: areaValue
  }
})

const searchText = ref('')
const keyword = ref('')
const currentPage = ref(1)
const pageSize = ref(15)
const isFieldPanelVisible = ref(true)
const gridTemplate = '44px 1.3fr 1fr 0.9fr 0.8fr'
const gridColumns: GridColumnConfig[] = [
  { key: 'id', label: '地块编号' },
  { key: 'name', label: '地块名称' },
  { key: 'cropType', label: '种植类型', cellClass: 'tracking-wide text-[#9fc3dc]' },
  { key: 'area', label: '面积', cellClass: 'font-mono font-semibold text-[#8ed7ff]' }
]

const filteredTableData = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return tableData
  return tableData.filter((item) =>
    item.id.toLowerCase().includes(kw) ||
    item.name.toLowerCase().includes(kw) ||
    item.cropType.toLowerCase().includes(kw)
  )
})

const pagedTableData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredTableData.value.slice(start, start + pageSize.value)
})

const handleSearch = () => {
  keyword.value = searchText.value
  currentPage.value = 1
}

const handleReset = () => {
  searchText.value = ''
  keyword.value = ''
  currentPage.value = 1
}

const soilFieldPageData = ref<SoilField>([]);
const searchParams = ref<SoilFieldPageQueryParams>({
  pageNum: 1,
  pageSize: 15,
  name: '',
});
const total = ref(0);
//>>获取田块分页数据
const getSoilFieldPageData = async () => {
  const [err, res] = await to(getSoilFieldPageList({
    ...searchParams.value
  }));
  if(err || !res || res?.code !== 200){
    logger.error('数字稻田::田块信息::分页列表::',err);
    return;
  }
  console.log('数字稻田::田块信息::分页列表::',res.rows);
  soilFieldPageData.value = res.rows || [];
  total.value = Number(res.total || 0);
}

onMounted(()=>getSoilFieldPageData());
</script>

<style lang="scss" scoped>
.panel-title {
  text-shadow: 0 0 8px rgba(124, 197, 235, 0.4);
}

.panel-icon-btn {
  border-color: rgba(38, 85, 111, 0.5);
  background: rgba(20, 46, 63, 0.6);
  color: #9fc3dc;
  transition: all 0.2s ease;

  &:hover {
    color: #eaf7ff;
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.8);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
  }
}

.field-action-btn {
  border-color: rgba(38, 85, 111, 0.5);
  background: rgba(20, 46, 63, 0.6);
  color: #9fc3dc;
  transition: all 0.2s ease;

  &:hover {
    color: #eaf7ff;
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.8);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
  }
}

.field-action-btn--primary {
  color: #eaf7ff;
  border-color: rgba(124, 197, 235, 0.92);
  background: rgba(35, 74, 98, 0.8);
  box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
}

.table-filter-input {
  :deep(.el-input__wrapper) {
    min-height: 30px;
    background: rgba(12, 28, 42, 0.88);
    box-shadow: 0 0 0 1px rgba(47, 98, 126, 0.72) inset;
    transition: box-shadow 0.2s ease, background 0.2s ease;
  }

  :deep(.el-input__wrapper:hover) {
    background: rgba(16, 36, 53, 0.92);
    box-shadow: 0 0 0 1px rgba(92, 170, 212, 0.72) inset;
  }

  :deep(.el-input__wrapper.is-focus) {
    background: rgba(16, 36, 53, 0.94);
    box-shadow: 0 0 0 1px rgba(124, 197, 235, 0.95) inset, 0 0 10px rgba(104, 183, 224, 0.28);
  }

  :deep(.el-input__inner) {
    color: #d7ebfb;
    font-size: 12px;
  }

  :deep(.el-input__inner::placeholder) {
    color: #9fc3dc;
  }

  :deep(.el-input__prefix-inner) {
    color: #8cc7e8;
  }

  :deep(.el-input__count) {
    color: #9fc3dc;
    font-size: 11px;
    background: transparent;
  }

  :deep(.el-input__clear) {
    color: #8cc7e8;
  }

  :deep(.el-input__clear:hover) {
    color: #d7f0ff;
  }
}

.pagination-wrap {
  overflow: hidden;

  :deep(.el-pagination) {
    color: #a9c8de;
    width: 100%;
    min-width: 0;
    flex-wrap: nowrap;
  }

  :deep(.el-pagination button),
  :deep(.el-pager li) {
    border: 1px solid rgba(38, 85, 111, 0.5);
    background: rgba(20, 46, 63, 0.6);
    color: #9fc3dc;
    transition: all 0.2s ease;
  }

  :deep(.el-pagination button:hover),
  :deep(.el-pager li:hover),
  :deep(.el-pager li.is-active) {
    color: #eaf7ff;
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.8);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.28), 0 0 10px rgba(104, 183, 224, 0.2);
  }

  :deep(.el-pagination__jump),
  :deep(.el-pagination__total) {
    color: #a9c8de;
    white-space: nowrap;
  }

  :deep(.el-pagination__jump) {
    margin-left: 6px;
    gap: 4px;
  }

  :deep(.el-pagination__jump .el-pagination__goto) {
    display: none;
  }

  :deep(.el-pagination__editor.el-input .el-input__wrapper) {
    min-height: 24px;
    background: rgba(12, 28, 42, 0.88);
    box-shadow: 0 0 0 1px rgba(47, 98, 126, 0.72) inset;
  }

  :deep(.el-pagination__editor) {
    width: 42px;
  }

  :deep(.el-pagination__editor .el-input__inner) {
    color: #d7ebfb;
    font-size: 12px;
    text-align: center;
  }
}
</style>
