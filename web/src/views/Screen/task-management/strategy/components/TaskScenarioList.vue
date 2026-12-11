<template>
  <section class="panel-frame flex h-full min-h-0 flex-col rounded border border-[#26556f]/70 bg-[rgba(12,28,42,0.82)] p-3">
    <div class="search-wrap mb-3 flex items-center gap-2 rounded border border-[#26556f]/70 bg-[rgba(11,27,40,0.88)] px-2 py-1.5">
      <el-input
        v-model.trim="keyword"
        placeholder="请输入任务名称"
        class="search-input w-full"
      />
      <el-button class="search-btn !m-0 !h-8 !w-8 !rounded !border !border-[#26556f]/60 !bg-transparent !p-0" text>
        <el-icon class="text-lg text-[#9fc3dc]"><Search /></el-icon>
      </el-button>
    </div>

    <div class="list-scroll flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto pr-1">
      <article
        v-for="task in pagedTasks"
        :key="task.id"
        class="task-card relative overflow-hidden cursor-pointer rounded border border-[#26556f]/60 bg-[rgba(16,37,52,0.6)] px-4 py-3.5"
      >
        <div class="absolute left-0 top-0 h-full w-[3px] bg-gradient-to-b from-[#7cc5eb] via-[#53a9ff] to-transparent opacity-80"></div>
        <div class="mb-2 flex items-center justify-between gap-3 pl-1">
          <span class="truncate text-base font-semibold tracking-[0.4px] text-[#e8f3ff] [text-shadow:0_0_8px_rgba(124,197,235,0.25)]">
            {{ task.name }}
          </span>
          <span class="status-tag shrink-0 rounded border border-[#7cc5eb]/55 bg-[rgba(38,85,111,0.5)] px-2 py-0.5 text-xs font-semibold text-[#d7eeff]">
            {{ task.status }}
          </span>
        </div>
        <div class="pl-1 text-sm leading-relaxed text-[#c3dcf2]">
          <span class="mr-1 text-[#8eb8d5]">战斗规模:</span>{{ task.scale }}
        </div>
      </article>
    </div>

    <div class="pagination-wrap mt-3 flex items-center justify-between rounded border border-[#26556f]/65 bg-[rgba(11,27,40,0.9)] px-2 py-1.5 text-xs text-[#a9c8de]">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="filteredTotal"
        :pager-count="7"
        :background="false"
        layout="prev, pager, next, jumper"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import { Search } from '@element-plus/icons-vue'
import { computed, ref, watch } from 'vue'

interface TaskItem {
  id: string
  name: string
  status: string
  scale: string
}

const keyword = ref('')
const currentPage = ref(1)
const pageSize = ref(9)

const taskList = ref<TaskItem[]>(
  Array.from({ length: 12 }, (_, idx) => ({
    id: `task-${idx + 1}`,
    name: `测试任务${String(idx + 1).padStart(3, '0')}`,
    status: '任务状态',
    scale: idx % 2 === 0 ? '红蓝方参战数量' : '蓝方参战数量'
  }))
)

const filteredTasks = computed(() => {
  if (!keyword.value) return taskList.value
  return taskList.value.filter((item) => item.name.includes(keyword.value))
})

const filteredTotal = computed(() => filteredTasks.value.length)

const pagedTasks = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredTasks.value.slice(start, start + pageSize.value)
})

watch(keyword, () => {
  currentPage.value = 1
})
</script>

<style scoped lang="scss">
.panel-frame {
  box-shadow: inset 0 0 18px rgba(82, 151, 187, 0.24), 0 6px 20px rgba(0, 0, 0, 0.28);
  backdrop-filter: blur(10px);
  position: relative;

  &::before,
  &::after {
    content: '';
    position: absolute;
    width: 16px;
    height: 16px;
    border: 2px solid rgba(124, 197, 235, 0.78);
    pointer-events: none;
  }

  &::before {
    left: 0;
    top: 0;
    border-right: none;
    border-bottom: none;
  }

  &::after {
    right: 0;
    bottom: 0;
    border-left: none;
    border-top: none;
  }
}

.search-btn,
.task-card {
  transition: all 0.2s ease;
}

