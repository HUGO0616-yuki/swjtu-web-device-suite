<template>
  <div class="my-documents-page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>我的文档</span>
          <el-button type="primary" @click="handleUpload">
            <el-icon><Upload /></el-icon>
            上传文档
          </el-button>
        </div>
      </template>

      <!-- 筛选器 -->
      <div class="filter-bar">
        <el-radio-group v-model="statusFilter" @change="handleStatusChange">
          <el-radio-button label="">全部</el-radio-button>
          <el-radio-button label="draft">草稿</el-radio-button>
          <el-radio-button label="pending">待审批</el-radio-button>
          <el-radio-button label="published">已发布</el-radio-button>
          <el-radio-button label="rejected">已驳回</el-radio-button>
        </el-radio-group>

        <el-input
          v-model="searchKeyword"
          placeholder="搜索文档名称..."
          clearable
          @clear="handleSearch"
          @keyup.enter="handleSearch"
          class="search-input"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
      </div>

      <!-- 文档表格 -->
      <el-table
        v-loading="loading"
        :data="documents"
        style="width: 100%; margin-top: 20px"
      >
        <el-table-column prop="title" label="文档标题" min-width="200">
          <template #default="{ row }">
            <div class="document-title-cell">
              <el-icon :size="24" color="#409EFF">
                <Document />
              </el-icon>
              <span class="title">{{ row.title }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="category_name" label="分类" width="150">
          <template #default="{ row }">
            {{ row.category_name || '未分类' }}
          </template>
        </el-table-column>

        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.status === 'draft'" type="info">
              草稿
            </el-tag>
            <el-tag v-else-if="row.status === 'pending'" type="warning">
              待审批
            </el-tag>
            <el-tag v-else-if="row.status === 'published'" type="success">
              已发布
            </el-tag>
            <el-tag v-else-if="row.status === 'rejected'" type="danger">
              已驳回
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="upload_time" label="上传时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.upload_time) }}
          </template>
        </el-table-column>

        <el-table-column prop="version" label="版本" width="80" align="center">
          <template #default="{ row }">
            v{{ row.version || 1 }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="280" fixed="right">
          <template #default="{ row }">
            <el-button-group>
              <el-button
                size="small"
                @click="handleView(row)"
              >
                查看
              </el-button>
              <el-button
                size="small"
                @click="handleEdit(row)"
                :disabled="row.status !== 'draft'"
              >
                编辑
              </el-button>
              <el-dropdown @command="(cmd) => handleDropdownCommand(cmd, row)">
                <el-button size="small">
                  更多<el-icon class="el-icon--right"><ArrowDown /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item
                      command="submit"
                      v-if="row.status === 'draft'"
                    >
                      <el-icon><Check /></el-icon>
                      提交审批
                    </el-dropdown-item>
                    <el-dropdown-item
                      command="favorite"
                      v-if="!row.is_favorite"
                    >
                      <el-icon><Star /></el-icon>
                      收藏
                    </el-dropdown-item>
                    <el-dropdown-item
                      command="unfavorite"
                      v-if="row.is_favorite"
                    >
                      <el-icon><StarFilled /></el-icon>
                      取消收藏
                    </el-dropdown-item>
                    <el-dropdown-item
                      command="delete"
                      :disabled="row.status !== 'draft'"
                      divided
                    >
                      <el-icon><Delete /></el-icon>
                      删除
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </el-button-group>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper" v-if="total > 0">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 编辑对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑文档"
      width="600px"
    >
      <el-form :model="editForm" label-width="100px">
        <el-form-item label="文档标题">
          <el-input v-model="editForm.title" placeholder="请输入文档标题" />
        </el-form-item>
        <el-form-item label="文档分类">
          <el-select
            v-model="editForm.category_id"
            placeholder="请选择分类"
            style="width: 100%"
          >
            <el-option
              v-for="category in accessibleCategories"
              :key="category.id"
              :label="category.name"
              :value="category.id"
              :disabled="!category.permissions?.can_upload"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="文档描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="4"
            placeholder="请输入文档描述"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Upload,
  Search,
  Document,
  ArrowDown,
  Check,
  Star,
  StarFilled,
  Delete
} from '@element-plus/icons-vue'
import {
  getMyDocuments,
  updateDocument,
  deleteDocument,
  submitForApproval,
  favoriteDocument,
  unfavoriteDocument,
  getAccessibleCategories
} from '@/api/document'

const router = useRouter()

// 数据
const documents = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 筛选
const statusFilter = ref('')
const searchKeyword = ref('')

// 可访问的分类
const accessibleCategories = ref<any[]>([])

// 编辑对话框
const editDialogVisible = ref(false)
const editForm = ref({
  id: 0,
  title: '',
  description: '',
  category_id: null
})

/**
 * 加载我的文档
 */
const loadMyDocuments = async () => {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      page_size: pageSize.value
    }

    if (statusFilter.value) {
      params.status = statusFilter.value
    }

    if (searchKeyword.value) {
      params.keyword = searchKeyword.value
    }

    const response: any = await getMyDocuments(params)
    documents.value = response.items || response.data || []
    total.value = response.total || 0
  } catch (error) {
    console.error('加载文档失败:', error)
    ElMessage.error('加载文档失败')
  } finally {
    loading.value = false
  }
}

