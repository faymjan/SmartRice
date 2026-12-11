<template>
  <div class="admin-dict-data h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>字典数据管理</span>
          <div class="card-header-actions">
            <el-button type="primary" :icon="Plus" @click="handleAdd">新增字典数据</el-button>
            <el-button :icon="Close" @click="handleClose">关闭</el-button>
          </div>
        </div>
      </template>

      <!-- 搜索栏 -->
      <div class="search-bar">
        <el-form :inline="true" :model="searchForm" class="search-form">
          <el-form-item label="字典类型">
            <el-select
              v-model="searchForm.dictType"
              placeholder="请选择字典类型"
              clearable
              style="width: 220px"
              @change="handleDictTypeChange"
            >
              <el-option label="全部" value="" />
              <el-option
                v-for="opt in dictTypeOptions"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="字典标签">
            <el-input v-model="searchForm.dictLabel" placeholder="请输入字典标签" clearable style="width: 220px" />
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

      <!-- 字典数据表格 -->
      <el-table class="flex-1" v-loading="loading" :data="dictDataList" stripe border style="width: 100%">
        <!-- <el-table-column type="index" label="序号" width="60" align="center" /> -->
        <el-table-column type="index" label="序号" width="60" align="center" />
        <!-- <el-table-column prop="dictCode" label="字典编码" align="center" /> -->
        <el-table-column prop="dictLabel" label="字典标签" align="center">
          <template #default="{ row }">
            <el-tag :type="resolveTagTypeFromListClass(row.listClass)">
              {{ row.dictLabel }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="dictValue" label="字典键值" align="center" />
        <el-table-column prop="dictType" label="字典类型" align="center" />
        <el-table-column prop="isDefault" label="是否默认" align="center">
          <template #default="{ row }">
            <DictTag :options="sysYesNoTagOptions" :value="row.isDefault" />
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" align="center">
          <template #default="{ row }">
            <DictTag :options="sysStatusTagOptions" :value="row.status" />
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" align="center" />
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

    <!-- 新增/编辑字典数据对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="700px" @close="handleDialogClose">
      <el-form ref="dictDataFormRef" :model="dictDataForm" :rules="dictDataFormRules" label-width="100px">
        <el-form-item label="字典类型" prop="dictType">
          <el-select
            v-model="dictDataForm.dictType"
            placeholder="请选择字典类型"
            clearable
            style="width: 100%"
          >
            <el-option
              v-for="opt in dictTypeOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="字典标签" prop="dictLabel">
          <el-input v-model="dictDataForm.dictLabel" placeholder="请输入字典标签" />
        </el-form-item>
        <el-form-item label="字典键值" prop="dictValue">
          <el-input v-model="dictDataForm.dictValue" placeholder="请输入字典键值" />
        </el-form-item>
        <el-form-item label="字典排序" prop="dictSort">
          <el-input-number v-model="dictDataForm.dictSort" :min="0" :max="9999" placeholder="请输入排序"
            style="width: 100%" />
        </el-form-item>
        <el-form-item label="样式属性" prop="cssClass">
          <el-input v-model="dictDataForm.cssClass" placeholder="请输入样式属性（如：primary、success等）" />
        </el-form-item>
        <el-form-item label="表格回显样式" prop="listClass">
          <el-select v-model="dictDataForm.listClass" placeholder="请选择表格回显样式" clearable style="width: 100%">
            <el-option label="默认" value="default" />
            <el-option label="主要" value="primary" />
            <el-option label="成功" value="success" />
            <el-option label="信息" value="info" />
            <el-option label="警告" value="warning" />
            <el-option label="危险" value="danger" />
          </el-select>
        </el-form-item>
        <el-form-item label="是否默认" prop="isDefault">
          <el-radio-group v-model="dictDataForm.isDefault">
            <el-radio v-for="opt in sys_yes_no" :key="opt.value" :label="opt.value">
              {{ opt.label }}
            </el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="dictDataForm.status">
            <el-radio v-for="opt in sys_status" :key="opt.value" :label="opt.value">
              {{ opt.label }}
            </el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input v-model="dictDataForm.remark" type="textarea" :rows="3" placeholder="请输入备注" />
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
import { ref, reactive, onMounted, computed, watch, toRefs } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search, Refresh, Edit, Delete, Close } from '@element-plus/icons-vue'
import {
  getDictDataPageList,
  createDictData,
  updateDictData,
  deleteDictData
} from '@/api/system/dict-data'
import to from 'await-to-js'
import type { DictData, DictDataStatus } from '@/api/system/dict-data/types'
import { getDictTypeListIdName } from '@/api/system/dict-type'
import { useDict } from '@/utils/dict'
import DictTag from '@/components/DictTag/index.vue'

