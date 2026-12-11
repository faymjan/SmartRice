<template>
  <div class="admin-config h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>系统配置</span>
          <el-button type="primary" :icon="Plus" @click="handleAdd">新增配置</el-button>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm" class="search-form">
          <el-form-item label="参数名称">
            <el-input v-model="searchForm.configName" placeholder="请输入参数名称" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="参数键名">
            <el-input v-model="searchForm.configKey" placeholder="请输入参数键名" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="系统内置">
            <el-select v-model="searchForm.configType" placeholder="请选择" clearable style="width: 220px">
              <el-option label="是" value="Y" />
              <el-option label="否" value="N" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-table class="flex-1" v-loading="loading" :data="configList" stripe border style="width: 100%">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="configName" label="参数名称" min-width="160" align="center"/>
        <el-table-column prop="configKey" label="参数键名" min-width="220" align="center" />
        <el-table-column prop="configValue" label="参数键值" min-width="220" align="center" show-overflow-tooltip>
          <template #default="{ row }">
            <el-tooltip :content="row.configValue || '-'" placement="top" :show-after="300">
              <span class="truncate-cell">{{ row.configValue || '-' }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="configType" label="系统内置" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="String(row.configType || 'N') === 'Y' ? 'warning' : 'info'">
              {{ String(row.configType || 'N') === 'Y' ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="180" align="center" />
        <el-table-column label="操作" width="180" align="center" fixed="right">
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
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px" @close="handleDialogClose">
      <el-form ref="configFormRef" :model="configForm" :rules="configFormRules" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="24">
            <el-form-item label="参数名称" prop="configName">
              <el-input v-model="configForm.configName" maxlength="100" show-word-limit placeholder="请输入参数名称" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="参数键名" prop="configKey">
              <el-input v-model="configForm.configKey" maxlength="100" show-word-limit placeholder="请输入参数键名" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="系统内置" prop="configType">
              <el-radio-group v-model="configForm.configType">
                <el-radio label="Y">是</el-radio>
                <el-radio label="N">否</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="参数键值" prop="configValue">
              <el-input
                v-model="configForm.configValue"
                type="textarea"
                :rows="3"
                maxlength="500"
                show-word-limit
                placeholder="请输入参数键值"
              />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注" prop="remark">
              <el-input
                v-model="configForm.remark"
                type="textarea"
                :rows="3"
                maxlength="500"
                show-word-limit
                placeholder="请输入备注（可选）"
              />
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
import {
  getSysConfigPageList,
  createSysConfig,
  updateSysConfig,
  deleteSysConfig
} from '@/api/system/config'
import type { SysConfig } from '@/api/system/config/types'

const searchForm = reactive({
  configName: '',
  configKey: '',
  configType: ''
})

const loading = ref(false)
const configList = ref<SysConfig[]>([])

const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

const dialogVisible = ref(false)
const dialogTitle = ref('新增配置')
const submitting = ref(false)
const configFormRef = ref<FormInstance>()

const configForm = reactive({
  configId: '' as string,
  configName: '',
  configKey: '',
  configValue: '',
  configType: 'N',
  remark: ''
})

const configFormRules: FormRules = {
  configName: [
    { required: true, message: '请输入参数名称', trigger: 'blur' },
    { max: 100, message: '参数名称长度不能超过100', trigger: 'blur' }
  ],
  configKey: [
    { required: true, message: '请输入参数键名', trigger: 'blur' },
    { max: 100, message: '参数键名长度不能超过100', trigger: 'blur' }
  ],
  configValue: [
    { required: true, message: '请输入参数键值', trigger: 'blur' },
    { max: 500, message: '参数键值长度不能超过500', trigger: 'blur' }
  ],
  configType: [{ required: true, message: '请选择系统内置类型', trigger: 'change' }]
}

const getConfigList = async () => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.configName.trim()) params.configName = searchForm.configName.trim()
    if (searchForm.configKey.trim()) params.configKey = searchForm.configKey.trim()
    if (searchForm.configType.trim()) params.configType = searchForm.configType.trim()

    const [err, res] = await to(getSysConfigPageList(params))
    if (err) {
      ElMessage.error(err.message || '获取系统配置列表失败')
      configList.value = []
      pagination.total = 0
      return
    }
    if (res && String(res.code) === '200') {
      configList.value = (res.rows || []) as SysConfig[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取系统配置列表失败')
      configList.value = []
      pagination.total = 0
    }
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  pagination.page = 1
  getConfigList()
}

const handleReset = () => {
  searchForm.configName = ''
  searchForm.configKey = ''
  searchForm.configType = ''
  pagination.page = 1
  getConfigList()
}

const handleAdd = () => {
  dialogTitle.value = '新增配置'
  dialogVisible.value = true
  resetForm()
}

const handleEdit = (row: SysConfig) => {
  dialogTitle.value = '编辑配置'
  dialogVisible.value = true
  configForm.configId = String(row.configId || '')
  configForm.configName = row.configName || ''
  configForm.configKey = row.configKey || ''
  configForm.configValue = row.configValue || ''
  configForm.configType = row.configType || 'N'
  configForm.remark = row.remark || ''
}

const handleDelete = async (row: SysConfig) => {
  try {
    await ElMessageBox.confirm(`确定删除参数“${row.configName || row.configKey}”吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    const [err, res] = await to(deleteSysConfig(String(row.configId || '')))
    if (err) {
    //   ElMessage.error(err.message || '删除失败')
      return
    }
    if (res && String(res.code) === '200') {
      ElMessage.success('删除成功')
      getConfigList()
    }
  } catch {
    // 用户取消
  }
}

const handleSubmit = async () => {
  if (!configFormRef.value) return
  await configFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const payload = {
        configName: configForm.configName.trim(),
        configKey: configForm.configKey.trim(),
        configValue: configForm.configValue.trim(),
        configType: configForm.configType,
        remark: configForm.remark?.trim() || undefined
      }
      if (configForm.configId) {
        const [err, res] = await to(updateSysConfig(configForm.configId, payload))
        if (err) {
          ElMessage.error(err.message || '更新失败')
          return
        }
        if (res && String(res.code) === '200') {
          ElMessage.success('更新成功')
          dialogVisible.value = false
          getConfigList()
        } else {
          ElMessage.error(res?.msg || '更新失败')
        }
      } else {
        const [err, res] = await to(createSysConfig(payload))
        if (err) {
          ElMessage.error(err.message || '创建失败')
          return
        }
        if (res && String(res.code) === '200') {
          ElMessage.success('创建成功')
          dialogVisible.value = false
          getConfigList()
        } else {
          ElMessage.error(res?.msg || '创建失败')
        }
      }
    } finally {
      submitting.value = false
    }
  })
}

const resetForm = () => {
  configForm.configId = ''
  configForm.configName = ''
  configForm.configKey = ''
  configForm.configValue = ''
  configForm.configType = 'N'
  configForm.remark = ''
  configFormRef.value?.clearValidate()
}

const handleDialogClose = () => {
  resetForm()
}

const handleSizeChange = () => {
  getConfigList()
}

const handlePageChange = () => {
  getConfigList()
}

onMounted(() => {
  getConfigList()
})
</script>

<style lang="scss" scoped>
.admin-config {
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

    .search-form {
      margin: 0;
    }
  }

  .pagination {
    margin-top: $spacing-lg;
    display: flex;
    justify-content: flex-end;
  }

  .truncate-cell {
    display: inline-block;
    max-width: 200px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    vertical-align: middle;
  }
}
</style>