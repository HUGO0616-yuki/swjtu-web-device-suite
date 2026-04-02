<template>
  <div class="applications-page">
    <el-card
      shadow="never"
      class="apply-card"
    >
      <template #header>
        <div class="card-header">
          <span>申请新分类</span>
          <el-button
            type="primary"
            @click="showApplyDialog = true"
          >
            <el-icon><Plus /></el-icon>
            发起申请
          </el-button>
        </div>
      </template>

      <!-- 申请列表 -->
      <el-table
        v-loading="loading"
        :data="applications"
        style="width: 100%"
      >
        <el-table-column
          prop="category_name"
          label="分类名称"
          min-width="150"
        />
        <el-table-column
          prop="category_code"
          label="分类代码"
          width="150"
        />
        <el-table-column
          prop="parent_name"
          label="上级分类"
          width="150"
        >
          <template #default="{ row }">
            {{ row.parent_name || '无（根分类）' }}
          </template>
        </el-table-column>
        <el-table-column
          prop="status"
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.status === 'pending'"
              type="warning"
            >
              待审批
            </el-tag>
            <el-tag
              v-else-if="row.status === 'approved'"
              type="success"
            >
              已批准
            </el-tag>
            <el-tag
              v-else-if="row.status === 'rejected'"
              type="danger"
            >
              已驳回
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="created_at"
          label="申请时间"
          width="180"
        >
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column
          prop="reason"
          label="申请理由"
          min-width="200"
        >
          <template #default="{ row }">
            {{ row.reason || '无' }}
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="200"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              size="small"
              @click="handleViewDetail(row)"
            >
              查看详情
            </el-button>
            <el-button
              v-if="row.status === 'pending'"
              size="small"
              type="danger"
              @click="handleDelete(row)"
            >
              撤销申请
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div
        v-if="total > 0"
        class="pagination-wrapper"
      >
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>

      <!-- 空状态 -->
      <el-empty
        v-if="!loading && applications.length === 0"
        description="暂无申请记录"
      />
    </el-card>

    <!-- 申请对话框 -->
    <el-dialog
      v-model="showApplyDialog"
      title="申请新分类"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
      >
        <el-form-item
          label="分类名称"
          prop="category_name"
        >
          <el-input
            v-model="form.category_name"
            placeholder="请输入分类名称"
            maxlength="50"
            show-word-limit
          />
        </el-form-item>

        <el-form-item
          label="分类代码"
          prop="category_code"
        >
          <el-input
            v-model="form.category_code"
            placeholder="请输入分类代码（英文）"
            maxlength="20"
            show-word-limit
          />
          <div class="form-tip">
            用于系统内部标识，建议使用英文，如：technical_docs
          </div>
        </el-form-item>

        <el-form-item
          label="上级分类"
          prop="parent_id"
        >
          <el-tree-select
            v-model="form.parent_id"
            :data="categoryTree"
            :props="{ label: 'name', value: 'id' }"
            placeholder="请选择上级分类（可选）"
            check-strictly
            clearable
            style="width: 100%"
          />
          <div class="form-tip">
            不选择则创建为根分类
          </div>
        </el-form-item>

        <el-form-item
          label="分类描述"
          prop="description"
        >
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            placeholder="请输入分类描述（选填）"
            maxlength="200"
            show-word-limit
          />
        </el-form-item>

        <el-form-item
          label="申请理由"
          prop="reason"
        >
          <el-input
            v-model="form.reason"
            type="textarea"
            :rows="4"
            placeholder="请说明申请此分类的理由"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showApplyDialog = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          @click="handleSubmit"
        >
          提交申请
        </el-button>
      </template>
    </el-dialog>

    <!-- 详情对话框 -->
    <el-dialog
      v-model="showDetailDialog"
      title="申请详情"
      width="600px"
    >
      <el-descriptions
        v-if="currentApplication"
        :column="2"
        border
      >
        <el-descriptions-item label="分类名称">
          {{ currentApplication.category_name }}
        </el-descriptions-item>
        <el-descriptions-item label="分类代码">
          {{ currentApplication.category_code }}
        </el-descriptions-item>
        <el-descriptions-item label="上级分类">
          {{ currentApplication.parent_name || '无（根分类）' }}
        </el-descriptions-item>
        <el-descriptions-item label="申请状态">
          <el-tag
            v-if="currentApplication.status === 'pending'"
            type="warning"
          >
            待审批
          </el-tag>
          <el-tag
            v-else-if="currentApplication.status === 'approved'"
            type="success"
          >
            已批准
          </el-tag>
          <el-tag
            v-else-if="currentApplication.status === 'rejected'"
            type="danger"
          >
            已驳回
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item
          label="申请时间"
          :span="2"
        >
          {{ formatDate(currentApplication.created_at) }}
        </el-descriptions-item>
        <el-descriptions-item
          label="分类描述"
          :span="2"
        >
          {{ currentApplication.description || '无' }}
        </el-descriptions-item>
        <el-descriptions-item
          label="申请理由"
          :span="2"
        >
          {{ currentApplication.reason || '无' }}
        </el-descriptions-item>
        <el-descriptions-item
          v-if="currentApplication.approval_comment"
          label="审批意见"
          :span="2"
        >
          {{ currentApplication.approval_comment }}
        </el-descriptions-item>
        <el-descriptions-item
          v-if="currentApplication.approved_at"
          label="审批时间"
          :span="2"
        >
          {{ formatDate(currentApplication.approved_at) }}
        </el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getMyApplications,
  createCategoryApplication,
  getAccessibleCategories,
  deleteCategoryApplication
} from '@/api/document'