const route = useRoute()
const router = useRouter()

// 表格字典标签：根据后端字典返回的 listClass 决定 el-tag 的 type
const resolveTagTypeFromListClass = (listClass: unknown): string | undefined => {
  const lc = String(listClass ?? '').trim()
  // listClass 为 default/空：按 el-tag 默认样式渲染
  if (lc === '' || lc === 'default') return undefined
  return lc === 'primary' || lc === 'success' || lc === 'info' || lc === 'warning' || lc === 'danger' ? lc : 'primary'
}

const { sys_status, sys_yes_no } = toRefs<any>(useDict('sys_status', 'sys_yes_no'));

type SysStatusValue = DictDataStatus

const normalizeSysStatusValue = (value: unknown): SysStatusValue => {
  return String(value ?? '') === '1' ? '1' : '0'
}

const getDefaultSysStatus = (): SysStatusValue => {
  return normalizeSysStatusValue(sys_status.value[0]?.value)
}

const sysStatusTagOptions = computed(() => {
  return (sys_status.value || []).map((opt: any) => ({
    ...opt,
    // sys_status 字典可能不带 elTagType，这里兜底保持 0/1 与正常/停用的视觉一致
    elTagType: opt.elTagType ?? (opt.value === '0' ? 'success' : opt.value === '1' ? 'danger' : 'info')
  }))
})

type SysYesNoValue = string

const getDefaultSysYesNo = (): SysYesNoValue => {
  return sys_yes_no.value?.[0]?.value ?? 'N'
}

const sysYesNoTagOptions = computed(() => {
  return (sys_yes_no.value || []).map((opt: any) => ({
    ...opt,
    // sys_yes_no 字典可能不带 elTagType，这里根据 value 值做兜底
    elTagType: opt.elTagType ?? (opt.value === 'Y' ? 'success' : opt.value === 'N' ? 'info' : 'primary')
  }))
})

// 新增/重置时的 dictType 默认值：来自路由参数初始化
const routeDictType = ref<string>('')

// 搜索表单
const searchForm = reactive({
  dictType: '',
  dictLabel: '',
  status: '' as '' | SysStatusValue
})

// 搜索栏 dictType 切换时联动：路由参数 + 表单回填 + 刷新列表
const handleDictTypeChange = async (val: string | null) => {
  const nextDictType = (val ?? '').trim()
  routeDictType.value = nextDictType
  dictDataForm.dictType = nextDictType
  pagination.page = 1

  // 同步路由参数，保证刷新/分享地址后还能恢复当前筛选条件
  await router.replace({
    path: route.path,
    query: {
      ...route.query,
      dict_type: nextDictType || undefined
    }
  })

  getDictDataList()
}

// 字典数据列表
const dictDataList = ref<DictData[]>([])
const loading = ref(false)

// 分页
const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

// 对话框
const dialogVisible = ref(false)
const dialogTitle = ref('新增字典数据')
const submitting = ref(false)
const dictDataFormRef = ref<FormInstance>()

// 字典数据表单
const dictDataForm = reactive({
  dictCode: null as string | number | null,
  dictSort: 0,
  dictLabel: '',
  dictValue: '',
  dictType: '',
  cssClass: '',
  listClass: '',
  isDefault: getDefaultSysYesNo(),
  status: '0' as SysStatusValue,
  remark: ''
})

// 字典异步加载后，如果当前 status 不在字典选项中，则把它纠正为字典首项，避免提交发错值
watch(sys_status, (opts) => {
  if (!opts.length) return
  const exists = opts.some((o: any) => o.value === dictDataForm.status)
  if (!exists) {
    dictDataForm.status = normalizeSysStatusValue(opts[0].value)
  }
})