.search-wrap {
  :deep(.search-input .el-input__wrapper) {
    background: transparent;
    box-shadow: inset 0 0 0 1px rgba(38, 85, 111, 0.5), inset 0 0 10px rgba(104, 183, 224, 0.08);
    padding: 0;
  }

  :deep(.search-input .el-input__inner) {
    height: 32px;
    font-size: 14px;
    color: #d8e9f6;
  }

  :deep(.search-input .el-input__inner::placeholder) {
    color: #7fa6c2;
  }

  :deep(.search-btn) {
    transition: all 0.2s ease;
  }

  :deep(.search-btn:hover) {
    border-color: rgba(124, 197, 235, 0.9) !important;
    box-shadow: inset 0 0 10px rgba(104, 183, 224, 0.24);
  }
}

.task-card {
  box-shadow: inset 0 0 10px rgba(104, 183, 224, 0.1);

  &:hover {
    border-color: rgba(124, 197, 235, 0.86);
    background: rgba(24, 54, 74, 0.76);
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.2);
  }
}

.pagination-wrap {
  :deep(.el-pagination) {
    --el-pagination-text-color: #a9c8de;
    --el-pagination-button-color: #a9c8de;
    --el-pagination-button-bg-color: rgba(20, 46, 63, 0.6);
    --el-pagination-hover-color: #eaf7ff;
    --el-pagination-font-size: 12px;
    width: 100%;
    justify-content: flex-end;
  }

  :deep(.btn-prev),
  :deep(.btn-next),
  :deep(.el-pager li) {
    height: 24px;
    border-radius: 4px;
    border: 1px solid rgba(38, 85, 111, 0.5);
    background: rgba(20, 46, 63, 0.6);
    color: #a9c8de;
    transition: all 0.2s ease;
    margin: 0 4px;
  }

  :deep(.btn-prev:hover),
  :deep(.btn-next:hover),
  :deep(.el-pager li:hover) {
    border-color: rgba(124, 197, 235, 0.82);
    color: #eaf7ff;
  }

  :deep(.btn-prev:disabled),
  :deep(.btn-next:disabled),
  :deep(.btn-prev.is-disabled),
  :deep(.btn-next.is-disabled) {
    background: rgba(20, 46, 63, 0.38) !important;
    border-color: rgba(38, 85, 111, 0.35) !important;
    color: rgba(143, 176, 198, 0.55) !important;
    box-shadow: none !important;
    cursor: not-allowed;
  }

  :deep(.el-pager li.is-active) {
    border-color: rgba(124, 197, 235, 0.92);
    background: rgba(35, 74, 98, 0.82);
    color: #eaf7ff;
    box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.26);
  }

  :deep(.el-pagination__jump) {
    color: #a9c8de;
    margin-left: 8px;
  }

  :deep(.el-pagination__editor.el-input .el-input__wrapper) {
    background: rgba(20, 46, 63, 0.6);
    box-shadow: 0 0 0 1px rgba(38, 85, 111, 0.5) inset;
    height: 24px;
    &:hover {
      border-color: rgba(124, 197, 235, 0.92);
      background: rgba(35, 74, 98, 0.82);
      color: #eaf7ff;
      box-shadow: inset 0 0 12px rgba(104, 183, 224, 0.26);
    }
  }

  :deep(.el-pagination__editor.el-input .el-input__inner) {
    color: #d8e9f6;
  }
}

.list-scroll {
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 197, 235, 0.7) rgba(20, 46, 63, 0.45);

  &::-webkit-scrollbar {
    width: 8px;
  }

  &::-webkit-scrollbar-track {
    background: linear-gradient(180deg, rgba(20, 46, 63, 0.42), rgba(14, 34, 48, 0.62));
    border-radius: 9999px;
    border: 1px solid rgba(38, 85, 111, 0.38);
  }

  &::-webkit-scrollbar-thumb {
    background: linear-gradient(180deg, rgba(150, 218, 252, 0.82), rgba(76, 148, 187, 0.92));
    border-radius: 9999px;
    border: 1px solid rgba(170, 226, 255, 0.55);
  }
}
</style>
