<template>
  <div class="alert-rules-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <h1>告警规则配置</h1>
      <div class="header-actions">
        <el-button type="primary" @click="refreshData" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="success" @click="showCreateDialog">
          <el-icon><Plus /></el-icon>
          新建规则
        </el-button>
      </div>
    </div>

    <!-- 筛选条件 -->
    <el-card class="filter-card" shadow="never">
      <el-form :model="filterForm" inline>
        <el-form-item label="严重程度">
          <el-select v-model="filterForm.severity" placeholder="全部" clearable style="width: 120px">
            <el-option label="紧急" value="emergency" />
            <el-option label="严重" value="critical" />
            <el-option label="警告" value="warning" />
            <el-option label="信息" value="info" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filterForm.enabled" placeholder="全部" clearable style="width: 120px">
            <el-option label="启用" :value="true" />
            <el-option label="禁用" :value="false" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchRules">查询</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 规则列表 -->
    <el-card class="table-card" shadow="never">
      <template #header>
        <span>规则列表</span>
        <el-tag class="count-tag" type="info">共 {{ ruleList.length }} 条</el-tag>
      </template>

      <el-table :data="ruleList" v-loading="loading" stripe style="width: 100%">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="规则名称" width="180" />
        <el-table-column label="规则类型" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ getRuleTypeLabel(row.rule_type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="数据源" width="100">
          <template #default="{ row }">
            {{ getSourceTypeLabel(row.source_type) }}
          </template>
        </el-table-column>
        <el-table-column label="条件" width="150">
          <template #default="{ row }">
            {{ getConditionLabel(row.condition_type) }} {{ row.threshold_value }}
          </template>
        </el-table-column>
        <el-table-column label="严重程度" width="100">
          <template #default="{ row }">
            <el-tag :type="getSeverityColor(row.severity)" size="small">
              {{ getSeverityLabel(row.severity) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-switch
              v-model="row.enabled"
              @change="toggleRuleStatus(row)"
              :loading="row.statusLoading"
            />
          </template>
        </el-table-column>
        <el-table-column prop="description" label="描述" min-width="150" show-overflow-tooltip />
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="editRule(row)">编辑</el-button>
            <el-button type="danger" link size="small" @click="deleteRule(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 创建/编辑规则对话框 -->
    <el-dialog
      v-model="ruleDialogVisible"
      :title="isEdit ? '编辑告警规则' : '新建告警规则'"
      width="650px"
    >
      <el-form
        ref="ruleFormRef"
        :model="ruleForm"
        :rules="ruleFormRules"
        label-width="100px"
      >
        <el-form-item label="规则名称" prop="name">
          <el-input v-model="ruleForm.name" placeholder="请输入规则名称" />
        </el-form-item>

        <el-form-item label="描述" prop="description">
          <el-input v-model="ruleForm.description" type="textarea" :rows="2" placeholder="请输入规则描述" />
        </el-form-item>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="规则类型" prop="rule_type">
              <el-select v-model="ruleForm.rule_type" style="width: 100%">
                <el-option label="阈值告警" value="threshold" />
                <el-option label="变化率告警" value="rate" />
                <el-option label="状态告警" value="status" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="数据源类型" prop="source_type">
              <el-select v-model="ruleForm.source_type" style="width: 100%">
                <el-option label="CPU" value="cpu" />
                <el-option label="内存" value="memory" />
                <el-option label="磁盘" value="disk" />
                <el-option label="网络" value="network" />
                <el-option label="进程" value="process" />
                <el-option label="设备" value="device" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="条件类型" prop="condition_type">
              <el-select v-model="ruleForm.condition_type" style="width: 100%">
                <el-option label="大于" value="greater_than" />
                <el-option label="小于" value="less_than" />
                <el-option label="等于" value="equal" />
                <el-option label="不等于" value="not_equal" />
                <el-option label="范围内" value="in_range" />
                <el-option label="范围外" value="out_of_range" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="阈值" prop="threshold_value">
              <el-input v-model="ruleForm.threshold_value" placeholder="如: 80" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="严重程度" prop="severity">
              <el-select v-model="ruleForm.severity" style="width: 100%">
                <el-option label="紧急" value="emergency" />
                <el-option label="严重" value="critical" />
                <el-option label="警告" value="warning" />
                <el-option label="信息" value="info" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="静默时间" prop="silence_duration">
              <el-input-number v-model="ruleForm.silence_duration" :min="0" :max="86400" style="width: 100%" />
              <span class="form-tip">秒</span>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="启用状态">
          <el-switch v-model="ruleForm.enabled" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="ruleDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitRuleForm" :loading="submitLoading">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Refresh, Plus } from '@element-plus/icons-vue'

// 类型定义
interface AlertRule {
  id: number
  name: string
  description: string | null
  rule_type: string
  source_type: string
  condition_type: string
  threshold_value: string
  severity: string
  enabled: boolean
  silence_duration: number
  statusLoading?: boolean
}

// 响应式数据
const loading = ref(false)
const submitLoading = ref(false)
const ruleList = ref<AlertRule[]>([])
const ruleDialogVisible = ref(false)
const isEdit = ref(false)
const ruleFormRef = ref<FormInstance>()

const filterForm = ref({
  severity: '',
  enabled: undefined as boolean | undefined
})

const ruleForm = reactive({
  id: 0,
  name: '',
  description: '',
  rule_type: 'threshold',
  source_type: 'cpu',
  condition_type: 'greater_than',
  threshold_value: '',
  severity: 'warning',
  enabled: true,
  silence_duration: 3600
})

const ruleFormRules: FormRules = {
  name: [{ required: true, message: '请输入规则名称', trigger: 'blur' }],
  rule_type: [{ required: true, message: '请选择规则类型', trigger: 'change' }],
  source_type: [{ required: true, message: '请选择数据源类型', trigger: 'change' }],
  condition_type: [{ required: true, message: '请选择条件类型', trigger: 'change' }],
  threshold_value: [{ required: true, message: '请输入阈值', trigger: 'blur' }],
  severity: [{ required: true, message: '请选择严重程度', trigger: 'change' }]
}

// API基础URL辅助函数（VITE_API_BASE_URL已包含/api/v1，这里使用不带/api/v1的基础URL）
const getApiBase = () => {
  const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
  return apiBase.replace('/api/v1', '')
}
const getToken = () => localStorage.getItem('access_token')

// 获取规则列表
const fetchRules = async () => {
  loading.value = true
  try {
    const token = getToken()
    if (!token) return

    let url = `${getApiBase()}/api/v1/alerts/rules`
    const params = new URLSearchParams()
    if (filterForm.value.severity) params.append('severity', filterForm.value.severity)
    if (filterForm.value.enabled !== undefined) params.append('enabled_only', String(filterForm.value.enabled))
    if (params.toString()) url += `?${params}`

    const response = await fetch(url, {
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      ruleList.value = await response.json()
    } else {
      ElMessage.error('获取规则列表失败')
    }
  } catch (error) {
    ElMessage.error('网络错误')
  } finally {
    loading.value = false
  }
}

// 显示创建对话框
const showCreateDialog = () => {
  isEdit.value = false
  Object.assign(ruleForm, {
    id: 0, name: '', description: '', rule_type: 'threshold',
    source_type: 'cpu', condition_type: 'greater_than', threshold_value: '',
    severity: 'warning', enabled: true, silence_duration: 3600
  })
  ruleDialogVisible.value = true
}

// 编辑规则
const editRule = (rule: AlertRule) => {
  isEdit.value = true
  Object.assign(ruleForm, rule)
  ruleDialogVisible.value = true
}

// 提交表单
const submitRuleForm = async () => {
  if (!ruleFormRef.value) return
  await ruleFormRef.value.validate(async (valid) => {
    if (!valid) return

    submitLoading.value = true
    try {
      const token = getToken()
      const url = isEdit.value
        ? `${getApiBase()}/api/v1/alerts/rules/${ruleForm.id}`
        : `${getApiBase()}/api/v1/alerts/rules`

      const response = await fetch(url, {
        method: isEdit.value ? 'PUT' : 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(ruleForm)
      })

      if (response.ok) {
        ElMessage.success(isEdit.value ? '更新成功' : '创建成功')
        ruleDialogVisible.value = false
        await fetchRules()
      } else {
        const error = await response.json()
        ElMessage.error(error.detail || '操作失败')
      }
    } catch (error) {
      ElMessage.error('网络错误')
    } finally {
      submitLoading.value = false
    }
  })
}

// 切换规则状态
const toggleRuleStatus = async (rule: AlertRule) => {
  rule.statusLoading = true
  try {
    const token = getToken()
    const response = await fetch(`${getApiBase()}/api/v1/alerts/rules/${rule.id}`, {
      method: 'PUT',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ enabled: rule.enabled })
    })

    if (response.ok) {
      ElMessage.success(rule.enabled ? '规则已启用' : '规则已禁用')
    } else {
      rule.enabled = !rule.enabled
      ElMessage.error('操作失败')
    }
  } catch (error) {
    rule.enabled = !rule.enabled
    ElMessage.error('网络错误')
  } finally {
    rule.statusLoading = false
  }
}

// 删除规则
const deleteRule = async (rule: AlertRule) => {
  try {
    await ElMessageBox.confirm(`确定要删除规则 "${rule.name}" 吗？`, '警告', { type: 'warning' })
    const token = getToken()
    const response = await fetch(`${getApiBase()}/api/v1/alerts/rules/${rule.id}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      ElMessage.success('删除成功')
      await fetchRules()
    } else {
      ElMessage.error('删除失败')
    }
  } catch (error: any) {
    if (error !== 'cancel') ElMessage.error('网络错误')
  }
}

// 辅助函数
const getRuleTypeLabel = (type: string) => {
  const labels: Record<string, string> = { threshold: '阈值', rate: '变化率', status: '状态' }
  return labels[type] || type
}

const getSourceTypeLabel = (type: string) => {
  const labels: Record<string, string> = {
    cpu: 'CPU', memory: '内存', disk: '磁盘', network: '网络', process: '进程', device: '设备'
  }
  return labels[type] || type
}

const getConditionLabel = (type: string) => {
  const labels: Record<string, string> = {
    greater_than: '>', less_than: '<', equal: '=', not_equal: '≠',
    in_range: '范围内', out_of_range: '范围外'
  }
  return labels[type] || type
}

const getSeverityLabel = (severity: string) => {
  const labels: Record<string, string> = { emergency: '紧急', critical: '严重', warning: '警告', info: '信息' }
  return labels[severity] || severity
}

const getSeverityColor = (severity: string) => {
  const colors: Record<string, string> = { emergency: 'danger', critical: 'danger', warning: 'warning', info: 'info' }
  return colors[severity] || 'info'
}

const refreshData = () => fetchRules()
const resetFilter = () => {
  filterForm.value = { severity: '', enabled: undefined }
  fetchRules()
}

onMounted(() => fetchRules())
</script>

<style scoped>
.alert-rules-page { padding: 20px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { font-size: 24px; font-weight: 600; margin: 0; }
.header-actions { display: flex; gap: 12px; }
.filter-card { margin-bottom: 20px; }
.table-card { margin-bottom: 20px; }
.count-tag { margin-left: auto; }
.form-tip { margin-left: 8px; color: #909399; font-size: 12px; }
</style>
