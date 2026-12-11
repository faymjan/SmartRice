<template>
  <div class="soil-field-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>作物地块管理</span>
          <el-button type="primary" :icon="Plus" @click="handleAdd">新增地块</el-button>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm">
          <!-- <el-form-item label="田块编码">
            <el-input v-model="searchForm.code" placeholder="请输入田块编码" clearable style="width: 220px" />
          </el-form-item> -->
          <el-form-item label="田块名称">
            <el-input v-model="searchForm.name" placeholder="请输入田块名称" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="作物类型">
            <el-select
              v-model="searchForm.cropType"
              placeholder="请选择作物类型"
              clearable
              style="width: 220px"
            >
              <el-option v-for="opt in sys_crop_type" :key="opt.value" :label="opt.label" :value="opt.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="面积区间(m2)">
            <div class="area-range flex items-center gap-2">
              <el-input-number
                v-model="searchForm.minArea"
                :min="0"
                :precision="2"
                :step="100"
                :controls="false"
                placeholder="最小面积"
                style="width: 140px"
              />
              <span class="text-[#909399]">~</span>
              <el-input-number
                v-model="searchForm.maxArea"
                :min="0"
                :precision="2"
                :step="100"
                :controls="false"
                placeholder="最大面积"
                style="width: 140px"
              />
            </div>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-table class="flex-1" v-loading="loading" :data="tableData" stripe border>
        <el-table-column type="index" width="60" label="序号" align="center" />
        <el-table-column label="田块编号" min-width="120" align="center">
          <template #default="{ row }">{{ fieldDisplayNumber(row) }}</template>
        </el-table-column>
        <el-table-column prop="name" label="田块名称" min-width="180" align="center" />
        <el-table-column prop="cropType" label="作物类型" min-width="120" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.cropType" size="small" effect="dark" :type="resolveCropTypeTagType(row.cropType)">
              {{ resolveCropTypeLabel(row.cropType) }}
            </el-tag>
            <span v-else class="text-gray-400">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="area" label="面积(m²)" min-width="200" align="center" show-overflow-tooltip />
        <!-- <el-table-column prop="updateTime" label="更新时间" min-width="170" align="center" /> -->
        <el-table-column label="操作" width="240" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="success" link @click="goFieldProfile(row)">档案录入</el-button>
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

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="680px" @close="resetForm">
      <el-form ref="formRef" :model="formData" :rules="formRules" label-width="90px">
        <el-form-item label="田块编码" prop="code">
          <el-input v-model="formData.code" maxlength="255" placeholder="请输入田块编码" />
        </el-form-item>
        <el-form-item label="田块名称" prop="name">
          <el-input v-model="formData.name" maxlength="255" placeholder="请输入田块名称" />
        </el-form-item>
        <el-form-item label="作物类型" prop="cropType">
          <el-select v-model="formData.cropType" placeholder="请选择作物类型" clearable style="width: 100%">
            <el-option v-for="opt in sys_crop_type" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="空间几何" prop="geom">
          <el-input v-model="formData.geom" type="textarea" :rows="3" placeholder="请输入 WKT 或其他几何字符串（可选）" />
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input v-model="formData.remark" type="textarea" :rows="3" maxlength="255" placeholder="请输入备注（可选）" />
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
import { fieldDisplayNumber } from '@/utils/field-display'
import { onMounted, reactive, ref, toRefs } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search, Refresh, Edit, Delete } from '@element-plus/icons-vue'
import to from 'await-to-js'
import {
  getSoilFieldPageList,
  createSoilField,
  updateSoilField,
  deleteSoilField
} from '@/api/business/soil-field'
import type { SoilField } from '@/api/business/soil-field/types'
import { useDict } from '@/utils/dict'
import type { ElTagType } from '@/api/types'

const searchForm = reactive({
  code: '',
  name: '',
  cropType: '',
  minArea: undefined as number | undefined,
  maxArea: undefined as number | undefined
})

const { sys_crop_type } = toRefs<any>(useDict('sys_crop_type'))
const router = useRouter()

const tableData = ref<SoilField[]>([])
const loading = ref(false)
const submitting = ref(false)

const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

const dialogVisible = ref(false)
const dialogTitle = ref('新增地块')
const formRef = ref<FormInstance>()

const formData = reactive({
  id: null as string | number | null,
  code: '',
  name: '',
  cropType: '',
  geom: '',
  remark: ''
})

const formRules: FormRules = {
  code: [{ max: 255, message: '长度不能超过 255', trigger: 'blur' }],
  name: [{ max: 255, message: '长度不能超过 255', trigger: 'blur' }],
  cropType: [{ max: 512, message: '长度不能超过 512', trigger: 'change' }]
}

const resolveCropTypeLabel = (value: string) => {
  const opt = (sys_crop_type.value || []).find((p: any) => String(p.value) === String(value))
  return opt?.label || value
}

const resolveCropTypeTagType = (_value: string): ElTagType | undefined => {
  // 字典接口若配置了 listClass，会映射为 elTagType；否则统一使用 info
  const opt = (sys_crop_type.value || []).find((p: any) => String(p.value) === String(_value))
  return opt?.elTagType || 'info'
}

const fetchPageData = async () => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.code.trim()) params.code = searchForm.code.trim()
    if (searchForm.name.trim()) params.name = searchForm.name.trim()
    if (searchForm.cropType) params.cropType = searchForm.cropType
    if (searchForm.minArea !== undefined) params.minArea = searchForm.minArea
    if (searchForm.maxArea !== undefined) params.maxArea = searchForm.maxArea
    const [err, res] = await to(getSoilFieldPageList(params))
    if (err) {
      ElMessage.error(err.message || '获取地块列表失败')
      return
    }
    if (res && String(res.code) === '200') {
      tableData.value = (res.rows || []) as SoilField[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取地块列表失败')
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
  searchForm.code = ''
  searchForm.name = ''
  searchForm.cropType = ''
  searchForm.minArea = undefined
  searchForm.maxArea = undefined
  pagination.page = 1
  fetchPageData()
}

const handleAdd = () => {
  dialogTitle.value = '新增地块'
  dialogVisible.value = true
  resetForm()
}

const goFieldProfile = (row: SoilField) => {
  if (!row.id) return
  router.push({ path: '/admin/system/business/field-profile', query: { fieldId: String(row.id) } })
}

const handleEdit = (row: SoilField) => {
  dialogTitle.value = '编辑地块'
  dialogVisible.value = true
  formData.id = row.id ?? null
  formData.code = row.code || ''
  formData.name = row.name || ''
  formData.cropType = row.cropType || ''
  formData.geom = row.geom || ''
  formData.remark = row.remark || ''
}

const handleDelete = async (row: SoilField) => {
  try {
    await ElMessageBox.confirm(`确定删除地块“${row.name || row.code || row.id}”吗？`, '提示', { type: 'warning' })
    const [err, res] = await to(deleteSoilField(row.id as string | number))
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
        code: formData.code.trim() || undefined,
        name: formData.name.trim() || undefined,
        cropType: formData.cropType || undefined,
        geom: formData.geom.trim() || undefined,
        remark: formData.remark.trim() || undefined
      }
      if (formData.id) {
        const [err, res] = await to(updateSoilField(formData.id, payload))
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
        const [err, res] = await to(createSoilField(payload))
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
  formData.code = ''
  formData.name = ''
  formData.cropType = ''
  formData.geom = ''
  formData.remark = ''
  formRef.value?.clearValidate()
}

onMounted(fetchPageData)
</script>

<style scoped lang="scss">
.soil-field-page {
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
