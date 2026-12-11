<template>
  <div class="admin-dict-type h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>字典类型管理</span>
          <el-button type="primary" :icon="Plus" @click="handleAdd">新增字典类型</el-button>
        </div>
      </template>

      <!-- 搜索栏 -->
      <div class="search-bar">
        <el-form :inline="true" :model="searchForm" class="search-form">
          <el-form-item label="字典名称">
            <el-input v-model="searchForm.dictName" placeholder="请输入字典名称" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="字典类型">
            <el-input v-model="searchForm.dictType" placeholder="请输入字典类型" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="searchForm.status" placeholder="请选择状态" clearable style="width: 220px">
              <el-option label="全部" value="" />
              <el-option v-for="opt in sys_status" :key="opt.value" :label="opt.label" :value="opt.value" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <!-- 字典类型表格 -->
      <el-table class="flex-1" v-loading="loading" :data="dictTypeList" stripe border style="width: 100%">
        <!-- <el-table-column type="index" label="序号" align="center" /> -->
        <!-- <el-table-column prop="dictId" label="字典ID" align="center" /> -->
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="dictName" label="字典名称" align="center" />
        <el-table-column prop="dictType" label="字典类型" align="center">
          <template #default="{ row }">
            <el-link type="primary" :underline="false" @click="handleDictTypeClick(row.dictType)">
              {{ row.dictType }}
            </el-link>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" align="center">
          <template #default="{ row }">
            <DictTag :options="sysStatusTagOptions" :value="normalizeSysStatusValue(row.status)" />
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" show-overflow-tooltip align="center" />
        <el-table-column label="操作" width="200" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link :icon="Edit" @click="handleEdit(row)">编辑</el-button>
            <el-button type="danger" link :icon="Delete" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination">
        <el-pagination v-model:current-page="pagination.page" v-model:page-size="pagination.size"
          :page-sizes="[10, 20, 50, 100]" :total="pagination.total" layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange" @current-change="handlePageChange" />
      </div>
    </el-card>

    <!-- 新增/编辑字典类型对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px" @close="handleDialogClose">
      <el-form ref="dictTypeFormRef" :model="dictTypeForm" :rules="dictTypeFormRules" label-width="100px">
        <el-form-item label="字典名称" prop="dictName">
          <el-input v-model="dictTypeForm.dictName" placeholder="请输入字典名称" />
        </el-form-item>
        <el-form-item label="字典类型" prop="dictType">
          <el-input v-model="dictTypeForm.dictType" placeholder="请输入字典类型（唯一标识）" :disabled="!!dictTypeForm.dictId" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="dictTypeForm.status">
            <el-radio v-for="opt in sys_status" :key="opt.value" :label="opt.value">
              {{ opt.label }}
            </el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input v-model="dictTypeForm.remark" type="textarea" :rows="3" placeholder="请输入备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed, toRefs, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search, Refresh, Edit, Delete } from '@element-plus/icons-vue'
import {
  getDictTypePageList,
  createDictType,
  updateDictType,
  deleteDictType
} from '@/api/system/dict-type'
import to from 'await-to-js'
import type { DictType, DictTypeStatus } from '@/api/system/dict-type/types'
import DictTag from '@/components/DictTag/index.vue'
import { useDict } from '@/utils/dict'

const router = useRouter()

// sys_status 字典：0 正常，1 停用
const { sys_status } = toRefs<any>(useDict('sys_status'))
type SysStatusValue = DictTypeStatus

const getDefaultSysStatus = (): SysStatusValue => {
  return String(sys_status.value[0]?.value ?? '') === '1' ? '1' : '0'
}

const sysStatusTagOptions = computed(() => {
  return (sys_status.value || []).map((opt: any) => ({
    ...opt,
    // 兜底为“0=正常(success) / 1=停用(danger)”视觉一致
    elTagType: opt.elTagType ?? (opt.value === '0' ? 'success' : opt.value === '1' ? 'danger' : 'primary')
  }))
})

// 兼容后端可能返回旧值：normal/disabled 或数字 0/1
const normalizeSysStatusValue = (value: unknown): SysStatusValue => {
  const s = String(value ?? '')
  if (s === '0' || s.toLowerCase() === 'normal') return '0'
  if (s === '1' || s.toLowerCase() === 'disabled') return '1'
  // 若字典已加载且返回值能匹配字典，则直接复用
  return getDefaultSysStatus()
}

// 搜索表单
const searchForm = reactive({
  dictName: '',
  dictType: '',
  status: '' as '' | SysStatusValue
})

// 字典类型列表
const dictTypeList = ref<DictType[]>([])
const loading = ref(false)

// 分页
const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

// 对话框
const dialogVisible = ref(false)
const dialogTitle = ref('新增字典类型')
const submitting = ref(false)
const dictTypeFormRef = ref<FormInstance>()

// 字典类型表单
const dictTypeForm = reactive({
  dictId: null as string | number | null,
  dictName: '',
  dictType: '',
  status: getDefaultSysStatus() as SysStatusValue,
  remark: ''
})

// 字典异步加载后：如果当前 status 不在字典选项中，则兜底到字典首项
watch(sys_status, (opts) => {
  if (!opts?.length) return
  const exists = opts.some((o: any) => String(o.value) === String(dictTypeForm.status))
  if (!exists) dictTypeForm.status = getDefaultSysStatus()
})