// 同理：异步加载 isDefault 字典后，兜底校正当前值，避免出现非字典选项
watch(sys_yes_no, (opts) => {
  if (!opts?.length) return
  const exists = opts.some((o: any) => o.value === dictDataForm.isDefault)
  if (!exists) {
    dictDataForm.isDefault = getDefaultSysYesNo()
  }
})

// 弹窗中“字典类型”下拉选项（来自 SysDictTypeController#listIdName）
const dictTypeOptions = ref<Array<{ label: string; value: string }>>([])

// 表单验证规则
const dictDataFormRules: FormRules = {
  dictType: [
    { required: true, message: '请选择字典类型', trigger: 'change' }
  ],
  dictLabel: [
    { required: true, message: '请输入字典标签', trigger: 'blur' },
    { min: 1, max: 100, message: '字典标签长度在 1 到 100 个字符', trigger: 'blur' }
  ],
  dictValue: [
    { required: true, message: '请输入字典键值', trigger: 'blur' },
    { min: 1, max: 100, message: '字典键值长度在 1 到 100 个字符', trigger: 'blur' }
  ],
  dictSort: [
    { required: true, message: '请输入字典排序', trigger: 'blur' },
    { type: 'number', min: 0, max: 9999, message: '排序值在 0 到 9999 之间', trigger: 'blur' }
  ],
  status: [
    { required: true, message: '请选择状态', trigger: 'change' }
  ],
  isDefault: [
    { required: true, message: '请选择是否默认', trigger: 'change' }
  ]
}

// 获取字典数据列表
const getDictDataList = async () => {
  loading.value = true
  try {
    // 构建查询参数，过滤空值
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.dictType?.trim()) {
      params.dictType = searchForm.dictType.trim()
    }
    if (searchForm.dictLabel?.trim()) {
      params.dictLabel = searchForm.dictLabel.trim()
    }
    if (searchForm.status !== '') {
      params.status = searchForm.status
    }

    const [err, res] = await to(getDictDataPageList(params))

    if (err) {
      ElMessage.error(err.message || '获取字典数据列表失败')
      dictDataList.value = []
      pagination.total = 0
      return
    }

    // 接口返回格式固定为: { code: 200, rows: DictData[], total: number, msg: "success" }
    if (res && res.code === 200) {
      dictDataList.value = (res.rows || []) as DictData[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取字典数据列表失败')
      dictDataList.value = []
      pagination.total = 0
    }
  } catch (error: any) {
    ElMessage.error(error.message || '获取字典数据列表失败')
    dictDataList.value = []
    pagination.total = 0
  } finally {
    loading.value = false
  }
}

// 搜索
const handleSearch = () => {
  pagination.page = 1
  getDictDataList()
}

// 重置
const handleReset = () => {
  searchForm.dictType = ''
  searchForm.dictLabel = ''
  searchForm.status = ''
  pagination.page = 1
  getDictDataList()
}

// 新增字典数据
const handleAdd = async () => {
  dialogTitle.value = '新增字典数据'
  // 弹框展示前拉取最新字典类型下拉数据，避免编辑/新增时选项滞后
  await getDictTypeOptions()
  dialogVisible.value = true
  resetForm()
}

// 编辑字典数据
const handleEdit = async (row: DictData) => {
  dialogTitle.value = '编辑字典数据'
  // 弹框展示前拉取最新字典类型下拉数据，避免 dictType 对应 label 未及时渲染
  await getDictTypeOptions()
  dialogVisible.value = true
  dictDataForm.dictCode = row.dictCode ?? null
  dictDataForm.dictSort = row.dictSort || 0
  dictDataForm.dictLabel = row.dictLabel || ''
  dictDataForm.dictValue = row.dictValue || ''
  dictDataForm.dictType = row.dictType || ''
  dictDataForm.cssClass = row.cssClass || ''
  dictDataForm.listClass = row.listClass || ''
  const rowIsDefault = String(row.isDefault ?? '')
  dictDataForm.isDefault = sys_yes_no.value.some((o: any) => o.value === rowIsDefault) ? rowIsDefault : getDefaultSysYesNo()
  const rowStatus = String(row.status ?? '')
  dictDataForm.status = sys_status.value.some((o: any) => o.value === rowStatus)
    ? normalizeSysStatusValue(rowStatus)
    : getDefaultSysStatus()
  dictDataForm.remark = row.remark || ''
}

