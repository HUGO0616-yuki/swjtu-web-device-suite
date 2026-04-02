<template>
  <el-dialog
    v-model="dialogVisible"
    title="驳回文档"
    width="500px"
    @closed="resetForm"
  >
    <div class="reject-content">
      <div
        v-if="document"
        class="document-info"
      >
        <p class="warning-text">
          确认驳回后，文档将回到驳回状态。
        </p>
        <div class="info-item">
          <span class="label">文档名称:</span>
          <span class="value">{{ document.title }}</span>
        </div>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="80px"
      >
        <el-form-item
          label="驳回原因"
          prop="reason"
        >
          <el-input
            v-model="form.reason"
            type="textarea"
            :rows="4"
            placeholder="请输入驳回原因"
          />
        </el-form-item>
      </el-form>
    </div>

    <template #footer>
      <el-button @click="dialogVisible = false">
        取消
      </el-button>
      <el-button
        type="danger"
        :loading="loading"
        @click="handleSubmit"
      >
        确认驳回
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { rejectDocument } from '@/api/approvals'

interface RejectTarget {
  id: number
  title: string
}

interface Props {
  visible: boolean
  document: RejectTarget | null
}

const props = defineProps<Props>()
const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
  (e: 'success'): void
}>()

const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({
  reason: ''
})

const rules: FormRules = {
  reason: [{ required: true, message: '请输入驳回原因', trigger: 'blur' }]
}

const dialogVisible = computed({
  get: () => props.visible,
  set: (value: boolean) => emit('update:visible', value)
})

const resetForm = () => {
  form.reason = ''
  formRef.value?.clearValidate()
}

const handleSubmit = async () => {
  if (!props.document) return
  const formEl = formRef.value
  if (!formEl) return

  const valid = await formEl.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await rejectDocument(props.document.id, { reason: form.reason.trim() })
    ElMessage.success('文档已驳回')
    emit('success')
    dialogVisible.value = false
  } catch (error) {
    console.error('Reject document failed:', error)
    ElMessage.error('驳回失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => props.visible,
  (value) => {
    if (value) resetForm()
  }
)
</script>

<style scoped>
.reject-content {
  padding-top: 8px;
}

.document-info {
  margin-bottom: 16px;
  padding: 12px;
  border-radius: 8px;
  background: #fef0f0;
}

.warning-text {
  margin: 0 0 12px;
  color: #e6a23c;
  font-size: 14px;
}

.info-item {
  display: flex;
  gap: 8px;
  line-height: 1.6;
}

.label {
  color: #909399;
  flex-shrink: 0;
}

.value {
  color: #303133;
  font-weight: 500;
}
</style>
