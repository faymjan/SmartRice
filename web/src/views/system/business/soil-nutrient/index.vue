<template>
  <div class="soil-nutrient-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>土壤养分管理</span>
          <el-button type="primary" :icon="Plus" @click="handleAdd">新增记录</el-button>
        </div>
      </template>

      <div class="search-bar">
        <el-form :inline="true" :model="searchForm">
          <el-form-item label="原始编号">
            <el-input-number v-model="searchForm.rawNo" :min="1" controls-position="right" />
          </el-form-item>
          <el-form-item label="行政区划编号">
            <el-input v-model="searchForm.adminCodeNo" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="pH范围">
            <el-input-number v-model="searchForm.minPh" :precision="2" :step="0.1" />
            <span style="margin: 0 8px">-</span>
            <el-input-number v-model="searchForm.maxPh" :precision="2" :step="0.1" />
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
        <el-table-column prop="rawNo" label="原始编号" min-width="100" align="center" />
        <el-table-column prop="adminCodeNo" label="行政区划编号" min-width="170" align="center" />
        <el-table-column prop="ph" label="pH" min-width="80" align="center" />
        <el-table-column prop="organicMatterGKg" label="有机质(g/kg)" min-width="130" align="center" />
        <el-table-column prop="alkaliNMgKg" label="碱解氮(mg/kg)" min-width="130" align="center" />
        <el-table-column prop="availableKMgKg" label="速效钾(mg/kg)" min-width="130" align="center" />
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

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="920px" @close="resetForm">
      <el-form ref="formRef" :model="formData" label-width="130px">
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="原始编号"><el-input-number v-model="formData.rawNo" :min="1" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="行政区划编号"><el-input v-model="formData.adminCodeNo" maxlength="32" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="经度"><el-input-number v-model="formData.longitude" :precision="7" :step="0.0001" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="纬度"><el-input-number v-model="formData.latitude" :precision="7" :step="0.0001" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="pH"><el-input-number v-model="formData.ph" :precision="2" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="有机质(g/kg)"><el-input-number v-model="formData.organicMatterGKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="碱解氮(mg/kg)"><el-input-number v-model="formData.alkaliNMgKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="速效钾(mg/kg)"><el-input-number v-model="formData.availableKMgKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="有效磷(mg/kg)"><el-input-number v-model="formData.availablePMgKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="全氮(g/kg)"><el-input-number v-model="formData.totalNGKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="全钾(g/kg)"><el-input-number v-model="formData.totalKGKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="全磷(g/kg)"><el-input-number v-model="formData.totalPGKg" :precision="4" :step="0.01" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="投影X"><el-input-number v-model="formData.tx" :precision="0" :step="1" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="投影Y"><el-input-number v-model="formData.ty" :precision="0" :step="1" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="备注"><el-input v-model="formData.remark" type="textarea" :rows="2" maxlength="512" /></el-form-item></el-col>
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
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Search, Refresh, Edit, Delete } from '@element-plus/icons-vue'
import to from 'await-to-js'
import {
  getSoilNutrientPageList,
  createSoilNutrient,
  updateSoilNutrient,
  deleteSoilNutrient
} from '@/api/business/soil-nutrient'
import type { SoilNutrient } from '@/api/business/soil-nutrient/types'

const searchForm = reactive({
  rawNo: undefined as number | undefined,
  adminCodeNo: '',
  minPh: undefined as number | undefined,
  maxPh: undefined as number | undefined
})

const tableData = ref<SoilNutrient[]>([])
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const dialogTitle = ref('新增记录')
const formRef = ref<FormInstance>()
const pagination = reactive({ page: 1, size: 10, total: 0 })

const formData = reactive({
  id: null as string | null,
  rawNo: undefined as number | undefined,
  adminCodeNo: '',
  longitude: undefined as number | undefined,
  latitude: undefined as number | undefined,
  ph: undefined as number | undefined,
  organicMatterGKg: undefined as number | undefined,
  alkaliNMgKg: undefined as number | undefined,
  availableKMgKg: undefined as number | undefined,
  availablePMgKg: undefined as number | undefined,
  totalNGKg: undefined as number | undefined,
  totalKGKg: undefined as number | undefined,
  totalPGKg: undefined as number | undefined,
  tx: undefined as number | undefined,
  ty: undefined as number | undefined,
  remark: ''
})