// 删除字典数据
const handleDelete = async (row: DictData) => {
  try {
    await ElMessageBox.confirm(`确定要删除字典数据 "${row.dictLabel || row.dictValue}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })

    if (row.dictCode == null) return
    const [err, res] = await to(deleteDictData(row.dictCode))

    if (err) {
      ElMessage.error(err.message || '删除字典数据失败')
      return
    }

    if (res && String(res.code) === '200') {
      ElMessage.success('删除成功')
      getDictDataList()
    } else {
      ElMessage.error(res?.msg || '删除字典数据失败')
    }
  } catch {
    // 用户取消
  }
}

// 提交表单
const handleSubmit = async () => {
  if (!dictDataFormRef.value) return

  await dictDataFormRef.value.validate(async (valid) => {
    if (!valid) return

    submitting.value = true
    try {
      if (dictDataForm.dictCode) {
        // 更新字典数据
        const { dictCode, status, ...updateData } = dictDataForm
        const payload = { ...updateData, status }
        const [err, res] = await to(updateDictData(dictCode, payload))

        if (err) {
          ElMessage.error(err.message || '更新字典数据失败')
          submitting.value = false
          return
        }

        if (res && String(res.code) === '200') {
          ElMessage.success('更新成功')
          dialogVisible.value = false
          getDictDataList()
        } else {
          ElMessage.error(res?.msg || '更新字典数据失败')
        }
      } else {
        // 创建字典数据
        const { dictCode, status, ...createData } = dictDataForm
        const payload = { ...createData, status }
        const [err, res] = await to(createDictData(payload))

        if (err) {
          ElMessage.error(err.message || '创建字典数据失败')
          submitting.value = false
          return
        }

        if (res && String(res.code) === '200') {
          ElMessage.success('创建成功')
          dialogVisible.value = false
          getDictDataList()
        } else {
          ElMessage.error(res?.msg || '创建字典数据失败')
        }
      }
    } catch (error: any) {
      ElMessage.error(error.message || (dictDataForm.dictCode ? '更新字典数据失败' : '创建字典数据失败'))
    } finally {
      submitting.value = false
    }
  })
}

// 重置表单
const resetForm = () => {
  dictDataForm.dictCode = null
  dictDataForm.dictSort = 0
  dictDataForm.dictLabel = ''
  dictDataForm.dictValue = ''
  dictDataForm.dictType = routeDictType.value || ''
  dictDataForm.cssClass = ''
  dictDataForm.listClass = ''
  dictDataForm.isDefault = getDefaultSysYesNo()
  dictDataForm.status = getDefaultSysStatus()
  dictDataForm.remark = ''
  dictDataFormRef.value?.clearValidate()
}

// 对话框关闭
const handleDialogClose = () => {
  resetForm()
}

// 分页大小改变
const handleSizeChange = () => {
  getDictDataList()
}

// 页码改变
const handlePageChange = () => {
  getDictDataList()
}

// 关闭按钮，跳转到字典类型页面
const handleClose = () => {
  router.push({
    name: 'AdminDictType'
  })
}

onMounted(() => {
  // 检查路由参数中是否有 dict_type，如果有则自动填充搜索表单并执行搜索
  const dictType = route.query.dict_type as string
  if (dictType) {
    routeDictType.value = dictType
    searchForm.dictType = dictType
    pagination.page = 1
  }
  getDictTypeOptions()
  getDictDataList()
})

// 获取字典类型下拉选项
const getDictTypeOptions = async () => {
  try {
    const [err, res] = await to(getDictTypeListIdName())
    if (err) {
      ElMessage.error(err.message || '获取字典类型失败')
      dictTypeOptions.value = []
      return
    }

    if (res && res.code === 200) {
      dictTypeOptions.value = (res.data || []).map((item: any) => ({
        label: item?.label ?? '',
        value: item?.value ?? ''
      })).filter((x) => x.value)
    } else {
      ElMessage.error(res?.msg || '获取字典类型失败')
      dictTypeOptions.value = []
    }
  } catch (e: any) {
    ElMessage.error(e.message || '获取字典类型失败')
    dictTypeOptions.value = []
  }
}
</script>

<style lang="scss" scoped>
.admin-dict-data {
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;

    .card-header-actions {
      display: flex;
      gap: $spacing-sm;
      align-items: center;
    }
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