// 表单验证规则
const dictTypeFormRules: FormRules = {
  dictName: [
    { required: true, message: '请输入字典名称', trigger: 'blur' },
    { min: 1, max: 100, message: '字典名称长度在 1 到 100 个字符', trigger: 'blur' }
  ],
  dictType: [
    { required: true, message: '请输入字典类型', trigger: 'blur' },
    { min: 1, max: 100, message: '字典类型长度在 1 到 100 个字符', trigger: 'blur' },
    { pattern: /^[a-zA-Z0-9_-]+$/, message: '字典类型只能包含字母、数字、下划线和连字符', trigger: 'blur' }
  ],
  status: [
    { required: true, message: '请选择状态', trigger: 'change' }
  ]
}

// 获取字典类型列表
const getDictTypeList = async () => {
  loading.value = true
  try {
    // 构建查询参数，过滤空值
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.dictName?.trim()) {
      params.dictName = searchForm.dictName.trim()
    }
    if (searchForm.dictType?.trim()) {
      params.dictType = searchForm.dictType.trim()
    }
    if (searchForm.status !== '') {
      params.status = searchForm.status
    }

    const [err, res] = await to(getDictTypePageList(params))

    if (err) {
      ElMessage.error(err.message || '获取字典类型列表失败')
      dictTypeList.value = []
      pagination.total = 0
      return
    }

    // 接口返回格式固定为: { code: 200, rows: DictType[], total: number, msg: "success" }
    if (res && res.code === 200) {
      dictTypeList.value = (res.rows || []) as DictType[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取字典类型列表失败')
      dictTypeList.value = []
      pagination.total = 0
    }
  } catch (error: any) {
    ElMessage.error(error.message || '获取字典类型列表失败')
    dictTypeList.value = []
    pagination.total = 0
  } finally {
    loading.value = false
  }
}

// 搜索
const handleSearch = () => {
  pagination.page = 1
  getDictTypeList()
}

// 重置
const handleReset = () => {
  searchForm.dictName = ''
  searchForm.dictType = ''
  searchForm.status = ''
  pagination.page = 1
  getDictTypeList()
}

// 新增字典类型
const handleAdd = () => {
  dialogTitle.value = '新增字典类型'
  dialogVisible.value = true
  resetForm()
}

// 编辑字典类型
const handleEdit = (row: DictType) => {
  dialogTitle.value = '编辑字典类型'
  dialogVisible.value = true
  dictTypeForm.dictId = row.dictId ?? null
  dictTypeForm.dictName = row.dictName || ''
  dictTypeForm.dictType = row.dictType || ''
  dictTypeForm.status = normalizeSysStatusValue(row.status)
  dictTypeForm.remark = row.remark || ''
}

// 删除字典类型
const handleDelete = async (row: DictType) => {
  try {
    await ElMessageBox.confirm(`确定要删除字典类型 "${row.dictName || row.dictType}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })

    if (row.dictId == null) return
    const [err, res] = await to(deleteDictType(row.dictId))

    if (err) {
      ElMessage.error(err.message || '删除字典类型失败')
      return
    }

    if (res && String(res.code) === '200') {
      ElMessage.success('删除成功')
      getDictTypeList()
    } else {
      ElMessage.error(res?.msg || '删除字典类型失败')
    }
  } catch {
    // 用户取消
  }
}

// 提交表单
const handleSubmit = async () => {
  if (!dictTypeFormRef.value) return

  await dictTypeFormRef.value.validate(async (valid) => {
    if (!valid) return

    submitting.value = true
    try {
      if (dictTypeForm.dictId) {
        // 更新字典类型
        const { dictId, status, ...updateData } = dictTypeForm
        const payload = { ...updateData, status }
        const [err, res] = await to(updateDictType(dictId, payload))

        if (err) {
          ElMessage.error(err.message || '更新字典类型失败')
          submitting.value = false
          return
        }

        if (res && String(res.code) === '200') {
          ElMessage.success('更新成功')
          dialogVisible.value = false
          getDictTypeList()
        } else {
          ElMessage.error(res?.msg || '更新字典类型失败')
        }
      } else {
        // 创建字典类型
        const { dictId, status, ...createData } = dictTypeForm
        const payload = { ...createData, status }
        const [err, res] = await to(createDictType(payload))

        if (err) {
          ElMessage.error(err.message || '创建字典类型失败')
          submitting.value = false
          return
        }

        if (res && String(res.code) === '200') {
          ElMessage.success('创建成功')
          dialogVisible.value = false
          getDictTypeList()
        } else {
          ElMessage.error(res?.msg || '创建字典类型失败')
        }
      }
    } catch (error: any) {
      ElMessage.error(error.message || (dictTypeForm.dictId ? '更新字典类型失败' : '创建字典类型失败'))
    } finally {
      submitting.value = false
    }
  })
}

// 重置表单
const resetForm = () => {
  dictTypeForm.dictId = null
  dictTypeForm.dictName = ''
  dictTypeForm.dictType = ''
  dictTypeForm.status = getDefaultSysStatus()
  dictTypeForm.remark = ''
  dictTypeFormRef.value?.clearValidate()
}

// 对话框关闭
const handleDialogClose = () => {
  resetForm()
}

// 分页大小改变
const handleSizeChange = () => {
  getDictTypeList()
}

// 页码改变
const handlePageChange = () => {
  getDictTypeList()
}

// 点击字典类型跳转到字典数据页面
const handleDictTypeClick = (dictType: string) => {
  router.push({
    name: 'AdminDictData',
    query: {
      dict_type: dictType
    }
  })
}

onMounted(() => {
  getDictTypeList()
})
</script>

<style lang="scss" scoped>
.admin-dict-type {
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
}
</style>