const fetchPageData = async () => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.rawNo !== undefined) params.rawNo = searchForm.rawNo
    if (searchForm.minPh !== undefined) params.minPh = searchForm.minPh
    if (searchForm.maxPh !== undefined) params.maxPh = searchForm.maxPh
    if (searchForm.adminCodeNo.trim()) params.adminCodeNo = searchForm.adminCodeNo.trim()
    const [err, res] = await to(getSoilNutrientPageList(params))
    if (err) {
      ElMessage.error(err.message || '获取土壤养分列表失败')
      return
    }
    if (res && String(res.code) === '200') {
      tableData.value = (res.rows || []) as SoilNutrient[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取土壤养分列表失败')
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
  searchForm.rawNo = undefined
  searchForm.adminCodeNo = ''
  searchForm.minPh = undefined
  searchForm.maxPh = undefined
  pagination.page = 1
  fetchPageData()
}

const handleAdd = () => {
  dialogTitle.value = '新增记录'
  dialogVisible.value = true
  resetForm()
}

const handleEdit = (row: SoilNutrient) => {
  dialogTitle.value = '编辑记录'
  dialogVisible.value = true
  formData.id = row.id ?? null
  formData.rawNo = row.rawNo
  formData.adminCodeNo = row.adminCodeNo || ''
  formData.longitude = row.longitude
  formData.latitude = row.latitude
  formData.ph = row.ph
  formData.organicMatterGKg = row.organicMatterGKg
  formData.alkaliNMgKg = row.alkaliNMgKg
  formData.availableKMgKg = row.availableKMgKg
  formData.availablePMgKg = row.availablePMgKg
  formData.totalNGKg = row.totalNGKg
  formData.totalKGKg = row.totalKGKg
  formData.totalPGKg = row.totalPGKg
  formData.tx = row.tx
  formData.ty = row.ty
  formData.remark = row.remark || ''
}

const handleDelete = async (row: SoilNutrient) => {
  try {
    await ElMessageBox.confirm(`确定删除记录“${row.rawNo || row.id}”吗？`, '提示', { type: 'warning' })
    if (!row.id) return
    const [err, res] = await to(deleteSoilNutrient(row.id))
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
  submitting.value = true
  try {
    const payload = {
      rawNo: formData.rawNo,
      adminCodeNo: formData.adminCodeNo.trim() || undefined,
      longitude: formData.longitude,
      latitude: formData.latitude,
      ph: formData.ph,
      organicMatterGKg: formData.organicMatterGKg,
      alkaliNMgKg: formData.alkaliNMgKg,
      availableKMgKg: formData.availableKMgKg,
      availablePMgKg: formData.availablePMgKg,
      totalNGKg: formData.totalNGKg,
      totalKGKg: formData.totalKGKg,
      totalPGKg: formData.totalPGKg,
      tx: formData.tx,
      ty: formData.ty,
      remark: formData.remark.trim() || undefined
    }
    if (formData.id) {
      const [err, res] = await to(updateSoilNutrient(formData.id, payload))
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
      const [err, res] = await to(createSoilNutrient(payload))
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
}

const resetForm = () => {
  formData.id = null
  formData.rawNo = undefined
  formData.adminCodeNo = ''
  formData.longitude = undefined
  formData.latitude = undefined
  formData.ph = undefined
  formData.organicMatterGKg = undefined
  formData.alkaliNMgKg = undefined
  formData.availableKMgKg = undefined
  formData.availablePMgKg = undefined
  formData.totalNGKg = undefined
  formData.totalKGKg = undefined
  formData.totalPGKg = undefined
  formData.tx = undefined
  formData.ty = undefined
  formData.remark = ''
  formRef.value?.clearValidate()
}

onMounted(fetchPageData)
</script>

<style scoped lang="scss">
.soil-nutrient-page {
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
