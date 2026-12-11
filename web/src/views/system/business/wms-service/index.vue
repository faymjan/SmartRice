<template>
  <div class="wms-service-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>WMS 服务管理</span>
          <el-button type="primary" :icon="Plus" @click="handleAdd">新增服务</el-button>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm">
          <el-form-item label="父节点ID">
            <el-input-number v-model="searchForm.parentId" :min="0" controls-position="right" />
          </el-form-item>
          <el-form-item label="节点类型">
            <el-select v-model="searchForm.nodeType" clearable style="width: 180px" placeholder="请选择节点类型">
              <el-option :value="1" label="分组" />
              <el-option :value="2" label="服务实例" />
            </el-select>
          </el-form-item>
          <el-form-item label="名称">
            <el-input v-model="searchForm.name" clearable style="width: 220px" placeholder="请输入名称" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="searchForm.status" clearable style="width: 140px" placeholder="请选择状态">
              <el-option :value="1" label="正常" />
              <el-option :value="0" label="禁用" />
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
        <el-table-column prop="id" label="ID" min-width="120" align="center" />
        <el-table-column prop="name" label="名称" min-width="160" align="center" />
        <el-table-column prop="nodeType" label="节点类型" min-width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.nodeType === 1 ? 'info' : 'success'">{{ row.nodeType === 1 ? '分组' : '服务实例' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="parentId" label="父节点ID" min-width="120" align="center" />
        <el-table-column prop="geoserverLayerName" label="图层名称" min-width="160" align="center" />
        <el-table-column prop="status" label="状态" min-width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">{{ row.status === 1 ? '正常' : '禁用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link :icon="Edit" @click="handleEdit(row)">编辑</el-button>
            <el-button type="danger" link :icon="Delete" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.size"
          :page-sizes="[10, 20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchPageData"
          @current-change="fetchPageData"
        />
      </div>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="860px" @close="resetForm">
      <el-form ref="formRef" :model="formData" :rules="formRules" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="节点类型" prop="nodeType">
              <el-select v-model="formData.nodeType" style="width: 100%">
                <el-option :value="1" label="分组" />
                <el-option :value="2" label="服务实例" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="父节点ID">
              <el-input-number v-model="formData.parentId" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="名称">
              <el-input v-model="formData.name" maxlength="128" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="样式名称">
              <el-input v-model="formData.styleName" maxlength="128" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="工作区">
              <el-input v-model="formData.geoserverWorkspace" maxlength="128" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="图层名称">
              <el-input v-model="formData.geoserverLayerName" maxlength="128" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="WMS地址">
              <el-input v-model="formData.geoserverWmsUrl" maxlength="512" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最大缩放">
              <el-input-number v-model="formData.geoserverWmsMaxZoom" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最小缩放">
              <el-input-number v-model="formData.geoserverWmsMinZoom" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-radio-group v-model="formData.status">
                <el-radio :label="1">正常</el-radio>
                <el-radio :label="0">禁用</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="排序">
              <el-input-number v-model="formData.sort" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="创建人" prop="createBy">
              <el-input v-model="formData.createBy" maxlength="64" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="更新人" prop="updateBy">
              <el-input v-model="formData.updateBy" maxlength="64" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="服务参数">
              <el-input v-model="formData.serviceParams" type="textarea" :rows="2" placeholder='JSON，如 {"k":"v"}' />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="扩展参数">
              <el-input v-model="formData.otherParams" type="textarea" :rows="2" placeholder='JSON，如 {"k":"v"}' />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="formData.remark" type="textarea" :rows="2" maxlength="500" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search, Refresh, Edit, Delete } from '@element-plus/icons-vue'
import to from 'await-to-js'
import { getWmsServicePageList, createWmsService, updateWmsService, deleteWmsService } from '@/api/business/wms-service'
import type { WmsService } from '@/api/business/wms-service/types'

const searchForm = reactive({
  parentId: undefined as number | undefined,
  nodeType: undefined as number | undefined,
  name: '',
  status: undefined as number | undefined
})

const tableData = ref<WmsService[]>([])
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const dialogTitle = ref('新增服务')
const formRef = ref<FormInstance>()

const pagination = reactive({ page: 1, size: 10, total: 0 })

const formData = reactive({
  id: null as number | null,
  parentId: 0,
  nodeType: 2,
  name: '',
  styleName: '',
  serviceParams: '{}',
  geoserverWorkspace: '',
  geoserverLayerName: '',
  geoserverWmsUrl: '',
  geoserverWmsMaxZoom: 18,
  geoserverWmsMinZoom: 0,
  otherParams: '{}',
  status: 1,
  sort: 0,
  remark: '',
  createBy: 'admin',
  updateBy: 'admin'
})

const formRules: FormRules = {
  nodeType: [{ required: true, message: '请选择节点类型', trigger: 'change' }],
  createBy: [{ required: true, message: '请输入创建人', trigger: 'blur' }],
  updateBy: [{ required: true, message: '请输入更新人', trigger: 'blur' }]
}

