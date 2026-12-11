<template>
  <div class="prescription-analysis-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>处方生成 · 历史分析</span>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm">
          <el-form-item label="任务名称">
            <el-input v-model="searchForm.taskName" clearable style="width: 200px" placeholder="任务名称" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="searchForm.status" clearable style="width: 140px" placeholder="全部">
              <el-option value="draft" label="草稿" />
              <el-option value="running" label="生成中" />
              <el-option value="success" label="成功" />
              <el-option value="failed" label="失败" />
            </el-select>
          </el-form-item>
          <el-form-item label="算法模式">
            <el-select v-model="searchForm.algorithmMode" clearable style="width: 160px" placeholder="全部">
              <el-option value="rgb" label="RGB" />
              <el-option value="satellite" label="卫星" />
              <el-option value="uav_multispectral" label="无人机多光谱" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-table class="flex-1" v-loading="loading" :data="tableData" stripe border>
        <el-table-column type="index" width="60" label="序号" align="center" />
        <el-table-column prop="id" label="任务ID" min-width="160" align="center" show-overflow-tooltip />
        <el-table-column prop="taskName" label="任务名称" min-width="160" align="center" show-overflow-tooltip />
        <el-table-column prop="algorithmModeLabel" label="算法模式" min-width="110" align="center" />
        <el-table-column prop="statusLabel" label="任务状态" min-width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">{{ row.statusLabel || row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="archiveStatus" label="归档状态" min-width="110" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.archiveStatus" :type="archiveTagType(row.archiveStatus)">
              {{ archiveLabel(row.archiveStatus) }}
            </el-tag>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="zipPackageStatus" label="ZIP状态" min-width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="zipTagType(row.zipPackageStatus)">{{ zipLabel(row.zipPackageStatus) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" min-width="160" align="center" />
        <el-table-column label="操作" width="300" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="openDetail(row)">详情</el-button>
            <el-button
              type="info"
              link
              :disabled="row.algorithmMode !== 'rgb' || row.status !== 'success' || row.archiveStatus === 'none'"
              @click="openArchiveDrawer(row)"
            >
              归档
            </el-button>
            <el-button
              type="warning"
              link
              :disabled="row.algorithmMode !== 'rgb' || row.status !== 'success'"
              :loading="regenLoadingId === row.id"
              @click="handleRegenZip(row)"
            >
              ZIP重建
            </el-button>
            <el-button
              type="danger"
              link
              :disabled="row.status === 'running'"
              @click="handleDelete(row)"
            >
              删除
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

    <el-drawer v-model="detailVisible" title="任务详情" size="480px">
      <template v-if="current">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="任务ID">{{ current.id }}</el-descriptions-item>
          <el-descriptions-item label="名称">{{ current.taskName }}</el-descriptions-item>
          <el-descriptions-item label="模式">{{ current.algorithmModeLabel || current.algorithmMode }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ current.statusLabel || current.status }}</el-descriptions-item>
          <el-descriptions-item label="归档状态">{{ archiveLabel(current.archiveStatus) }}</el-descriptions-item>
          <el-descriptions-item v-if="current.archiveError" label="归档错误">
            {{ current.archiveError }}
          </el-descriptions-item>
          <el-descriptions-item label="ZIP状态">{{ zipLabel(current.zipPackageStatus) }}</el-descriptions-item>
          <el-descriptions-item v-if="current.zipPackageError" label="ZIP错误">
            {{ current.zipPackageError }}
          </el-descriptions-item>
          <el-descriptions-item label="进度">{{ current.progress ?? '-' }}% {{ current.progressMessage || '' }}</el-descriptions-item>
          <el-descriptions-item label="错误">{{ current.errorMessage || '-' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ current.createTime || '-' }}</el-descriptions-item>
          <el-descriptions-item label="结束时间">{{ current.analyzeEndTime || '-' }}</el-descriptions-item>
        </el-descriptions>
      </template>
    </el-drawer>

    <!-- 归档明细 + 重试 -->
    <el-drawer v-model="archiveDrawerVisible" title="归档任务" size="720px">
      <template #header>
        <div class="archive-drawer-header">
          <span>归档任务 · {{ archiveTaskId }}</span>
          <el-button
            type="warning"
            size="small"
            :disabled="!archiveItems.some((i) => i.status === 'failed' || i.status === 'cancelled')"
            :loading="retryAllLoading"
            @click="handleRetryAll"
          >
            重试全部失败项
          </el-button>
        </div>
      </template>
      <el-table v-loading="archiveLoading" :data="archiveItems" stripe border size="small">
        <el-table-column prop="archiveType" label="类型" min-width="150" align="center" show-overflow-tooltip />
        <el-table-column prop="objectKey" label="对象键" min-width="200" align="center" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" min-width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="archiveTagType(row.status)">{{ archiveLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="retryCount" label="重试" min-width="70" align="center" />
        <el-table-column prop="errorMessage" label="错误" min-width="180" align="center" show-overflow-tooltip />
        <el-table-column label="操作" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              type="warning"
              link
              :disabled="row.status === 'success' || row.status === 'running'"
              :loading="retryLoadingId === row.id"
              @click="handleRetryOne(row)"
            >
              {{ row.status === 'pending' || row.status === 'running' ? '等待中' : '重试' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="archiveSummaryText" class="archive-summary-text">{{ archiveSummaryText }}</div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import to from 'await-to-js'
import {
  getPrescriptionArchiveSummary,
  retryPrescriptionArchive
} from '@/api/business/prescription-task'
import {
  deleteBusiPrescriptionTask,
  getBusiPrescriptionTaskPage,
  regenerateBusiPrescriptionZip
} from '@/api/business/prescription-task/busi-api'
import type { PrescriptionArchiveTask, PrescriptionTask } from '@/api/business/prescription-task/types'

const loading = ref(false)
const tableData = ref<PrescriptionTask[]>([])
const regenLoadingId = ref<string | null>(null)
const detailVisible = ref(false)
const current = ref<PrescriptionTask | null>(null)

const archiveDrawerVisible = ref(false)
const archiveLoading = ref(false)
const archiveTaskId = ref<string>('')
const archiveItems = ref<PrescriptionArchiveTask[]>([])
const archiveSummaryText = ref('')
const retryLoadingId = ref<string | null>(null)
const retryAllLoading = ref(false)

const searchForm = reactive({
  taskName: '',
  status: '' as '' | PrescriptionTask['status'],
  algorithmMode: '' as '' | PrescriptionTask['algorithmMode']
})

const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

function statusTagType(status?: string) {
  if (status === 'success') return 'success'
  if (status === 'failed') return 'danger'
  if (status === 'running') return 'warning'
  return 'info'
}

function archiveLabel(status?: string) {
  switch (status) {
    case 'success':
      return '已归档'
    case 'failed':
      return '失败'
    case 'partial':
      return '部分失败'
    case 'pending':
      return '排队中'
    case 'running':
      return '归档中'
    case 'cancelled':
      return '已取消'
    case 'none':
      return '未归档'
    default:
      return status || '未归档'
  }
}

function archiveTagType(status?: string) {
  switch (status) {
    case 'success':
      return 'success'
    case 'failed':
    case 'partial':
      return 'danger'
    case 'pending':
    case 'running':
      return 'warning'
    case 'cancelled':
      return 'info'
    default:
      return 'info'
  }
}

function zipLabel(status?: string) {
  switch (status) {
    case 'ready':
      return '已就绪'
    case 'pending':
      return '排队中'
    case 'running':
      return '生成中'
    case 'failed':
      return '失败'
    case 'missing':
      return '未生成'
    default:
      return status || '未生成'
  }
}

function zipTagType(status?: string) {
  if (status === 'ready') return 'success'
  if (status === 'failed') return 'danger'
  if (status === 'pending' || status === 'running') return 'warning'
  return 'info'
}

async function fetchPageData() {
  loading.value = true
  const [err, res] = await to(
    getBusiPrescriptionTaskPage({
      pageNum: pagination.page,
      pageSize: pagination.size,
      taskName: searchForm.taskName || undefined,
      status: searchForm.status || undefined,
      algorithmMode: searchForm.algorithmMode || undefined
    })
  )
  loading.value = false
  if (err || !res) {
    ElMessage.error('加载失败')
    return
  }
  tableData.value = res.rows || []
  pagination.total = Number(res.total || 0)
}

function handleSearch() {
  pagination.page = 1
  fetchPageData()
}

function handleReset() {
  searchForm.taskName = ''
  searchForm.status = ''
  searchForm.algorithmMode = ''
  handleSearch()
}

function openDetail(row: PrescriptionTask) {
  current.value = row
  detailVisible.value = true
}

async function openArchiveDrawer(row: PrescriptionTask) {
  if (!row.id) return
  archiveTaskId.value = String(row.id)
  archiveDrawerVisible.value = true
  await fetchArchiveItems(row.id)
}

async function fetchArchiveItems(taskId: string | number) {
  archiveLoading.value = true
  const [err, res] = await to(getPrescriptionArchiveSummary(taskId))
  archiveLoading.value = false
  if (err || !res?.data) {
    ElMessage.error('加载归档明细失败')
    archiveItems.value = []
    archiveSummaryText.value = ''
    return
  }
  const summary = res.data
  archiveItems.value = summary.items || []
  archiveSummaryText.value = `归档状态：${archiveLabel(summary.archiveStatus)}｜共 ${summary.total} 项，成功 ${summary.success}，失败 ${summary.failed}，排队 ${summary.pending}，归档中 ${summary.running}`
}

async function handleRetryOne(row: PrescriptionArchiveTask) {
  if (!row.id || row.status === 'success' || row.status === 'running') return
  retryLoadingId.value = row.id
  const [err] = await to(retryPrescriptionArchive(row.id))
  retryLoadingId.value = null
  if (err) {
    ElMessage.error('归档重试入队失败')
    return
  }
  ElMessage.success('归档重试已提交')
  await fetchArchiveItems(archiveTaskId.value)
}

async function handleRetryAll() {
  const failed = archiveItems.value.filter((i) => i.status === 'failed' || i.status === 'cancelled')
  if (!failed.length) return
  try {
    await ElMessageBox.confirm(`确认重试 ${failed.length} 个失败归档项？`, '归档重试', { type: 'warning' })
  } catch {
    return
  }
  retryAllLoading.value = true
  let ok = 0
  for (const item of failed) {
    if (!item.id) continue
    const [err] = await to(retryPrescriptionArchive(item.id))
    if (!err) ok += 1
  }
  retryAllLoading.value = false
  ElMessage.success(`已提交 ${ok}/${failed.length} 个归档项重试`)
  await fetchArchiveItems(archiveTaskId.value)
}

async function handleRegenZip(row: PrescriptionTask) {
  if (!row.id) return
  try {
    await ElMessageBox.confirm('确认重新生成该任务的 ZIP 并上传 MinIO？', 'ZIP 重建', { type: 'warning' })
  } catch {
    return
  }
  regenLoadingId.value = row.id
  const [err] = await to(regenerateBusiPrescriptionZip(row.id))
  regenLoadingId.value = null
  if (err) {
    ElMessage.error('ZIP 重建入队失败')
    return
  }
  ElMessage.success('ZIP 重建任务已入队')
  fetchPageData()
}

async function handleDelete(row: PrescriptionTask) {
  if (!row.id) return
  try {
    await ElMessageBox.confirm(`确认删除任务「${row.taskName || row.id}」？不可恢复。`, '删除确认', {
      type: 'warning'
    })
  } catch {
    return
  }
  const [err] = await to(deleteBusiPrescriptionTask(row.id))
  if (err) {
    ElMessage.error('删除失败')
    return
  }
  ElMessage.success('已删除')
  if (archiveDrawerVisible.value) {
    archiveDrawerVisible.value = false
  }
  fetchPageData()
}

onMounted(fetchPageData)
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.search-bar {
  margin-bottom: 12px;
}
.pagination {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}
.archive-drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding-right: 8px;
}
.archive-summary-text {
  margin-top: 12px;
  color: #909399;
  font-size: 12px;
}
</style>
