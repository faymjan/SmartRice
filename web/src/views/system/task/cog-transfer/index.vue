<template>
  <div class="cog-transfer-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>COG 文件转换</span>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm">
          <el-form-item label="处方任务ID">
            <el-input v-model="searchForm.prescriptionTaskId" clearable style="width: 220px" placeholder="处方任务ID" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="searchForm.status" clearable style="width: 140px" placeholder="全部">
              <el-option value="pending" label="排队中" />
              <el-option value="running" label="转换中" />
              <el-option value="success" label="成功" />
              <el-option value="failed" label="失败" />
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
        <el-table-column prop="prescriptionTaskId" label="处方任务ID" min-width="160" align="center" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" min-width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="progress" label="进度" min-width="120" align="center">
          <template #default="{ row }">
            <el-progress
              :percentage="Number(row.progress) || 0"
              :stroke-width="6"
              :show-text="true"
            />
          </template>
        </el-table-column>
        <el-table-column prop="message" label="消息" min-width="160" align="center" show-overflow-tooltip />
        <el-table-column prop="crs" label="坐标系" min-width="120" align="center" />
        <el-table-column prop="width" label="尺寸" min-width="120" align="center">
          <template #default="{ row }">
            <span v-if="row.width">{{ row.width }} × {{ row.height }}</span>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="retryCount" label="重试" min-width="70" align="center" />
        <el-table-column prop="errorMessage" label="错误" min-width="180" align="center" show-overflow-tooltip />
        <el-table-column prop="updateTime" label="更新时间" min-width="160" align="center" />
        <el-table-column label="操作" width="160" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              :disabled="row.status !== 'success'"
              @click="handlePreview(row)"
            >
              预览
            </el-button>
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

    <CogTransferPreviewDialog v-model:visible="previewVisible" :task="previewTask" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import to from 'await-to-js'
import { getBusiCogTransferPage, retryBusiCogTransfer } from '@/api/business/prescription-task/busi-api'
import type { CogTransferTask } from '@/api/business/prescription-task/types'
import CogTransferPreviewDialog from './CogTransferPreviewDialog.vue'

const loading = ref(false)
const tableData = ref<CogTransferTask[]>([])
const retryLoadingId = ref<string | null>(null)
const previewVisible = ref(false)
const previewTask = ref<CogTransferTask | null>(null)

const searchForm = reactive({
  prescriptionTaskId: '',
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
      return '排队中'
    case 'running':
      return '转换中'
    case 'success':
      return '成功'
    case 'failed':
      return '失败'
    default:
      return status || '-'
  }
}

function statusTagType(status?: string) {
  switch (status) {
    case 'success':
      return 'success'
    case 'failed':
      return 'danger'
    case 'running':
      return 'warning'
    default:
      return 'info'
  }
}

async function fetchPageData() {
  loading.value = true
  const [err, res] = await to(
    getBusiCogTransferPage({
      pageNum: pagination.page,
      pageSize: pagination.size,
      prescriptionTaskId: searchForm.prescriptionTaskId || undefined,
      status: searchForm.status || undefined
    })
  )
  loading.value = false
  if (err || !res) {
    ElMessage.error('加载失败')
    return
  }
  const data = res as { rows?: CogTransferTask[]; total?: number; data?: CogTransferTask[] }
  tableData.value = (data.rows || data.data || []).map((row) => ({
    ...row,
    id: row.id || row.prescriptionTaskId,
    prescriptionTaskId: row.prescriptionTaskId || row.id
  }))
  pagination.total = Number(data.total || 0)
}

function handleSearch() {
  pagination.page = 1
  fetchPageData()
}

function handleReset() {
  searchForm.prescriptionTaskId = ''
  searchForm.status = ''
  handleSearch()
}

async function handleRetry(row: CogTransferTask) {
  if (!row.id) return
  try {
    await ElMessageBox.confirm('确认重新提交该任务的 COG 转换？', '重试确认', { type: 'warning' })
  } catch {
    return
  }
  retryLoadingId.value = row.id
  const [err] = await to(retryBusiCogTransfer(row.id))
  retryLoadingId.value = null
  if (err) {
    ElMessage.error('重试提交失败')
    return
  }
  ElMessage.success('COG 转换重试已提交')
  fetchPageData()
}

function handlePreview(row: CogTransferTask) {
  if (row.status !== 'success' || !row.prescriptionTaskId) {
    ElMessage.warning('仅成功任务可预览')
    return
  }
  previewTask.value = row
  previewVisible.value = true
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
</style>