const fetchPageData = async () => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.parentId !== undefined) params.parentId = searchForm.parentId
    if (searchForm.nodeType !== undefined) params.nodeType = searchForm.nodeType
    if (searchForm.status !== undefined) params.status = searchForm.status
    if (searchForm.name.trim()) params.name = searchForm.name.trim()
    const [err, res] = await to(getWmsServicePageList(params))
    if (err) {
      ElMessage.error(err.message || '获取WMS服务列表失败')
      return
    }
    if (res && String(res.code) === '200') {
      tableData.value = (res.rows || []) as WmsService[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取WMS服务列表失败')
    }
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  pagination.page = 1
  fetchPageData()
}

const handleReset = () => {
  searchForm.parentId = undefined
  searchForm.nodeType = undefined
  searchForm.status = undefined
  searchForm.name = ''
  pagination.page = 1
  fetchPageData()
}

const handleAdd = () => {
  dialogTitle.value = '新增服务'
  dialogVisible.value = true
  resetForm()
}

const handleEdit = (row: WmsService) => {
  dialogTitle.value = '编辑服务'
  dialogVisible.value = true
  formData.id = row.id ?? null
  formData.parentId = row.parentId ?? 0
  formData.nodeType = row.nodeType ?? 2
  formData.name = row.name || ''
  formData.styleName = row.styleName || ''
  formData.serviceParams = row.serviceParams || '{}'
  formData.geoserverWorkspace = row.geoserverWorkspace || ''
  formData.geoserverLayerName = row.geoserverLayerName || ''
  formData.geoserverWmsUrl = row.geoserverWmsUrl || ''
  formData.geoserverWmsMaxZoom = row.geoserverWmsMaxZoom ?? 18
  formData.geoserverWmsMinZoom = row.geoserverWmsMinZoom ?? 0
  formData.otherParams = row.otherParams || '{}'
  formData.status = row.status ?? 1
  formData.sort = row.sort ?? 0
  formData.remark = row.remark || ''
  formData.createBy = row.createBy || 'admin'
  formData.updateBy = row.updateBy || 'admin'
}

const handleDelete = async (row: WmsService) => {
  try {
    await ElMessageBox.confirm(`确定删除服务“${row.name || row.id}”吗？`, '提示', { type: 'warning' })
    const [err, res] = await to(deleteWmsService(row.id as number))
    if (err) {
      ElMessage.error(err.message || '删除失败')
      return
    }
    if (res && String(res.code) === '200') {
      ElMessage.success('删除成功')
      fetchPageData()
    }
  } catch {
    // cancel
  }
}

const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const payload = {
        parentId: formData.parentId,
        nodeType: formData.nodeType,
        name: formData.name.trim() || undefined,
        styleName: formData.styleName.trim() || undefined,
        serviceParams: formData.serviceParams.trim() || '{}',
        geoserverWorkspace: formData.geoserverWorkspace.trim() || undefined,
        geoserverLayerName: formData.geoserverLayerName.trim() || undefined,
        geoserverWmsUrl: formData.geoserverWmsUrl.trim() || undefined,
        geoserverWmsMaxZoom: formData.geoserverWmsMaxZoom,
        geoserverWmsMinZoom: formData.geoserverWmsMinZoom,
        otherParams: formData.otherParams.trim() || '{}',
        status: formData.status,
        sort: formData.sort,
        remark: formData.remark.trim() || undefined,
        createBy: formData.createBy.trim(),
        updateBy: formData.updateBy.trim()
      }
      if (formData.id) {
        const [err, res] = await to(updateWmsService(formData.id, payload))
        if (err) {
          ElMessage.error(err.message || '更新失败')
          return
        }
        if (res && String(res.code) === '200') {
          ElMessage.success('更新成功')
          dialogVisible.value = false
          fetchPageData()
        }
      } else {
        const [err, res] = await to(createWmsService(payload))
        if (err) {
          ElMessage.error(err.message || '创建失败')
          return
        }
        if (res && String(res.code) === '200') {
          ElMessage.success('创建成功')
          dialogVisible.value = false
          fetchPageData()
        }
      }
    } finally {
      submitting.value = false
    }
  })
}

const resetForm = () => {
  formData.id = null
  formData.parentId = 0
  formData.nodeType = 2
  formData.name = ''
  formData.styleName = ''
  formData.serviceParams = '{}'
  formData.geoserverWorkspace = ''
  formData.geoserverLayerName = ''
  formData.geoserverWmsUrl = ''
  formData.geoserverWmsMaxZoom = 18
  formData.geoserverWmsMinZoom = 0
  formData.otherParams = '{}'
  formData.status = 1
  formData.sort = 0
  formData.remark = ''
  formData.createBy = 'admin'
  formData.updateBy = 'admin'
  formRef.value?.clearValidate()
}

onMounted(fetchPageData)
</script>

<style scoped lang="scss">
.wms-service-page {
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .search-bar {
    margin-bottom: $spacing-lg;
    padding: $spacing-md;
    background-color: $bg-page;
    border-radius: $radius-md;
  }
  .pagination {
    margin-top: $spacing-lg;
    display: flex;
    justify-content: flex-end;
  }
}
</style>
