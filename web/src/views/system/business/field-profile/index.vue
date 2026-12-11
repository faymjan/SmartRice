<template>
  <div class="field-profile-page h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>地块展示档案与农事录入</span>
          <el-button v-if="selectedFieldId" type="primary" link @click="openMobilePreview">
            预览移动详情
          </el-button>
        </div>
      </template>

      <div class="field-picker mb-4">
        <el-form :inline="true">
          <el-form-item label="选择地块">
            <el-select
              v-model="selectedFieldId"
              filterable
              clearable
              placeholder="请选择地块"
              style="width: 360px"
              @change="handleFieldChange"
            >
              <el-option
                v-for="item in fieldOptions"
                :key="item.id"
                :label="`${item.name || '未命名'} (#${item.id})`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button :icon="Refresh" @click="loadFieldOptions">刷新地块列表</el-button>
          </el-form-item>
        </el-form>
      </div>

      <AdminEmptyState
        v-if="!selectedFieldId"
        title="请选择地块"
        description="选择一个地块后，可维护展示档案、农事记录和指标时序。"
        action-label="刷新地块列表"
        @action="loadFieldOptions"
      />

      <el-tabs v-else v-model="activeTab" class="flex-1 flex flex-col" @tab-change="handleTabChange">
        <!-- 展示档案 -->
        <el-tab-pane label="展示档案" name="profile">
          <div class="tab-toolbar">
            <el-button type="primary" :icon="Plus" @click="openProfileDialog()">新增档案</el-button>
          </div>
          <el-table v-loading="profileLoading" :data="profileList" stripe border class="flex-1">
            <template #empty>
              <AdminEmptyState
                title="暂无展示档案"
                description="该田块还没有展示档案，可创建首条档案。"
                action-label="新增档案"
                @action="openProfileDialog()"
              />
            </template>
            <el-table-column prop="seasonLabel" label="季别" min-width="100" align="center" />
            <el-table-column prop="isCurrent" label="当前展示" width="100" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.isCurrent === 1" type="success" size="small">是</el-tag>
                <span v-else class="text-gray-400">否</span>
              </template>
            </el-table-column>
            <el-table-column prop="publishStatus" label="发布状态" width="110" align="center">
              <template #default="{ row }">
                <el-tag :type="row.publishStatus === 'published' ? 'success' : 'info'" size="small">
                  {{ row.publishStatus === 'published' ? '已发布' : '草稿' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="updateTime" label="更新时间" min-width="170" align="center" />
            <el-table-column label="操作" width="160" align="center" fixed="right">
              <template #default="{ row }">
                <el-button type="primary" link @click="openProfileDialog(row)">编辑</el-button>
                <el-button type="danger" link @click="handleDeleteProfile(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 农事记录 -->
        <el-tab-pane label="农事记录" name="farming">
          <div class="tab-toolbar">
            <el-button type="primary" :icon="Plus" @click="openFarmingDialog()">新增记录</el-button>
          </div>
          <el-table v-loading="farmingLoading" :data="farmingList" stripe border class="flex-1">
            <template #empty>
              <AdminEmptyState
                title="暂无农事记录"
                description="该田块当前没有农事活动记录。"
                action-label="新增记录"
                @action="openFarmingDialog()"
              />
            </template>
            <el-table-column prop="activityDate" label="日期" width="120" align="center" />
            <el-table-column prop="activityType" label="类型" width="110" align="center">
              <template #default="{ row }">{{ resolveActivityType(row.activityType) }}</template>
            </el-table-column>
            <el-table-column prop="title" label="标题" min-width="140" align="center" />
            <el-table-column prop="activityStatus" label="状态" width="100" align="center">
              <template #default="{ row }">{{ resolveActivityStatus(row.activityStatus) }}</template>
            </el-table-column>
            <el-table-column prop="description" label="说明" min-width="200" show-overflow-tooltip />
            <el-table-column label="操作" width="160" align="center" fixed="right">
              <template #default="{ row }">
                <el-button type="primary" link @click="openFarmingDialog(row)">编辑</el-button>
                <el-button type="danger" link @click="handleDeleteFarming(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 指标时序 -->
        <el-tab-pane label="指标时序" name="history">
          <div class="history-panel">
            <el-form :inline="true" class="mb-3">
              <el-form-item label="指标">
                <el-select v-model="historyMetric" style="width: 160px" @change="loadHistoryPreview">
                  <el-option v-for="item in metricOptions" :key="item.value" :label="item.label" :value="item.value" />
                </el-select>
              </el-form-item>
              <el-form-item>
                <el-button type="primary" @click="loadHistoryPreview">刷新已有数据</el-button>
              </el-form-item>
            </el-form>

            <div class="mb-4">
              <div class="section-title mb-2">已有数据（只读）</div>
              <el-table v-loading="historyPreviewLoading" :data="historyPreviewList" stripe border size="small">
                <template #empty>
                  <AdminEmptyState title="暂无指标时序" description="当前地块和指标暂无已录入的观测数据。" />
                </template>
                <el-table-column prop="date" label="日期" width="140" align="center" />
                <el-table-column prop="value" label="数值" min-width="120" align="center" />
              </el-table>
            </div>

            <div>
              <div class="section-title mb-2 flex items-center justify-between">
                <span>批量录入（提交前可增删行）</span>
                <el-button type="primary" link :icon="Plus" @click="addHistoryBatchRow">添加一行</el-button>
              </div>
              <el-table :data="historyBatchRows" stripe border size="small">
                <el-table-column label="观测日期" width="220" align="center">
                  <template #default="{ row }">
                    <el-date-picker
                      v-model="row.obsDate"
                      type="date"
                      value-format="YYYY-MM-DD"
                      placeholder="选择日期"
                      style="width: 100%"
                    />
                  </template>
                </el-table-column>
                <el-table-column label="指标值" min-width="160" align="center">
                  <template #default="{ row }">
                    <el-input-number v-model="row.metricValue" :precision="4" :step="0.1" controls-position="right" />
                  </template>
                </el-table-column>
                <el-table-column label="备注" min-width="180" align="center">
                  <template #default="{ row }">
                    <el-input v-model="row.remark" placeholder="可选" />
                  </template>
                </el-table-column>
                <el-table-column label="操作" width="90" align="center">
                  <template #default="{ $index }">
                    <el-button type="danger" link @click="removeHistoryBatchRow($index)">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
              <div class="mt-3 flex justify-end gap-2">
                <el-button @click="resetHistoryBatchRows">清空</el-button>
                <el-button type="primary" :loading="historyBatchSubmitting" @click="submitHistoryBatch">
                  批量提交
                </el-button>
              </div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 展示档案对话框 -->
    <el-dialog v-model="profileDialogVisible" :title="profileDialogTitle" width="760px" @close="resetProfileForm">
      <el-form ref="profileFormRef" :model="profileForm" :rules="profileFormRules" label-width="110px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="季别" prop="seasonLabel">
              <el-input v-model="profileForm.seasonLabel" placeholder="如 2026-上" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="发布状态" prop="publishStatus">
              <el-select v-model="profileForm.publishStatus" style="width: 100%">
                <el-option label="草稿" value="draft" />
                <el-option label="已发布" value="published" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="当前展示">
          <el-switch v-model="profileForm.isCurrent" :active-value="1" :inactive-value="0" />
        </el-form-item>

        <el-form-item label="生长阶段">
          <div class="w-full">
            <div v-for="(stage, index) in growthStageRows" :key="index" class="stage-row mb-2 flex gap-2">
              <el-input v-model="stage.code" placeholder="code" style="width: 120px" />
              <el-input v-model="stage.label" placeholder="阶段名称" class="flex-1" />
              <el-button type="danger" link @click="removeGrowthStageRow(index)">删除</el-button>
            </div>
            <el-button type="primary" link :icon="Plus" @click="addGrowthStageRow">添加阶段</el-button>
          </div>
        </el-form-item>
        <el-form-item label="当前阶段 code">
          <el-select v-model="profileForm.currentGrowthStage" clearable placeholder="请选择" style="width: 100%">
            <el-option v-for="stage in growthStageRows" :key="stage.code" :label="stage.label" :value="stage.code" />
          </el-select>
        </el-form-item>

        <el-divider content-position="left">性状信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="光谱指数"><el-input-number v-model="profileForm.spectralIndex" :precision="4" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="LNA"><el-input-number v-model="profileForm.lna" :precision="4" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="LAI"><el-input-number v-model="profileForm.lai" :precision="4" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="叶龄"><el-input-number v-model="profileForm.leafAge" :precision="4" controls-position="right" class="w-full" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="遥感图 URL">
          <el-input v-model="profileForm.traitImageUrl" placeholder="图片 URL 或对象存储 key" />
        </el-form-item>

        <el-divider content-position="left">农艺 / 处方展示</el-divider>
        <el-form-item label="农艺措施">
          <el-input v-model="profileForm.agronomyDesc" type="textarea" :rows="4" placeholder="移动详情页展示文案" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="8"><el-form-item label="施氮量"><el-input-number v-model="profileForm.nitrogenKg" :precision="2" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="喷药量"><el-input-number v-model="profileForm.medicineL" :precision="2" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="灌溉量"><el-input-number v-model="profileForm.irrigationMm" :precision="2" controls-position="right" class="w-full" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="备注">
          <el-input v-model="profileForm.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="profileDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="profileSubmitting" @click="submitProfileForm">确定</el-button>
      </template>
    </el-dialog>

    <!-- 农事记录对话框 -->
    <el-dialog v-model="farmingDialogVisible" :title="farmingDialogTitle" width="680px" @close="resetFarmingForm">
      <el-form ref="farmingFormRef" :model="farmingForm" :rules="farmingFormRules" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="作业日期" prop="activityDate">
              <el-date-picker v-model="farmingForm.activityDate" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="农事类型" prop="activityType">
              <el-select v-model="farmingForm.activityType" style="width: 100%">
                <el-option v-for="opt in sys_farming_activity_type" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="状态" prop="activityStatus">
              <el-select v-model="farmingForm.activityStatus" style="width: 100%">
                <el-option v-for="opt in sys_farming_activity_status" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="季别">
              <el-input v-model="farmingForm.seasonLabel" placeholder="与档案季别一致" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标题" prop="title">
          <el-input v-model="farmingForm.title" placeholder="如 第一次追肥" />
        </el-form-item>
        <el-form-item label="详细说明">
          <el-input v-model="farmingForm.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="8"><el-form-item label="施氮量"><el-input-number v-model="farmingForm.nitrogenKg" :precision="2" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="喷药量"><el-input-number v-model="farmingForm.medicineL" :precision="2" controls-position="right" class="w-full" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="灌溉量"><el-input-number v-model="farmingForm.irrigationMm" :precision="2" controls-position="right" class="w-full" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="执行人">
          <el-input v-model="farmingForm.executor" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="farmingForm.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="farmingDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="farmingSubmitting" @click="submitFarmingForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, toRefs, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import to from 'await-to-js'
import { getSoilFieldPageList } from '@/api/business/soil-field'
import type { SoilField } from '@/api/business/soil-field/types'
import {
  createSoilFieldProfile,
  deleteSoilFieldProfile,
  getSoilFieldProfileList,
  updateSoilFieldProfile
} from '@/api/business/soil-field-profile'
import type { GrowthStageRow, SoilFieldProfile } from '@/api/business/soil-field-profile/types'
import {
  createSoilFieldFarmingRecord,
  deleteSoilFieldFarmingRecord,
  getSoilFieldFarmingRecordList,
  updateSoilFieldFarmingRecord
} from '@/api/business/soil-field-farming-record'
import type { SoilFieldFarmingRecord } from '@/api/business/soil-field-farming-record/types'
import {
  createSoilFieldMetricHistory,
  querySoilFieldMetricHistory
} from '@/api/business/soil-field-metric-history'
import type { FieldMetricHistoryPoint } from '@/api/business/soil-field-metric-history/types'
import { useDict } from '@/utils/dict'
import AdminEmptyState from '@/components/AdminEmptyState/index.vue'

const route = useRoute()
const { sys_farming_activity_type, sys_farming_activity_status } = toRefs<any>(
  useDict('sys_farming_activity_type', 'sys_farming_activity_status')
)

const fieldOptions = ref<SoilField[]>([])
const selectedFieldId = ref<string | null>(null)
const activeTab = ref('profile')

const profileList = ref<SoilFieldProfile[]>([])
const profileLoading = ref(false)
const farmingList = ref<SoilFieldFarmingRecord[]>([])
const farmingLoading = ref(false)

const metricOptions = [
  { label: '叶龄', value: 'leaf_age' },
  { label: 'LAI', value: 'lai' },
  { label: 'LNI', value: 'lni' },
  { label: '光谱指数', value: 'spectral_index' }
]
const historyMetric = ref('leaf_age')
const historyPreviewList = ref<FieldMetricHistoryPoint[]>([])
const historyPreviewLoading = ref(false)
const historyBatchRows = ref<Array<{ obsDate: string; metricValue?: number; remark?: string }>>([])
const historyBatchSubmitting = ref(false)

const profileDialogVisible = ref(false)
const profileDialogTitle = ref('新增展示档案')
const profileSubmitting = ref(false)
const profileFormRef = ref<FormInstance>()
const growthStageRows = ref<GrowthStageRow[]>([])

const profileForm = reactive({
  id: null as string | number | null,
  seasonLabel: '',
  isCurrent: 0,
  publishStatus: 'draft',
  currentGrowthStage: '',
  spectralIndex: undefined as number | undefined,
  lna: undefined as number | undefined,
  lai: undefined as number | undefined,
  leafAge: undefined as number | undefined,
  traitImageUrl: '',
  agronomyDesc: '',
  nitrogenKg: undefined as number | undefined,
  medicineL: undefined as number | undefined,
  irrigationMm: undefined as number | undefined,
  prescriptionSource: 'manual',
  remark: ''
})

const profileFormRules: FormRules = {
  seasonLabel: [{ required: true, message: '请输入季别', trigger: 'blur' }],
  publishStatus: [{ required: true, message: '请选择发布状态', trigger: 'change' }]
}

const farmingDialogVisible = ref(false)
const farmingDialogTitle = ref('新增农事记录')
const farmingSubmitting = ref(false)
const farmingFormRef = ref<FormInstance>()

const farmingForm = reactive({
  id: null as string | number | null,
  profileId: undefined as string | number | undefined,
  seasonLabel: '',
  activityType: 'fertilize',
  activityDate: '',
  activityStatus: 'completed',
  title: '',
  description: '',
  nitrogenKg: undefined as number | undefined,
  medicineL: undefined as number | undefined,
  irrigationMm: undefined as number | undefined,
  executor: '',
  source: 'manual',
  remark: ''
})

const farmingFormRules: FormRules = {
  activityDate: [{ required: true, message: '请选择作业日期', trigger: 'change' }],
  activityType: [{ required: true, message: '请选择农事类型', trigger: 'change' }]
}

const currentProfile = () => profileList.value.find((item) => item.isCurrent === 1)

const resolveActivityType = (value?: string) => {
  const opt = (sys_farming_activity_type.value || []).find((p: any) => String(p.value) === String(value))
  return opt?.label || value || '-'
}

const resolveActivityStatus = (value?: string) => {
  const opt = (sys_farming_activity_status.value || []).find((p: any) => String(p.value) === String(value))
  return opt?.label || value || '-'
}

const loadFieldOptions = async () => {
  const [err, res] = await to(getSoilFieldPageList({ pageNum: 1, pageSize: 500 }))
  if (err || !res || String(res.code) !== '200') {
    ElMessage.error(res?.msg || '加载地块列表失败')
    return
  }
  fieldOptions.value = (res.rows || []) as SoilField[]
}

const loadProfileList = async () => {
  if (!selectedFieldId.value) return
  profileLoading.value = true
  const [err, res] = await to(getSoilFieldProfileList(selectedFieldId.value))
  profileLoading.value = false
  if (err || !res || String(res.code) !== '200') {
    ElMessage.error(res?.msg || '加载展示档案失败')
    return
  }
  profileList.value = res.data || []
}

const loadFarmingList = async () => {
  if (!selectedFieldId.value) return
  farmingLoading.value = true
  const [err, res] = await to(getSoilFieldFarmingRecordList(selectedFieldId.value))
  farmingLoading.value = false
  if (err || !res || String(res.code) !== '200') {
    ElMessage.error(res?.msg || '加载农事记录失败')
    return
  }
  farmingList.value = res.data || []
}

const loadHistoryPreview = async () => {
  if (!selectedFieldId.value) return
  historyPreviewLoading.value = true
  const [err, res] = await to(
    querySoilFieldMetricHistory({ fieldId: selectedFieldId.value, metric: historyMetric.value })
  )
  historyPreviewLoading.value = false
  if (err || !res || String(res.code) !== '200') {
    ElMessage.error(res?.msg || '加载时序数据失败')
    return
  }
  historyPreviewList.value = res.data || []
}

const loadAllTabData = async () => {
  await Promise.all([loadProfileList(), loadFarmingList(), loadHistoryPreview()])
}

const handleFieldChange = () => {
  if (!selectedFieldId.value) return
  loadAllTabData()
}

const handleTabChange = (name: string | number) => {
  if (name === 'history') {
    loadHistoryPreview()
  }
}

const openMobilePreview = () => {
  if (!selectedFieldId.value) return
  window.open(`/m/field/detail?fieldId=${selectedFieldId.value}`, '_blank')
}

const parseGrowthStages = (json?: string): GrowthStageRow[] => {
  if (!json) return []
  try {
    const parsed = JSON.parse(json)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

const addGrowthStageRow = () => {
  growthStageRows.value.push({ code: String(growthStageRows.value.length + 1), label: '' })
}

const removeGrowthStageRow = (index: number) => {
  growthStageRows.value.splice(index, 1)
}

const openProfileDialog = (row?: SoilFieldProfile) => {
  profileDialogTitle.value = row ? '编辑展示档案' : '新增展示档案'
  profileDialogVisible.value = true
  if (row) {
    profileForm.id = row.id ?? null
    profileForm.seasonLabel = row.seasonLabel || ''
    profileForm.isCurrent = row.isCurrent ?? 0
    profileForm.publishStatus = row.publishStatus || 'draft'
    profileForm.currentGrowthStage = row.currentGrowthStage || ''
    profileForm.spectralIndex = row.spectralIndex
    profileForm.lna = row.lna
    profileForm.lai = row.lai
    profileForm.leafAge = row.leafAge
    profileForm.traitImageUrl = row.traitImageUrl || ''
    profileForm.agronomyDesc = row.agronomyDesc || ''
    profileForm.nitrogenKg = row.nitrogenKg
    profileForm.medicineL = row.medicineL
    profileForm.irrigationMm = row.irrigationMm
    profileForm.remark = row.remark || ''
    growthStageRows.value = parseGrowthStages(row.growthStages)
  } else {
    resetProfileForm()
    growthStageRows.value = [
      { code: '1', label: '籽粒灌浆期' },
      { code: '2', label: '籽粒灌浆充实期' },
      { code: '3', label: '成熟收获期' }
    ]
    profileForm.currentGrowthStage = '2'
  }
}

const resetProfileForm = () => {
  profileForm.id = null
  profileForm.seasonLabel = ''
  profileForm.isCurrent = 0
  profileForm.publishStatus = 'draft'
  profileForm.currentGrowthStage = ''
  profileForm.spectralIndex = undefined
  profileForm.lna = undefined
  profileForm.lai = undefined
  profileForm.leafAge = undefined
  profileForm.traitImageUrl = ''
  profileForm.agronomyDesc = ''
  profileForm.nitrogenKg = undefined
  profileForm.medicineL = undefined
  profileForm.irrigationMm = undefined
  profileForm.remark = ''
  growthStageRows.value = []
  profileFormRef.value?.clearValidate()
}

const submitProfileForm = async () => {
  if (!profileFormRef.value || !selectedFieldId.value) return
  await profileFormRef.value.validate(async (valid) => {
    if (!valid) return
    profileSubmitting.value = true
    const payload = {
      fieldId: selectedFieldId.value!,
      seasonLabel: profileForm.seasonLabel.trim(),
      isCurrent: profileForm.isCurrent,
      publishStatus: profileForm.publishStatus,
      growthStages: JSON.stringify(growthStageRows.value.filter((s) => s.code && s.label)),
      currentGrowthStage: profileForm.currentGrowthStage || undefined,
      spectralIndex: profileForm.spectralIndex,
      lna: profileForm.lna,
      lai: profileForm.lai,
      leafAge: profileForm.leafAge,
      traitImageUrl: profileForm.traitImageUrl.trim() || undefined,
      agronomyDesc: profileForm.agronomyDesc.trim() || undefined,
      nitrogenKg: profileForm.nitrogenKg,
      medicineL: profileForm.medicineL,
      irrigationMm: profileForm.irrigationMm,
      prescriptionSource: 'manual',
      remark: profileForm.remark.trim() || undefined
    }
    const [err, res] = await to(
      profileForm.id ? updateSoilFieldProfile({ id: profileForm.id, ...payload }) : createSoilFieldProfile(payload)
    )
    profileSubmitting.value = false
    if (err || !res || String(res.code) !== '200') {
      ElMessage.error(res?.msg || '保存失败')
      return
    }
    ElMessage.success('保存成功')
    profileDialogVisible.value = false
    loadProfileList()
  })
}

const handleDeleteProfile = async (row: SoilFieldProfile) => {
  try {
    await ElMessageBox.confirm(`确定删除季别「${row.seasonLabel}」的展示档案吗？`, '提示', { type: 'warning' })
    const [err, res] = await to(deleteSoilFieldProfile(row.id!))
    if (err || !res || String(res.code) !== '200') {
      ElMessage.error(res?.msg || '删除失败')
      return
    }
    ElMessage.success('删除成功')
    loadProfileList()
  } catch {
    // cancel
  }
}

const openFarmingDialog = (row?: SoilFieldFarmingRecord) => {
  farmingDialogTitle.value = row ? '编辑农事记录' : '新增农事记录'
  farmingDialogVisible.value = true
  const profile = currentProfile()
  if (row) {
    farmingForm.id = row.id ?? null
    farmingForm.profileId = row.profileId
    farmingForm.seasonLabel = row.seasonLabel || ''
    farmingForm.activityType = row.activityType || 'fertilize'
    farmingForm.activityDate = row.activityDate?.slice(0, 10) || ''
    farmingForm.activityStatus = row.activityStatus || 'completed'
    farmingForm.title = row.title || ''
    farmingForm.description = row.description || ''
    farmingForm.nitrogenKg = row.nitrogenKg
    farmingForm.medicineL = row.medicineL
    farmingForm.irrigationMm = row.irrigationMm
    farmingForm.executor = row.executor || ''
    farmingForm.remark = row.remark || ''
  } else {
    resetFarmingForm()
    farmingForm.profileId = profile?.id
    farmingForm.seasonLabel = profile?.seasonLabel || ''
  }
}

const resetFarmingForm = () => {
  farmingForm.id = null
  farmingForm.profileId = undefined
  farmingForm.seasonLabel = ''
  farmingForm.activityType = 'fertilize'
  farmingForm.activityDate = ''
  farmingForm.activityStatus = 'completed'
  farmingForm.title = ''
  farmingForm.description = ''
  farmingForm.nitrogenKg = undefined
  farmingForm.medicineL = undefined
  farmingForm.irrigationMm = undefined
  farmingForm.executor = ''
  farmingForm.remark = ''
  farmingFormRef.value?.clearValidate()
}

const submitFarmingForm = async () => {
  if (!farmingFormRef.value || !selectedFieldId.value) return
  await farmingFormRef.value.validate(async (valid) => {
    if (!valid) return
    farmingSubmitting.value = true
    const payload = {
      fieldId: selectedFieldId.value!,
      profileId: farmingForm.profileId,
      seasonLabel: farmingForm.seasonLabel.trim() || undefined,
      activityType: farmingForm.activityType,
      activityDate: farmingForm.activityDate,
      activityStatus: farmingForm.activityStatus,
      title: farmingForm.title.trim() || undefined,
      description: farmingForm.description.trim() || undefined,
      nitrogenKg: farmingForm.nitrogenKg,
      medicineL: farmingForm.medicineL,
      irrigationMm: farmingForm.irrigationMm,
      executor: farmingForm.executor.trim() || undefined,
      source: 'manual',
      remark: farmingForm.remark.trim() || undefined
    }
    const [err, res] = await to(
      farmingForm.id ? updateSoilFieldFarmingRecord({ id: farmingForm.id, ...payload }) : createSoilFieldFarmingRecord(payload)
    )
    farmingSubmitting.value = false
    if (err || !res || String(res.code) !== '200') {
      ElMessage.error(res?.msg || '保存失败')
      return
    }
    ElMessage.success('保存成功')
    farmingDialogVisible.value = false
    loadFarmingList()
  })
}

const handleDeleteFarming = async (row: SoilFieldFarmingRecord) => {
  try {
    await ElMessageBox.confirm(`确定删除农事记录「${row.title || row.id}」吗？`, '提示', { type: 'warning' })
    const [err, res] = await to(deleteSoilFieldFarmingRecord(row.id!))
    if (err || !res || String(res.code) !== '200') {
      ElMessage.error(res?.msg || '删除失败')
      return
    }
    ElMessage.success('删除成功')
    loadFarmingList()
  } catch {
    // cancel
  }
}

const addHistoryBatchRow = () => {
  historyBatchRows.value.push({ obsDate: '', metricValue: undefined, remark: '' })
}

const removeHistoryBatchRow = (index: number) => {
  historyBatchRows.value.splice(index, 1)
}

const resetHistoryBatchRows = () => {
  historyBatchRows.value = []
}

const submitHistoryBatch = async () => {
  if (!selectedFieldId.value) return
  const validRows = historyBatchRows.value.filter(
    (row) => row.obsDate && row.metricValue != null && Number.isFinite(Number(row.metricValue))
  )
  if (!validRows.length) {
    ElMessage.warning('请至少填写一行有效数据（日期 + 数值）')
    return
  }
  historyBatchSubmitting.value = true
  const profile = currentProfile()
  let success = 0
  let failed = 0
  for (const row of validRows) {
    const [err, res] = await to(
      createSoilFieldMetricHistory({
        fieldId: selectedFieldId.value,
        profileId: profile?.id,
        seasonLabel: profile?.seasonLabel,
        metricCode: historyMetric.value,
        obsDate: row.obsDate,
        metricValue: Number(row.metricValue),
        remark: row.remark?.trim() || undefined
      })
    )
    if (err || !res || String(res.code) !== '200') {
      failed += 1
    } else {
      success += 1
    }
  }
  historyBatchSubmitting.value = false
  if (success) {
    ElMessage.success(`成功录入 ${success} 条${failed ? `，失败 ${failed} 条` : ''}`)
    resetHistoryBatchRows()
    loadHistoryPreview()
  } else {
    ElMessage.error('批量录入失败，请检查是否日期重复')
  }
}

watch(
  () => route.query.fieldId,
  (raw) => {
    const id = Array.isArray(raw) ? raw[0] : raw
    if (id) {
      selectedFieldId.value = String(id)
      loadAllTabData()
    }
  },
  { immediate: true }
)

onMounted(async () => {
  await loadFieldOptions()
  addHistoryBatchRow()
})
</script>

<style scoped lang="scss">
.field-profile-page {
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .field-picker {
    padding: $spacing-md;
    background-color: $bg-page;
    border-radius: $radius-md;
  }

  .tab-toolbar {
    margin-bottom: $spacing-md;
    display: flex;
    justify-content: flex-end;
  }

  .section-title {
    font-size: 14px;
    font-weight: 600;
    color: rgba(14, 51, 45, 0.85);
  }

  :deep(.el-tabs__content) {
    flex: 1;
    overflow: auto;
  }
}
</style>
