<template>
  <el-card class="monitor-card disk-card">
    <template #header>
      <div class="flex justify-between items-center gap-2">
        <span class="text-lg font-bold">磁盘状态</span>
        <span class="text-sm text-gray-500 shrink-0">共 {{ data.length }} 个分区</span>
      </div>
    </template>

    <el-skeleton :loading="loading" animated :rows="5">
      <template #default>
        <el-table
          :data="data"
          size="small"
          table-layout="fixed"
          class="disk-table"
          :row-class-name="getRowClassName"
        >
          <el-table-column prop="dirName" label="挂载点" min-width="72" show-overflow-tooltip>
            <template #default="{ row }">
              <div class="flex items-center min-w-0">
                <el-tooltip :content="row.mountPoint" placement="top">
                  <span class="truncate">{{ row.dirName }}</span>
                </el-tooltip>
                <el-tag v-if="!row.usable" type="danger" size="small" class="ml-1 shrink-0">不可用</el-tag>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="使用率" min-width="108" align="center">
            <template #default="{ row }">
              <div class="flex items-center gap-1 min-w-0">
                <el-progress
                  :percentage="Number(row.usage)"
                  :color="getDiskColor(row.usage)"
                  :stroke-width="8"
                  :show-text="false"
                  class="disk-usage-bar flex-1 min-w-0"
                />
                <span class="shrink-0 text-xs w-9 text-right tabular-nums">{{ Number(row.usage || 0).toFixed(1) }}%</span>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="空间" min-width="100" show-overflow-tooltip>
            <template #default="{ row }">
              <div class="disk-cell-compact leading-snug">
                <span>{{ formatBytes(row.used) }}/{{ formatBytes(row.total) }}</span>
                <span class="text-gray-500"> · 闲{{ formatBytes(row.free) }}</span>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="IO" min-width="88" show-overflow-tooltip>
            <template #default="{ row }">
              <div class="disk-cell-compact leading-snug">
                R {{ formatBytes(row.readBytes) }}/s
                <span class="text-gray-500"> · </span>
                W {{ formatBytes(row.writeBytes) }}/s
              </div>
            </template>
          </el-table-column>

          <el-table-column label="类型" width="56" align="center">
            <template #default="{ row }">
              <el-tag size="small" class="disk-type-tag">{{ row.typeName }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </el-skeleton>
  </el-card>
</template>

<script setup lang="ts">
import type { GetSysFileInfoRes } from '@/api/monitor/types';

defineProps<{
  data: GetSysFileInfoRes[];
  loading: boolean;
}>();

// 字节格式化
const formatBytes = (bytes: number): string => {
  if (bytes <= 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + sizes[i];
};

// 磁盘使用率颜色
const getDiskColor = (usage: number) => {
  return usage > 90 ? '#f56c6c' : usage > 80 ? '#e6a23c' : '#67c23a';
};

// 行样式
const getRowClassName = ({ row }: { row: GetSysFileInfoRes }) => {
  return row.usage > 90 ? 'warning-row' : '';
};
</script>

<style lang="scss" scoped>
.disk-card {
  /* 取消 min-height，避免右栏半宽下撑出多余空白与表格滚动感 */
  min-height: 0;
  :deep(.el-card__body) {
    padding: 10px 12px 12px;
    overflow: visible;
  }
}

.disk-table {
  width: 100%;
  /* 半宽布局下尽量不出现横向滚动条（内容过长时省略 + tooltip） */
  :deep(.el-table__body-wrapper) {
    overflow-x: hidden;
  }
  :deep(.el-table__header-wrapper) {
    overflow-x: hidden;
  }
  :deep(.el-table__cell) {
    padding: 6px 4px;
  }
  :deep(.el-table__row.warning-row) {
    --el-table-tr-bg-color: var(--el-color-warning-light-9);
  }
}

.disk-cell-compact {
  font-size: 11px;
  word-break: break-all;
}

.disk-type-tag {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.disk-usage-bar {
  min-width: 36px;
}
</style>
