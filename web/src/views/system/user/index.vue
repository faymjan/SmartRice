<template>
  <div class="admin-users h-full">
    <el-card class="h-full" body-class="h-full flex flex-col">
      <template #header>
        <div class="card-header">
          <span>用户管理</span>
          <el-button type="primary" :icon="Plus" @click="handleAdd">新增用户</el-button>
        </div>
      </template>

      <!-- 搜索栏 -->
      <div class="search-bar">
        <el-form :inline="true" :model="searchForm" class="search-form">
          <el-form-item label="账号">
            <el-input v-model="searchForm.userAccount" placeholder="请输入账号" clearable style="width: 220px" />
          </el-form-item>
          <el-form-item label="昵称">
            <el-input v-model="searchForm.userName" placeholder="请输入昵称" clearable style="width: 220px" />
          </el-form-item>
          <!-- <el-form-item label="邮箱">
            <el-input v-model="searchForm.email" placeholder="请输入邮箱" clearable style="width: 220px" />
          </el-form-item> -->
          <el-form-item label="角色">
            <el-select v-model="searchForm.userRole" placeholder="请选择角色" clearable style="width: 220px">
              <el-option v-for="opt in sys_user_role" :key="opt.value" :label="opt.label" :value="opt.value" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
            <el-button :icon="Refresh" @click="handleReset">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <!-- 用户表格 -->
      <el-table class="flex-1" v-loading="loading" :data="userList" stripe border style="width: 100%">
        <template #empty>
          <AdminEmptyState
            :title="hasActiveSearch ? '未找到匹配用户' : '暂无用户记录'"
            :description="
              hasActiveSearch
                ? '当前筛选条件下没有匹配用户，可调整条件或重置筛选。'
                : '当前还没有用户记录，可创建第一个用户。'
            "
            :action-label="hasActiveSearch ? '重置筛选' : '新增用户'"
            @action="hasActiveSearch ? handleReset() : handleAdd()"
          />
        </template>
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="userAccount" label="账号" align="center" />
        <el-table-column prop="userName" label="昵称" align="center" />
        <el-table-column prop="email" label="邮箱" align="center" >
          <template #default="{row}">
            <el-tag type="info">{{ row.email || '-' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="userRole" label="角色" align="center">
          <template #default="{ row }">
            <DictTag :options="sys_user_role" :value="row.userRole" />
          </template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" align="center" />
        <el-table-column prop="status" label="状态" align="center">
          <template #default="{ row }">
            <DictTag :options="sysUserStatusTagOptions" :value="row.status" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link :icon="Edit" @click="handleEdit(row)">编辑</el-button>
            <el-button type="success" link @click="openFarmAuthorization(row)">农场授权</el-button>
            <el-button type="warning" link @click="openChangePwd(row)">修改密码</el-button>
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

    <!-- 新增/编辑用户对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="960px" @close="handleDialogClose">
      <el-form ref="userFormRef" :model="userForm" :rules="userFormRules" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="账号" prop="userAccount">
              <el-input v-model="userForm.userAccount" placeholder="请输入账号" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="昵称" prop="userName">
              <el-input v-model="userForm.userName" placeholder="请输入昵称" />
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="密码" prop="userPassword">
              <el-input
                v-model="userForm.userPassword"
                type="password"
                show-password
                :placeholder="userForm.id ? '不修改请留空' : '请输入密码'"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="邮箱" prop="email">
              <el-input v-model="userForm.email" placeholder="请输入邮箱" />
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="角色" prop="userRole">
              <el-select v-model="userForm.userRole" placeholder="请选择角色" style="width: 100%">
                <el-option v-for="opt in sys_user_role" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="状态" prop="status">
              <el-radio-group v-model="userForm.status">
                <el-radio :label="0">正常</el-radio>
                <el-radio :label="1">停用</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="头像" prop="userAvatar">
              <div class="avatar-wrap">
                <el-image
                  v-if="avatarPreviewUrl"
                  :src="avatarPreviewUrl"
                  :preview-src-list="avatarPreviewUrl ? [avatarPreviewUrl] : []"
                  fit="cover"
                  class="avatar-preview"
                  style="width: 100px; height: 100px"
                />

                <el-upload
                  :auto-upload="false"
                  :show-file-list="false"
                  :on-change="handleAvatarChange"
                  :on-remove="handleAvatarRemove"
                  :limit="1"
                  accept="image/*"
                >
                  <template #trigger>
                    <el-button type="primary">{{ userForm.userAvatar ? '修改头像图片' : '选择头像图片' }}</el-button>
                  </template>
                </el-upload>

                <div v-if="avatarFile" class="avatar-file-tip">已选择：{{ avatarFile.name }}</div>
              </div>
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="手机号" prop="phoneNumber">
              <el-input v-model="userForm.phoneNumber" placeholder="请输入手机号（可选）" />
            </el-form-item>
          </el-col>


          <el-col :span="12">
            <el-form-item label="姓名" prop="name">
              <el-input v-model="userForm.name" placeholder="请输入姓名（可选）" />
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="性别" prop="gender">
              <!-- <el-input v-model="userForm.gender" placeholder="请输入性别（可选）" /> -->
              <el-select v-model="userForm.gender" placeholder="请选择性别（可选）" style="width: 100%">
                <el-option v-for="opt in sys_user_gender" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="生日" prop="birthday">
              <el-date-picker
                v-model="userForm.birthday"
                type="date"
                placeholder="选择生日（可选）"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>

          <el-col :span="12">
            <el-form-item label="地址" prop="address">
              <el-input v-model="userForm.address" placeholder="请输入地址（可选）" />
            </el-form-item>
          </el-col>

          <el-col :span="24">
            <el-form-item label="简介" prop="userProfile">
              <el-input type="textarea" :rows="4"  maxlength="512" show-word-limit v-model="userForm.userProfile" placeholder="请输入简介（可选）" />
            </el-form-item>
          </el-col>

          <el-col :span="24">
            <el-form-item label="备注" prop="remark">
              <el-input v-model="userForm.remark" type="textarea" :rows="4"  maxlength="512" placeholder="请输入备注（可选）" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="farmAuthDialogVisible" title="用户农场授权" width="560px">
      <el-alert
        title="农场是生产经营及农场关联资源的授权边界"
        description="仅当资源已关联农场时执行所选农场授权；上海市 UAV、卫星等通用空间任务不以农场为前置条件。"
        type="warning"
        :closable="false"
        show-icon
        class="mb-4"
      />
      <el-descriptions :column="1" border class="mb-4">
        <el-descriptions-item label="账号">{{ farmAuthUser?.userAccount || '-' }}</el-descriptions-item>
        <el-descriptions-item label="昵称">{{ farmAuthUser?.userName || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-checkbox-group v-model="selectedFarmIds" v-loading="farmAuthLoading" class="farm-auth-list">
        <el-checkbox v-for="farm in farmOptions" :key="farm.id" :value="String(farm.id)">
          {{ farm.farmName }} · {{ farmLocationLabel(farm.locationName) }}
          <el-tag size="small" :type="farmBoundaryStatusType(farm.boundaryStatus)">
            {{ farmBoundaryStatusLabel(farm.boundaryStatus) }}
          </el-tag>
        </el-checkbox>
      </el-checkbox-group>
      <el-empty v-if="!farmAuthLoading && farmOptions.length === 0" description="暂无可授权农场" :image-size="72" />
      <template #footer>
        <el-button @click="farmAuthDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="farmAuthSaving" :disabled="selectedFarmIds.length === 0" @click="saveFarmAuthorization">
          确认并保存授权
        </el-button>
      </template>
    </el-dialog>

    <!-- 修改密码对话框（管理员） -->
    <el-dialog v-model="changePwdDialogVisible" title="修改用户密码" width="500px">
      <el-form ref="changePwdFormRef" :model="changePwdForm" :rules="changePwdRules" label-width="100px">
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="changePwdForm.newPassword" type="password" placeholder="请输入新密码（至少8位）" />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="changePwdForm.confirmPassword" type="password" placeholder="请再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="changePwdDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="changingPwd" @click="submitChangePwd">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, toRefs, computed } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search, Refresh, Edit, Delete } from '@element-plus/icons-vue'
import {
  getSysUserPageList,
  createSysUser,
  updateSysUser,
  deleteSysUser,
  changeSysUserPassword
} from '@/api/system/user'
import to from 'await-to-js'
import type { SysUser } from '@/api/system/user/types'
import { useDict } from '@/utils/dict'
import DictTag from '@/components/DictTag/index.vue'
import AdminEmptyState from '@/components/AdminEmptyState/index.vue'
import { encryptByPublicKey } from '@/utils/rsa'
import {
  uploadFileToRustFs,
  deleteRustFsFile,
  previewRustFsObject
} from '@/api/system/rustfs'
import type { ResponseData } from '@/api/types'
import {
  getAdminFarms,
  getAdminUserFarmIds,
  replaceAdminUserFarms
} from '@/api/business/farm'
import type { AuthorizedFarm } from '@/api/business/farm/types'

const { sys_user_status, sys_user_gender, sys_user_role } = toRefs(useDict('sys_user_status', 'sys_user_gender', 'sys_user_role')); 

const sysUserStatusTagOptions = computed(() => {
  return (sys_user_status.value || []).map((opt: any) => ({
    ...opt,
    // 兜底：如果字典没配置 elTagType，则按 value 做视觉一致性
    elTagType:
      opt.elTagType ??
      (String(opt.value) === '1'
        ? 'success'
        : String(opt.value) === '0'
          ? 'danger'
          : String(opt.value) === '2'
            ? 'warning'
            : 'primary')
  }))
})

// 统一前端状态定义：0 正常，1 停用
// 后端 UserStatusEnum：1=enabled，0=disabled（方向相反），所以做映射保证兼容。
const backendUserStatusToUi = (backendStatus: any): 0 | 1 => {
  // enabled(1) -> 正常(0)；disabled(0)/frozen(2) -> 停用(1)
  const s = String(backendStatus ?? '')
  return s === '1' ? 0 : 1
}

const uiUserStatusToBackend = (uiStatus: number): '0' | '1' => {
  // 正常(0) -> enabled(1)；停用(1) -> disabled(0)
  return uiStatus === 0 ? '1' : '0'
}

// 搜索表单
const searchForm = reactive({
  userAccount: '',
  userName: '',
  email: '',
  userRole: ''
})

const hasActiveSearch = computed(() =>
  [searchForm.userAccount, searchForm.userName, searchForm.email, searchForm.userRole].some((value) =>
    String(value || '').trim()
  )
)

// 用户列表
const userList = ref<SysUser[]>([])
const loading = ref(false)

const farmAuthDialogVisible = ref(false)
const farmAuthLoading = ref(false)
const farmAuthSaving = ref(false)
const farmAuthUser = ref<SysUser | null>(null)
const farmOptions = ref<AuthorizedFarm[]>([])
const selectedFarmIds = ref<string[]>([])

const farmBoundaryStatusLabel = (status: AuthorizedFarm['boundaryStatus']) => ({
  VALID: '业务对象已确认 · 空间边界已配置',
  UNRESOLVED: '业务对象已确认 · 空间边界待完善',
  INVALID: '业务对象已确认 · 空间边界需修正'
})[status]

const farmLocationLabel = (location?: string | null) =>
  location === '上海市崇明区' ? '上海崇明' : (location || '位置待完善')

const farmBoundaryStatusType = (status: AuthorizedFarm['boundaryStatus']) =>
  status === 'VALID' ? 'success' : status === 'INVALID' ? 'danger' : 'warning'

// 分页
const pagination = reactive({
  page: 1,
  size: 10,
  total: 0
})

// 对话框
const dialogVisible = ref(false)
const dialogTitle = ref('新增用户')
const submitting = ref(false)
const userFormRef = ref<FormInstance>()

// 用户表单
const userForm = reactive({
  id: null as number | null,
  userAccount: '',
  userName: '',
  userPassword: '',
  email: '',
  userRole: 'COMMON',
  status: 0,
  userAvatar: '',
  userProfile: '',
  name: '',
  gender: '',
  birthday: null as string | null,
  phoneNumber: '',
  address: '',
  remark: ''
})

// 头像：支持“本地预览 -> 确认后上传 -> 回填 userAvatar”
const avatarFile = ref<File | null>(null)
const avatarPresignedUrl = ref('') // 编辑时的远端预览 URL
const avatarLocalPreviewUrl = ref('') // 本地预览 URL（未提交前）
const avatarPreviewUrl = computed(() => avatarLocalPreviewUrl.value || avatarPresignedUrl.value || '')

const revokeLocalAvatarPreview = () => {
  if (avatarLocalPreviewUrl.value) {
    URL.revokeObjectURL(avatarLocalPreviewUrl.value)
  }
  avatarLocalPreviewUrl.value = ''
}

const handleAvatarChange = (uploadFile: any) => {
  const raw = uploadFile?.raw as File | undefined
  if (!raw) return

  const maxSize = 2 * 1024 * 1024
  if (raw.size > maxSize) {
    ElMessage.warning('头像图片大小不能超过 2MB')
    avatarFile.value = null
    revokeLocalAvatarPreview()
    return
  }

  avatarFile.value = raw
  revokeLocalAvatarPreview()
  avatarLocalPreviewUrl.value = URL.createObjectURL(raw)
}

const handleAvatarRemove = () => {
  avatarFile.value = null
  revokeLocalAvatarPreview()
}

// 表单验证规则
const userFormRules: FormRules = {
  userAccount: [
    { required: true, message: '请输入账号', trigger: 'blur' },
    { min: 2, max: 32, message: '账号长度在 2 到 32 个字符', trigger: 'blur' }
  ],
  userName: [
    { required: true, message: '请输入昵称', trigger: 'blur' }
  ],
  userPassword: [
    {
      validator: (_rule: any, value: string, callback: (e?: Error) => void) => {
        // 新增时必填；编辑时可不填（不修改密码）
        if (!userForm.id && (!value || !String(value).trim())) {
          return callback(new Error('请输入密码'))
        }
        if (value && String(value).trim() && String(value).trim().length < 8) {
          return callback(new Error('密码长度至少 8 位'))
        }
        callback()
      },
      trigger: 'blur'
    }
  ],
  // email: [
  //   { required: true, message: '请输入邮箱', trigger: 'blur' },
  //   { type: 'email', message: '请输入正确的邮箱格式', trigger: 'blur' }
  // ],
  userRole: [
    { required: true, message: '请选择角色', trigger: 'change' }
  ]
}

// 获取用户列表
const getUserList = async () => {
  loading.value = true
  try {
    // 构建查询参数，过滤空值
    const params: Record<string, any> = {
      pageNum: pagination.page,
      pageSize: pagination.size
    }
    if (searchForm.userAccount?.trim()) {
      params.userAccount = searchForm.userAccount.trim()
    }
    if (searchForm.userName?.trim()) {
      params.userName = searchForm.userName.trim()
    }
    if (searchForm.email?.trim()) {
      params.email = searchForm.email.trim()
    }
    if (searchForm.userRole?.trim()) {
      params.userRole = searchForm.userRole.trim()
    }

    const [err, res] = await to(getSysUserPageList(params))

    if (err) {
      ElMessage.error(err.message || '获取用户列表失败')
      userList.value = []
      pagination.total = 0
      return
    }

    // 接口返回格式固定为: { code: 200, rows: UserInfo[], total: number, msg: "success" }
    if (res && res.code === 200) {
      userList.value = (res.rows || []) as SysUser[]
      pagination.total = Number(res.total || 0)
    } else {
      ElMessage.error(res?.msg || '获取用户列表失败')
      userList.value = []
      pagination.total = 0
    }
  } catch (error: any) {
    ElMessage.error(error.message || '获取用户列表失败')
    userList.value = []
    pagination.total = 0
  } finally {
    loading.value = false
  }
}

// 搜索
const handleSearch = () => {
  pagination.page = 1
  getUserList()
}

// 重置
const handleReset = () => {
  searchForm.userAccount = ''
  searchForm.userName = ''
  searchForm.email = ''
  searchForm.userRole = ''
  pagination.page = 1
  getUserList()
}

// 新增用户
const handleAdd = () => {
  dialogTitle.value = '新增用户'
  dialogVisible.value = true
  resetForm()
}

// 编辑用户
const handleEdit = (row: SysUser) => {
  dialogTitle.value = '编辑用户'
  dialogVisible.value = true

  // 重置头像选择/预览状态：编辑时默认先展示预签名预览，只有点击按钮后才允许选择新文件
  avatarFile.value = null
  revokeLocalAvatarPreview()
  avatarPresignedUrl.value = ''

  userForm.id = row.id ?? null
  userForm.userAccount = row.userAccount || ''
  userForm.userName = row.userName || ''
  userForm.userPassword = ''
  userForm.email = row.email || ''
  userForm.userRole = row.userRole || 'COMMON'
  userForm.status = backendUserStatusToUi(row.status)
  userForm.userAvatar = row.userAvatar || ''
  userForm.userProfile = row.userProfile || ''
  userForm.name = row.name || ''
  userForm.gender = row.gender || ''
  userForm.birthday = (row as any).birthday || null
  userForm.phoneNumber = row.phoneNumber || ''
  userForm.address = row.address || ''
  userForm.remark = row.remark || ''

  // 若已有头像（objectName），拉取预签名 URL 供弹窗展示预览
  if (row.userAvatar) {
    ;(async () => {
      const [preErr, preRes] = await to(previewRustFsObject(String(row.userAvatar)))
      if (!preErr && preRes && Number(preRes.code) === 200) {
        avatarPresignedUrl.value = String(preRes.data?.url || '')
      }
    })()
  }
}

const openFarmAuthorization = async (row: SysUser) => {
  if (row.id == null) return
  farmAuthUser.value = row
  farmAuthDialogVisible.value = true
  farmAuthLoading.value = true
  try {
    const [farmsResult, assignedResult] = await Promise.all([
      getAdminFarms(),
      getAdminUserFarmIds(String(row.id))
    ])
    if (farmsResult.code !== 200 || assignedResult.code !== 200) {
      throw new Error(farmsResult.msg || assignedResult.msg || '加载农场授权失败')
    }
    farmOptions.value = farmsResult.data || []
    selectedFarmIds.value = (assignedResult.data || []).map(String)
  } catch (error: any) {
    farmOptions.value = []
    selectedFarmIds.value = []
    ElMessage.error(error?.message || '加载农场授权失败')
  } finally {
    farmAuthLoading.value = false
  }
}

const saveFarmAuthorization = async () => {
  if (farmAuthUser.value?.id == null || selectedFarmIds.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      `确认将账号“${farmAuthUser.value.userAccount}”的农场授权替换为当前所选 ${selectedFarmIds.value.length} 项？`,
      '高风险授权变更确认',
      { type: 'warning', confirmButtonText: '确认变更', cancelButtonText: '取消' }
    )
    farmAuthSaving.value = true
    const response = await replaceAdminUserFarms(String(farmAuthUser.value.id), selectedFarmIds.value)
    if (response.code !== 200) throw new Error(response.msg || '保存农场授权失败')
    ElMessage.success('农场授权已更新')
    farmAuthDialogVisible.value = false
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return
    ElMessage.error(error?.message || '保存农场授权失败')
  } finally {
    farmAuthSaving.value = false
  }
}

// 删除用户
const handleDelete = async (row: SysUser) => {
  try {
    await ElMessageBox.confirm(`确定要删除用户 "${row.userAccount}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })

    const [err, res] = await to(deleteSysUser(row.id as number))

    if (err) {
      ElMessage.error(err.message || '删除用户失败')
      return
    }

    if (res && String(res.code) === '200') {
      ElMessage.success('删除成功')
      getUserList()
    } else {
      ElMessage.error(res?.msg || '删除用户失败')
    }
  } catch {
    // 用户取消
  }
}

// 提交表单
const handleSubmit = async () => {
  if (!userFormRef.value) return

  await userFormRef.value.validate(async (valid) => {
    if (!valid) return

    submitting.value = true
    try {
      const oldAvatar = String(userForm.userAvatar || '').trim()

      // 1) 头像：若选择了本地文件，则先上传 RustFS 并回填 userAvatar
      const avatarUploadResult = await uploadAvatarToRustFsIfNeeded()
      if (!avatarUploadResult.ok) return

      if (userForm.id) {
        // 更新用户
        const { id, status, userPassword, ...updateData } = userForm
        const payload: any = {
          ...updateData,
          status: uiUserStatusToBackend(status)
        }
        // 编辑时：userPassword 为空则不传，避免覆盖密码
        if (userPassword && String(userPassword).trim()) {
          payload.userPassword = encryptByPublicKey(userPassword)
        }
        const [err, res] = await to(updateSysUser(id as number, payload))

        if (err) {
          ElMessage.error(err.message || '更新用户失败')
          submitting.value = false
          return
        }

        if (res && String(res.code) === '200') {
          // 更新成功后，如果本次上传了新头像，尝试删除旧头像（失败不阻断主流程）
          if (avatarUploadResult.uploaded) {
            const newAvatar = String(avatarUploadResult.newAvatar || '').trim()
            if (oldAvatar && newAvatar && oldAvatar !== newAvatar) {
              await deleteRustFsFile(oldAvatar).catch((delErr: any) => {
                ElMessage.warning(delErr?.message || '新头像已生效，但旧头像删除失败，请稍后重试')
              })
            }
          }
          ElMessage.success('更新成功')
          dialogVisible.value = false
          getUserList()
        } else {
          ElMessage.error(res?.msg || '更新用户失败')
        }
      } else {
        // 创建用户
        const { id, status, userPassword, ...createData } = userForm
        const payload: any = {
          ...createData,
          userPassword: encryptByPublicKey(userPassword),
          status: uiUserStatusToBackend(status)
        }
        const [err, res] = await to(createSysUser(payload))

        if (err) {
          ElMessage.error(err.message || '创建用户失败')
          submitting.value = false
          return
        }

        if (res && String(res.code) === '200') {
          ElMessage.success('创建成功')
          dialogVisible.value = false
          getUserList()
        } else {
          ElMessage.error(res?.msg || '创建用户失败')
        }
      }
    } catch (error: any) {
      ElMessage.error(error.message || (userForm.id ? '更新用户失败' : '创建用户失败'))
    } finally {
      submitting.value = false
    }
  })
}

// 重置表单
const resetForm = () => {
  userForm.id = null
  userForm.userAccount = ''
  userForm.userName = ''
  userForm.userPassword = ''
  userForm.email = ''
  userForm.userRole = 'COMMON'
  userForm.status = 0
  userForm.userAvatar = ''
  userForm.userProfile = ''
  userForm.name = ''
  userForm.gender = ''
  userForm.birthday = null
  userForm.phoneNumber = ''
  userForm.address = ''
  userForm.remark = ''

  avatarFile.value = null
  avatarPresignedUrl.value = ''
  revokeLocalAvatarPreview()

  userFormRef.value?.clearValidate()
}

// 对话框关闭
const handleDialogClose = () => {
  resetForm()
}

// 分页大小改变
const handleSizeChange = () => {
  getUserList()
}

// 页码改变
const handlePageChange = () => {
  getUserList()
}

onMounted(() => {
  getUserList()
})

// 新增/编辑：如用户选择了本地头像文件，则先上传 RustFS 并回填 userForm.userAvatar
const uploadAvatarToRustFsIfNeeded = async (): Promise<{ ok: boolean; uploaded: boolean; newAvatar: string }> => {
  if (!avatarFile.value) return { ok: true, uploaded: false, newAvatar: String(userForm.userAvatar || '') }

  const [upErr, upRes] = await to<ResponseData<any>>(uploadFileToRustFs(avatarFile.value, 'AVATAR'))
  if (upErr) {
    ElMessage.error(upErr.message || '头像上传失败')
    return { ok: false, uploaded: false, newAvatar: '' }
  }

  if (!upRes || String(upRes.code) !== '200' || !upRes.data?.name) {
    ElMessage.error(upRes?.msg || '头像上传失败')
    return { ok: false, uploaded: false, newAvatar: '' }
  }

  const newAvatar = String(upRes.data.name)
  userForm.userAvatar = newAvatar
  avatarFile.value = null
  revokeLocalAvatarPreview()
  return { ok: true, uploaded: true, newAvatar }
}

// 修改密码相关
const changePwdDialogVisible = ref(false)
const changePwdFormRef = ref<FormInstance>()
const changingPwd = ref(false)
const changePwdForm = reactive({
  userId: '' as string | number,
  newPassword: '',
  confirmPassword: ''
})
const changePwdRules: FormRules = {
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '至少 8 位字符', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule: any, value: string, callback: (e?: Error) => void) => {
        if (value !== changePwdForm.newPassword) return callback(new Error('两次输入的密码不一致'))
        callback()
      },
      trigger: 'blur'
    }
  ]
}

const openChangePwd = (row: SysUser) => {
  changePwdForm.userId = row.id ?? ''
  changePwdForm.newPassword = ''
  changePwdForm.confirmPassword = ''
  changePwdDialogVisible.value = true
}

const submitChangePwd = async () => {
  if (!changePwdFormRef.value) return
  await changePwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    changingPwd.value = true
    try {
      const encNew = encryptByPublicKey(changePwdForm.newPassword)
      const encConfirm = encryptByPublicKey(changePwdForm.confirmPassword)
      const [err, res] = await to(changeSysUserPassword(changePwdForm.userId, {
        encryptedNewPassword: encNew,
        encryptedConfirmPassword: encConfirm
      }))
      if (err) {
        ElMessage.error(err.message || '修改密码失败')
        return
      }
      if (res && String(res.code) === '200') {
        ElMessage.success('修改密码成功')
        changePwdDialogVisible.value = false
      } else {
        ElMessage.error(res?.msg || '修改密码失败')
      }
    } finally {
      changingPwd.value = false
    }
  })
}
</script>

<style lang="scss" scoped>
.admin-users {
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

  .avatar-wrap {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .avatar-file-tip {
    font-size: 12px;
    color: #909399;
  }
}
</style>