// 申请列表
const applications = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 申请对话框
const showApplyDialog = ref(false)
const showDetailDialog = ref(false)
const formRef = ref<FormInstance>()
const submitting = ref(false)
const currentApplication = ref<any>(null)

// 表单数据
const form = ref<{
  category_name: string
  category_code: string
  parent_id: number | null
  description: string
  reason: string
}>({
  category_name: '',
  category_code: '',
  parent_id: null,
  description: '',
  reason: ''
})

// 分类树
const categoryTree = ref<any[]>([])

// 表单验证规则
const rules = {
  category_name: [
    { required: true, message: '请输入分类名称', trigger: 'blur' },
    { min: 2, max: 50, message: '名称长度在 2 到 50 个字符', trigger: 'blur' }
  ],
  category_code: [
    { required: true, message: '请输入分类代码', trigger: 'blur' },
    { pattern: /^[a-zA-Z0-9_]+$/, message: '只能包含字母、数字和下划线', trigger: 'blur' }
  ],
  reason: [
    { required: true, message: '请输入申请理由', trigger: 'blur' },
    { min: 10, max: 500, message: '理由长度在 10 到 500 个字符', trigger: 'blur' }
  ]
}

/**
 * 加载我的申请
 */
const loadMyApplications = async () => {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      page_size: pageSize.value
    }

    const response: any = await getMyApplications(params)
    applications.value = response.items || response.data || []
    total.value = response.total || 0
  } catch (error) {
    console.error('加载申请失败:', error)
    ElMessage.error('加载申请失败')
  } finally {
    loading.value = false
  }
}

/**
 * 加载分类树
 */
const loadCategoryTree = async () => {
  try {
    const data: any = await getAccessibleCategories()
    // 构建树形结构
    categoryTree.value = buildTree(data)
  } catch (error) {
    console.error('加载分类失败:', error)
  }
}

/**
 * 构建树形结构
 */
const buildTree = (categories: any[]) => {
  const map = new Map()
  const roots: any[] = []

  // 创建映射
  categories.forEach((category) => {
    map.set(category.id, { ...category, children: [] })
  })

  // 构建树
  categories.forEach((category) => {
    const node = map.get(category.id)
    if (category.parent_id && map.has(category.parent_id)) {
      map.get(category.parent_id).children.push(node)
    } else {
      roots.push(node)
    }
  })

  return roots
}

/**
 * 分页大小改变
 */
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadMyApplications()
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  currentPage.value = page
  loadMyApplications()
}

/**
 * 查看详情
 */
const handleViewDetail = (application: any) => {
  currentApplication.value = application
  showDetailDialog.value = true
}

/**
 * 删除申请
 */
const handleDelete = async (application: any) => {
  try {
    await ElMessageBox.confirm(
      `确定要撤销"${application.category_name}"的申请吗？`,
      '提示',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    await deleteCategoryApplication(application.id)
    ElMessage.success('申请已撤销')
    loadMyApplications()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('撤销申请失败:', error)
      ElMessage.error('撤销申请失败')
    }
  }
}

/**
 * 提交申请
 */
const handleSubmit = async () => {
  const formEl = formRef.value
  if (!formEl) return

  const valid = await formEl.validate().catch(() => false)
  if (!valid) return

  submitting.value = true

  try {
    await createCategoryApplication({
      category_name: form.value.category_name,
      category_code: form.value.category_code,
      parent_id: form.value.parent_id ?? undefined,
      description: form.value.description,
      reason: form.value.reason
    })

    ElMessage.success('申请提交成功，请等待管理员审批')

    showApplyDialog.value = false
    formEl.resetFields()
    form.value = {
      category_name: '',
      category_code: '',
      parent_id: null,
      description: '',
      reason: ''
    }

    loadMyApplications()
  } catch (error) {
    console.error('提交申请失败:', error)
    ElMessage.error('提交申请失败')
  } finally {
    submitting.value = false
  }
}

/**
 * 格式化日期
 */
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

// 初始化
onMounted(() => {
  loadMyApplications()
  loadCategoryTree()
})
</script>

<style scoped>
.applications-page {
  padding: 20px;
}

.apply-card {
  min-height: calc(100vh - 140px);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
</style>
