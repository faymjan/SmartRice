<template>
  <div class="cleanup-log-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>处方任务日志 · 删除清理</span>
          <span class="header-tip">对应 busi_task_cleanup_job：删除瞬间入队的路径/对象快照与清理结果</span>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm">
          <el-form-item label="处方任务ID">
            <el-input v-model="searchForm.taskId" clearable style="width: 220px" placeholder="taskId" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="searchForm.status" clearable style="width: 140px" placeholder="全部">
              <el-option value="pending" label="待清理" />
              <el-option value="running" label="清理中" />
              <el-option value="succeeded" label="已成功" />
              <el-option value="failed" label="失败" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-table class="flex-1" v-loading="loading" :data="tableData" stripe border>
        <el-table-column type="index" width="55" label="#" align="center" />
        <el-table-column prop="id" label="清理Job ID" min-width="160" align="center" show-overflow-tooltip />
        <el-table-column prop="taskId" label="处方任务ID" min-width="160" align="center" show-overflow-tooltip />
        <el-table-column prop="algorithmMode" label="算法" width="100" align="center" />
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="重试" width="90" align="center">
          <template #default="{ row }">
            {{ row.attempt ?? 0 }} / {{ row.maxAttempt ?? 3 }}
          </template>
        </el-table-column>
        <el-table-column prop="lastError" label="错误摘要" min-width="180" show-overflow-tooltip />
        <el-table-column prop="createdTime" label="入队时间" min-width="160" align="center" />
        <el-table-column prop="finishedTime" label="完成时间" min-width="160" align="center" />
        <el-table-column label="操作" width="160" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="openDetail(row)">详情</el-button>
            <el-button
              type="warning"
              link
              :disabled="row.status !== 'failed'"
              :loading="retryLoadingId === row.id"
              @click="handleRetry(row)"
            >
              重试
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.size"
          :page-sizes="[10, 20, 50]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchPageData"
          @current-change="fetchPageData"
        />
      </div>
    </el-card>

    <el-drawer v-model="detailVisible" title="清理任务详情 / 快照" size="480px">
      <template v-if="detailRow">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="Job ID">{{ detailRow.id }}</el-descriptions-item>
          <el-descriptions-item label="任务 ID">{{ detailRow.taskId }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ statusLabel(detailRow.status) }}</el-descriptions-item>
          <el-descriptions-item label="错误">{{ detailRow.lastError || '-' }}</el-descriptions-item>
        </el-descriptions>
        <p class="snapshot-title">删除前资源快照（snapshot）</p>
        <pre class="snapshot-pre">{{ formatSnapshot(detailRow.snapshot) }}</pre>
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import to from 'await-to-js'
import {
  getBusiCleanupJobPage,
  retryBusiCleanupJob,
  type BusiCleanupJob
} from '@/api/business/prescription-task/busi-api'

const loading = ref(false)
const tableData = ref<BusiCleanupJob[]>([])
const retryLoadingId = ref<string | null>(null)
const detailVisible = ref(false)
const detailRow = ref<BusiCleanupJob | null>(null)

const searchForm = reactive({
  taskId: '',
  status: ''
})

const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

function statusLabel(status?: string) {
  switch (status) {
    case 'pending':
      return '待清理'
    case 'running':
      return '清理中'
    case 'succeeded':
      return '已成功'
    case 'failed':
      return '失败'
    default:
      return status || '-'
  }
}

function statusTagType(status?: string) {
  switch (status) {
    case 'succeeded':
      return 'success'
    case 'failed':
      return 'danger'
    case 'running':
      return 'warning'
    default:
      return 'info'
  }
}

function formatSnapshot(raw?: string) {
  if (!raw) return '{}'
  try {
    return JSON.stringify(JSON.parse(raw), null, 2)
  } catch {
    return raw
  }
}

async function fetchPageData() {
  loading.value = true
  const [err, res] = await to(
    getBusiCleanupJobPage({
      pageNum: pagination.page,
      pageSize: pagination.size,
      taskId: searchForm.taskId || undefined,
      status: searchForm.status || undefined
    })
  )
  loading.value = false
  if (err || !res) {
    ElMessage.error('加载失败')
    return
  }
  const data = res as { rows?: BusiCleanupJob[]; total?: number; data?: BusiCleanupJob[] }
  tableData.value = data.rows || data.data || []
  pagination.total = Number(data.total || 0)
}

function handleSearch() {
  pagination.page = 1
  fetchPageData()
}

function handleReset() {
  searchForm.taskId = ''
  searchForm.status = ''
  handleSearch()
}

function openDetail(row: BusiCleanupJob) {
  detailRow.value = row
  detailVisible.value = true
}

async function handleRetry(row: BusiCleanupJob) {
  if (!row.id) return
  try {
    await ElMessageBox.confirm('确认将此失败清理任务重新入队？', '重试确认', { type: 'warning' })
  } catch {
    return
  }
  retryLoadingId.value = row.id
  const [err] = await to(retryBusiCleanupJob(row.id))
  retryLoadingId.value = null
  if (err) {
    ElMessage.error('重试失败')
    return
  }
  ElMessage.success('已重新入队')
  fetchPageData()
}

onMounted(fetchPageData)
</script>

<style scoped>
.cleanup-log-page {
  padding: 12px;
}
.card-header {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.header-tip {
  font-size: 12px;
  color: #6b7280;
  font-weight: normal;
}
.search-bar {
  margin-bottom: 12px;
}
.pagination {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}
.snapshot-title {
  margin: 16px 0 8px;
  font-weight: 600;
}
.snapshot-pre {
  margin: 0;
  padding: 12px;
  max-height: 60vh;
  overflow: auto;
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
