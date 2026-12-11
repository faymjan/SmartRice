<template>
  <el-dialog :model-value="visible" :title="title" width="480px" @close="onClose">
    <el-form label-width="96px" class="px-2">
      <el-form-item label="ID">
        <el-input v-model="form.id" disabled />
      </el-form-item>
      <el-form-item label="名称">
        <el-input v-model="form.name" placeholder="请输入名称" />
      </el-form-item>
      <el-form-item label="编码">
        <el-input v-model="form.code" placeholder="请输入编码" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="onClose">取 消</el-button>
      <el-button type="primary" :loading="submitting" @click="onOk">保 存</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

const props = withDefaults(defineProps<{
  visible: boolean
  title?: string
  id?: string | number
  submit?: (data: any) => Promise<boolean> | boolean
}>(), {
  visible: false,
  title: '编辑'
})
const emit = defineEmits<{ (e: 'update:visible', v: boolean): void }>()

const form = ref<any>({ id: '', name: '', code: '' })
const submitting = ref(false)

watch(() => props.visible, (v) => {
  if (v) {
    form.value.id = props.id ?? ''
  } else {
    form.value = { id: '', name: '', code: '' }
  }
})

const onClose = () => emit('update:visible', false)
const onOk = async () => {
  submitting.value = true
  const ok = (await props.submit?.({ ...form.value })) ?? true
  submitting.value = false
  if (ok) emit('update:visible', false)
}
</script>