/**
 * 加载可访问的分类
 */
const loadAccessibleCategories = async () => {
  try {
    const data: any = await getAccessibleCategories()
    accessibleCategories.value = data || []
  } catch (error) {
    console.error('加载分类失败:', error)
  }
}

/**
 * 状态筛选
 */
const handleStatusChange = () => {
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 搜索
 */
const handleSearch = () => {
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 分页大小改变
 */
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  currentPage.value = page
  loadMyDocuments()
}

/**
 * 上传文档
 */
const handleUpload = () => {
  router.push('/documents/upload')
}

/**
 * 查看文档
 */
const handleView = (doc: any) => {
  router.push({
    name: 'DocumentDetail',
    params: { id: doc.id }
  })
}

/**
 * 编辑文档
 */
const handleEdit = (doc: any) => {
  editForm.value = {
    id: doc.id,
    title: doc.title,
    description: doc.description || '',
    category_id: doc.category_id
  }
  editDialogVisible.value = true
}

/**
 * 保存编辑
 */
const handleSaveEdit = async () => {
  try {
    await updateDocument(editForm.value.id, {
      title: editForm.value.title,
      description: editForm.value.description,
      category_id: editForm.value.category_id
    })

    ElMessage.success('保存成功')
    editDialogVisible.value = false
    loadMyDocuments()
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error('保存失败')
  }
}

/**
 * 下拉菜单命令
 */
const handleDropdownCommand = async (command: string, doc: any) => {
  switch (command) {
    case 'submit':
      await handleSubmitForApproval(doc)
      break
    case 'favorite':
      await handleFavorite(doc)
      break
    case 'unfavorite':
      await handleUnfavorite(doc)
      break
    case 'delete':
      await handleDelete(doc)
      break
  }
}

/**
 * 提交审批
 */
const handleSubmitForApproval = async (doc: any) => {
  try {
    await submitForApproval(doc.id)
    ElMessage.success('提交审批成功')
    loadMyDocuments()
  } catch (error) {
    console.error('提交审批失败:', error)
    ElMessage.error('提交审批失败')
  }
}

/**
 * 收藏
 */
const handleFavorite = async (doc: any) => {
  try {
    await favoriteDocument(doc.id)
    ElMessage.success('收藏成功')
    loadMyDocuments()
  } catch (error) {
    console.error('收藏失败:', error)
    ElMessage.error('收藏失败')
  }
}

/**
 * 取消收藏
 */
const handleUnfavorite = async (doc: any) => {
  try {
    await unfavoriteDocument(doc.id)
    ElMessage.success('取消收藏成功')
    loadMyDocuments()
  } catch (error) {
    console.error('取消收藏失败:', error)
    ElMessage.error('取消收藏失败')
  }
}

/**
 * 删除文档
 */
const handleDelete = async (doc: any) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除文档"${doc.title}"吗？此操作不可恢复。`,
      '提示',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    await deleteDocument(doc.id)
    ElMessage.success('删除成功')
    loadMyDocuments()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error('删除失败')
    }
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
  loadMyDocuments()
  loadAccessibleCategories()
})
</script>

<style scoped>
.my-documents-page {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.filter-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}

.search-input {
  width: 300px;
}

.document-title-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.document-title-cell .title {
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
</style>
