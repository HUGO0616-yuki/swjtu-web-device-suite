<template>
  <el-dialog
    v-model="visible"
    title="审批文档"
    width="500px"
    :before-close="handleClose"
    @update:model-value="handleVisibleChange"
  >
    <div class="approval-content">
      <!-- 文档信息 -->
      <div class="document-info">
        <div class="info-item">
          <span class="label">文档名称:</span>
          <span class="value">{{ document?.title }}</span>
        </div>
        <div class="info-item">
          <span class="label">提交人:</span>
          <span class="value">{{ document?.creator_name || '未知' }}</span>
        </div>
        <div class="info-item">
          <span class="label">文件名:</span>
          <span class="value">{{ document?.file_name }}</span>
        </div>
        <div class="info-item">
          <span class="label">提交时间:</span>
          <span class="value">{{ formatDate(document?.created_at) }}</span>
        </div>
      </div>

      <!-- 审批表单 -->
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="80px"
      >
        <el-form-item
          label="审批结果"
          prop="action"
        >
          <el-radio-group v-model="form.action">
            <el-radio value="approve">
              通过
            </el-radio>
            <el-radio value="reject">
              驳回
            </el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item
          v-if="form.action === 'reject'"
          label="驳回原因"
          prop="reason"
        >
          <el-input
            v-model="form.reason"
            type="textarea"
            :rows="3"
            placeholder="请输入驳回原因"
          />
        </el-form-item>

        <el-form-item
          v-else
          label="审批意见"
          prop="reason"
        >
          <el-input
            v-model="form.reason"
            type="textarea"
            :rows="2"
            placeholder="可选，输入审批意见"
          />
        </el-form-item>
      </el-form>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          :disabled="!isFormValid"
          @click="handleSubmit"
        >
          确认
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import type { FormInstance, FormRules } from 'element-plus'
import { approveDocument, rejectDocument, type PendingDocument } from '@/api/approvals'

interface Props {
  modelValue: boolean
  document: PendingDocument | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'success'): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const formRef = ref<FormInstance>()
const submitting = ref(false)

const form = ref({
  action: 'approve',
  reason: ''
})

const rules: FormRules = {
  action: [{ required: true, message: '请选择审批结果', trigger: 'change' }],
  reason: [
    {
      validator: (rule, value, callback) => {
        if (form.value.action === 'reject' && !value) {
          callback(new Error('驳回时必须填写原因'))
        } else {
          callback()
        }
      },
      trigger: 'blur'
    }
  ]
}

const isFormValid = computed(() => {
  if (!form.value.action) return false
  if (form.value.action === 'reject' && !form.value.reason) return false
  return true
})

const formatDate = (date: string | Date | undefined) => {
  if (!date) return '-'
  const d = new Date(date)
  return d.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const handleVisibleChange = (value: boolean) => {
  if (!value) {
    resetForm()
  }
}

const resetForm = () => {
  form.value = {
    action: 'approve',
    reason: ''
  }
  formRef.value?.resetFields()
}

const handleClose = () => {
  emit('update:modelValue', false)
}

const handleSubmit = async () => {
  if (!props.document) return

  try {
    submitting.value = true
    await formRef.value?.validate()

    if (form.value.action === 'approve') {
      await approveDocument(props.document.id, { reason: form.value.reason || undefined })
    } else {
      await rejectDocument(props.document.id, { reason: form.value.reason })
    }

    emit('success')
    handleClose()
  } catch (error) {
    console.error('审批失败:', error)
  } finally {
    submitting.value = false
  }
}

watch(() => props.document, (newDoc) => {
  if (newDoc && props.modelValue) {
    resetForm()
  }
})
</script>

<style scoped>
.approval-content {
  padding: 10px 0;
}

.document-info {
  background: #f5f7fa;
  padding: 15px;
  border-radius: 8px;
  margin-bottom: 20px;
}

.info-item {
  display: flex;
  margin-bottom: 10px;
}

.info-item:last-child {
  margin-bottom: 0;
}

.info-item .label {
  color: #909399;
  width: 80px;
  flex-shrink: 0;
}

.info-item .value {
  color: #303133;
  font-weight: 500;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
