<template>
  <div class="dynamic-form-fields">
    <el-divider content-position="left">
      <el-icon><DocumentCopy /></el-icon>
      {{ templateName || '模板字段' }}
    </el-divider>

    <el-form-item
      v-for="field in fields"
      :key="field.id"
      :label="field.field_name"
      :prop="`fieldValues.${field.id}`"
      :rules="getFieldRules(field)"
    >
      <!-- 文本输入 -->
      <el-input
        v-if="field.field_type === 'text'"
        v-model="fieldValues[field.id]"
        :placeholder="`请输入${field.field_name}`"
        maxlength="200"
        show-word-limit
      />

      <!-- 多行文本 -->
      <el-input
        v-else-if="field.field_type === 'textarea'"
        v-model="fieldValues[field.id]"
        type="textarea"
        :rows="4"
        :placeholder="`请输入${field.field_name}`"
        maxlength="1000"
        show-word-limit
      />

      <!-- 数字输入 -->
      <el-input-number
        v-else-if="field.field_type === 'number'"
        v-model="fieldValues[field.id]"
        :placeholder="`请输入${field.field_name}`"
        style="width: 100%"
      />

      <!-- 日期选择 -->
      <el-date-picker
        v-else-if="field.field_type === 'date'"
        v-model="fieldValues[field.id]"
        type="date"
        :placeholder="`请选择${field.field_name}`"
        style="width: 100%"
        value-format="YYYY-MM-DD"
      />

      <!-- 下拉选择 -->
      <el-select
        v-else-if="field.field_type === 'select'"
        v-model="fieldValues[field.id]"
        :placeholder="`请选择${field.field_name}`"
        style="width: 100%"
        clearable
      >
        <el-option
          v-for="option in parseOptions(field.options)"
          :key="option.value"
          :label="option.label"
          :value="option.value"
        />
      </el-select>

      <!-- 字段说明 -->
      <div
        v-if="field.description"
        class="field-description"
      >
        {{ field.description }}
      </div>
    </el-form-item>

    <el-empty
      v-if="fields.length === 0"
      description="该模板暂无自定义字段"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { DocumentCopy } from '@element-plus/icons-vue'

interface TemplateField {
  id: number
  field_name: string
  field_type: 'text' | 'textarea' | 'number' | 'date' | 'select'
  is_required: boolean
  options?: string
  description?: string
}

interface Props {
  fields: TemplateField[]
  templateName?: string
  modelValue: Record<number, string>
}

const props = defineProps<Props>()
const emit = defineEmits<{
  (e: 'update:modelValue', value: Record<number, string>): void
}>()

// 内部字段值存储
const fieldValues = ref<Record<number, string>>({ ...props.modelValue })

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  fieldValues.value = { ...newVal }
}, { deep: true })

// 监听内部值变化并同步
watch(fieldValues, (newVal) => {
  emit('update:modelValue', { ...newVal })
}, { deep: true })

// 监听字段变化，初始化值
watch(() => props.fields, (newFields) => {
  // 保留已有值，初始化新字段
  newFields.forEach(field => {
    if (fieldValues.value[field.id] === undefined) {
      fieldValues.value[field.id] = ''
    }
  })
}, { immediate: true, deep: true })

/**
 * 获取字段验证规则
 */
const getFieldRules = (field: TemplateField) => {
  if (!field.is_required) return []

  return [
    {
      required: true,
      message: `请填写${field.field_name}`,
      trigger: ['blur', 'change']
    }
  ]
}

/**
 * 解析选项
 */
const parseOptions = (optionsJson?: string): Array<{ label: string; value: string }> => {
  if (!optionsJson) return []

  try {
    const parsed = JSON.parse(optionsJson)
    if (Array.isArray(parsed)) {
      return parsed.map(item => {
        if (typeof item === 'string') {
          return { label: item, value: item }
        }
        return item
      })
    }
    return []
  } catch {
    return []
  }
}

/**
 * 验证所有字段
 */
const validate = (): boolean => {
  for (const field of props.fields) {
    if (field.is_required && !fieldValues.value[field.id]) {
      return false
    }
  }
  return true
}

/**
 * 获取字段值
 */
const getFieldValues = (): Record<number, string> => {
  return { ...fieldValues.value }
}

/**
 * 重置字段值
 */
const reset = () => {
  fieldValues.value = {}
  props.fields.forEach(field => {
    fieldValues.value[field.id] = ''
  })
}

// 暴露方法
defineExpose({
  validate,
  getFieldValues,
  reset
})
</script>

<style scoped>
.dynamic-form-fields {
  margin-bottom: 20px;
}

.field-description {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.el-divider__text {
  display: flex;
  align-items: center;
  gap: 6px;
}
</style>
