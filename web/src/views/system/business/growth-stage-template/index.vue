<template>
  <div class="growth-stage-template-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>生育期模板管理</span>
          <el-button type="primary" :icon="Plus" @click="openDialog()">新增模板</el-button>
        </div>
      </template>

      <div class="search-bar mb-4">
        <el-form :inline="true" :model="searchForm">
          <el-form-item label="模板键">
            <el-input v-model="searchForm.templateKey" clearable placeholder="如 rice_standard_v1" style="width: 200px" />
          </el-form-item>
          <el-form-item label="名称">
            <el-input v-model="searchForm.templateName" clearable placeholder="模板名称" style="width: 180px" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="searchForm.isEnabled" clearable placeholder="全部" style="width: 120px">
              <el-option :value="1" label="启用" />
              <el-option :value="0" label="禁用" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="loadList">查询</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-table v-loading="loading" :data="tableData" stripe border class="flex-1">
        <el-table-column prop="templateKey" label="模板键" min-width="150" align="center" />
        <el-table-column prop="templateName" label="名称" min-width="160" align="center" />
        <el-table-column prop="cropType" label="作物" width="90" align="center">
          <template #default="{ row }">{{ resolveCropType(row.cropType) }}</template>
        </el-table-column>
        <el-table-column prop="isDefault" label="默认" width="80" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.isDefault === 1" type="success" size="small">是</el-tag>
            <span v-else class="text-gray-400">否</span>
          </template>
        </el-table-column>
        <el-table-column prop="isEnabled" label="启用" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.isEnabled === 1 ? 'success' : 'info'" size="small">
              {{ row.isEnabled === 1 ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="阶段数" width="90" align="center">
          <template #default="{ row }">{{ row.stages?.length ?? 0 }}</template>
        </el-table-column>
        <el-table-column prop="currentStageCode" label="当前阶段" min-width="120" align="center" />
        <el-table-column prop="updateTime" label="更新时间" min-width="170" align="center" />
        <el-table-column label="操作" width="160" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="openDialog(row)">编辑</el-button>
            <el-button type="danger" link @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="920px" style="height: 60vh;overflow-y: scroll;"  @close="resetForm">
      <el-form ref="formRef" :model="formData" :rules="formRules" label-width="110px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="模板键" prop="templateKey">
              <el-input v-model="formData.templateKey" :disabled="!!formData.id" placeholder="rice_standard_v1" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="模板名称" prop="templateName">
              <el-input v-model="formData.templateName" placeholder="水稻标准生育期" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="作物类型">
              <el-select v-model="formData.cropType" style="width: 100%">
                <el-option value="1" label="水稻" />
                <el-option value="2" label="小麦" />
                <el-option value="3" label="玉米" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="默认模板">
              <el-switch v-model="formData.isDefault" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="启用">
              <el-switch v-model="formData.isEnabled" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="当前阶段">
              <el-select v-model="formData.currentStageCode" clearable placeholder="请选择" style="width: 100%">
                <el-option
                  v-for="stage in stageRows"
                  :key="stage.code"
                  :label="stage.label || stage.code"
                  :value="stage.code"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="生育阶段">
          <div class="w-full">
            <div v-for="(stage, index) in stageRows" :key="index" class="stage-row mb-2 flex flex-wrap gap-2">
              <el-input v-model="stage.code" placeholder="code" style="width: 130px" />
              <el-input v-model="stage.label" placeholder="阶段名称" style="width: 120px" />
              <el-input v-model="stage.duration" placeholder="时长" style="width: 100px" />
              <el-select v-model="stage.stageType" placeholder="类型" style="width: 130px">
                <el-option label="营养生长期" value="营养生长期" />
                <el-option label="生殖生长期" value="生殖生长期" />
              </el-select>
              <el-input-number v-model="stage.sortOrder" :min="1" controls-position="right" placeholder="序" style="width: 90px" />
              <el-input v-model="stage.desc" placeholder="说明" class="min-w-[200px] flex-1" />
              <el-button type="danger" link @click="removeStageRow(index)">删除</el-button>
            </div>
            <el-button type="primary" link :icon="Plus" @click="addStageRow">添加阶段</el-button>
          </div>
        </el-form-item>

        <el-form-item label="备注">
          <el-input v-model="formData.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { Plus, Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import to from 'await-to-js'
import {
  createGrowthStageTemplate,
  deleteGrowthStageTemplate,
  getGrowthStageTemplateList,
  updateGrowthStageTemplate
} from '@/api/business/growth-stage-template'
import type {
  GrowthStageTemplate,
  GrowthStageTemplateItem,
  GrowthStageTemplateQuery
} from '@/api/business/growth-stage-template/types'

const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const dialogTitle = ref('新增模板')
const tableData = ref<GrowthStageTemplate[]>([])
const formRef = ref<FormInstance>()
const stageRows = ref<GrowthStageTemplateItem[]>([])

const searchForm = reactive<GrowthStageTemplateQuery>({
  templateKey: '',
  templateName: '',
  isEnabled: undefined
})

const formData = reactive({
  id: null as number | null,
  templateKey: '',
  templateName: '',
  cropType: '1',
  isDefault: 0,
  isEnabled: 1,
  currentStageCode: '',
  remark: ''
})

const formRules: FormRules = {
  templateKey: [{ required: true, message: '请输入模板键', trigger: 'blur' }],
  templateName: [{ required: true, message: '请输入模板名称', trigger: 'blur' }]
}

const cropTypeLabelMap: Record<string, string> = {
  '1': '水稻',
  '2': '小麦',
  '3': '玉米'
}

const resolveCropType = (value?: string) => cropTypeLabelMap[String(value ?? '')] || value || '--'

const loadList = async () => {
  loading.value = true
  try {
    const [err, res] = await to(getGrowthStageTemplateList({ ...searchForm }))
    if (err || !res || (res.code !== 200 && String(res.code) !== '200')) {
      tableData.value = []
      return
    }
    tableData.value = Array.isArray(res.data) ? res.data : []
  } finally {
    loading.value = false
  }
}

const handleReset = () => {
  searchForm.templateKey = ''
  searchForm.templateName = ''
  searchForm.isEnabled = undefined
  loadList()
}

const addStageRow = () => {
  stageRows.value.push({
    code: '',
    label: '',
    duration: '',
    stageType: '营养生长期',
    desc: '',
    sortOrder: stageRows.value.length + 1
  })
}

const removeStageRow = (index: number) => {
  stageRows.value.splice(index, 1)
}

const resetForm = () => {
  formData.id = null
  formData.templateKey = ''
  formData.templateName = ''
  formData.cropType = '1'
  formData.isDefault = 0
  formData.isEnabled = 1
  formData.currentStageCode = ''
  formData.remark = ''
  stageRows.value = []
  formRef.value?.clearValidate()
}

const openDialog = (row?: GrowthStageTemplate) => {
  resetForm()
  if (row) {
    dialogTitle.value = '编辑模板'
    formData.id = row.id ?? null
    formData.templateKey = row.templateKey || ''
    formData.templateName = row.templateName || ''
    formData.cropType = row.cropType || '1'
    formData.isDefault = row.isDefault ?? 0
    formData.isEnabled = row.isEnabled ?? 1
    formData.currentStageCode = row.currentStageCode || ''
    formData.remark = row.remark || ''
    stageRows.value = Array.isArray(row.stages)
      ? row.stages.map((item, index) => ({ ...item, sortOrder: item.sortOrder ?? index + 1 }))
      : []
  } else {
    dialogTitle.value = '新增模板'
    addStageRow()
  }
  dialogVisible.value = true
}

const buildStagesPayload = () =>
  JSON.stringify(
    stageRows.value
      .filter((item) => String(item.code ?? '').trim() && String(item.label ?? '').trim())
      .map((item, index) => ({
        code: String(item.code).trim(),
        label: String(item.label).trim(),
        duration: item.duration || '',
        stageType: item.stageType || '',
        desc: item.desc || '',
        sortOrder: item.sortOrder ?? index + 1
      }))
  )

const submitForm = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    if (stageRows.value.filter((item) => item.code && item.label).length === 0) {
      ElMessage.warning('请至少添加一个有效阶段')
      return
    }
    submitting.value = true
    const payload = {
      id: formData.id ?? undefined,
      templateKey: formData.templateKey,
      templateName: formData.templateName,
      cropType: formData.cropType,
      isDefault: formData.isDefault,
      isEnabled: formData.isEnabled,
      currentStageCode: formData.currentStageCode || undefined,
      stages: buildStagesPayload(),
      remark: formData.remark || undefined
    }
    const [err, res] = await to(formData.id ? updateGrowthStageTemplate(payload) : createGrowthStageTemplate(payload))
    submitting.value = false
    if (err || !res || (res.code !== 200 && String(res.code) !== '200')) {
      ElMessage.error(res?.msg || '保存失败')
      return
    }
    ElMessage.success('保存成功')
    dialogVisible.value = false
    loadList()
  })
}

const handleDelete = async (row: GrowthStageTemplate) => {
  if (!row.id) return
  try {
    await ElMessageBox.confirm(`确定删除模板「${row.templateName}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  const [err, res] = await to(deleteGrowthStageTemplate(row.id))
  if (err || !res || (res.code !== 200 && String(res.code) !== '200')) {
    ElMessage.error(res?.msg || '删除失败')
    return
  }
  ElMessage.success('删除成功')
  loadList()
}

onMounted(() => {
  loadList()
})
</script>

<style scoped lang="scss">
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.stage-row {
  padding: 8px;
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
}
</style>
