<template>
  <div class="document-list-page">
    <el-row :gutter="20">
      <!-- 左侧分类树 -->
      <el-col :span="5">
        <el-card shadow="never" class="category-card">
          <template #header>
            <div class="card-header">
              <span>文档分类</span>
              <el-icon @click="refreshCategories" class="refresh-icon">
                <Refresh />
              </el-icon>
            </div>
          </template>

          <el-tree
            ref="categoryTreeRef"
            :data="categoryTree"
            :props="treeProps"
            :highlight-current="true"
            node-key="id"
            @node-click="handleCategoryClick"
            class="category-tree"
          >
            <template #default="{ node, data }">
              <div class="tree-node">
                <el-icon><Folder /></el-icon>
                <span class="node-label">{{ node.label }}</span>
                <span class="node-count">({{ data.document_count || 0 }})</span>
              </div>
            </template>
          </el-tree>
        </el-card>
      </el-col>

      <!-- 右侧文档列表 -->
      <el-col :span="19">
        <el-card shadow="never" class="list-card">
          <!-- 搜索和筛选 -->
          <div class="filter-bar">
            <el-input
              v-model="searchKeyword"
              placeholder="搜索文档名称、描述..."
              clearable
              @clear="handleSearch"
              @keyup.enter="handleSearch"
              class="search-input"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-button type="primary" @click="handleSearch">
              <el-icon><Search /></el-icon>
              搜索
            </el-button>
          </div>

          <!-- 文档列表 -->
          <div v-loading="loading" class="document-list">
            <el-row :gutter="20">
              <el-col
                v-for="doc in documents"
                :key="doc.id"
                :span="8"
                class="document-col"
              >
                <el-card shadow="hover" class="document-card" @click="handleDocumentClick(doc)">
                  <div class="document-header">
                    <el-icon :size="40" color="#409EFF">
                      <Document />
                    </el-icon>
                    <el-tag
                      v-if="doc.status === 'published'"
                      type="success"
                      size="small"
                    >
                      已发布
                    </el-tag>
                    <el-tag
                      v-else-if="doc.status === 'pending'"
                      type="warning"
                      size="small"
                    >
                      待审批
                    </el-tag>
                    <el-tag
                      v-else-if="doc.status === 'draft'"
                      type="info"
                      size="small"
                    >
                      草稿
                    </el-tag>
                  </div>

                  <div class="document-info">
                    <h3 class="document-title" :title="doc.title">
                      {{ doc.title }}
                    </h3>
                    <p class="document-description">
                      {{ doc.description || '暂无描述' }}
                    </p>

                    <div class="document-meta">
                      <div class="meta-item">
                        <el-icon><Folder /></el-icon>
                        <span>{{ doc.category_name || '未分类' }}</span>
                      </div>
                      <div class="meta-item">
                        <el-icon><User /></el-icon>
                        <span>{{ doc.uploader_name || '未知' }}</span>
                      </div>
                      <div class="meta-item">
                        <el-icon><Calendar /></el-icon>
                        <span>{{ formatDate(doc.upload_time) }}</span>
                      </div>
                    </div>
                  </div>

                  <div class="document-actions">
                    <el-button
                      type="primary"
                      size="small"
                      @click.stop="handleDownload(doc)"
                      :disabled="!canDownload(doc)"
                    >
                      <el-icon><Download /></el-icon>
                      下载
                    </el-button>
                    <el-button
                      size="small"
                      @click.stop="handleViewDetail(doc)"
                    >
                      <el-icon><View /></el-icon>
                      详情
                    </el-button>
                  </div>
                </el-card>
              </el-col>
            </el-row>

            <!-- 空状态 -->
            <el-empty
              v-if="!loading && documents.length === 0"
              description="暂无文档"
            />

            <!-- 分页 -->
            <div class="pagination-wrapper" v-if="total > 0">
              <el-pagination
                v-model:current-page="currentPage"
                v-model:page-size="pageSize"
                :page-sizes="[12, 24, 48, 96]"
                :total="total"
                layout="total, sizes, prev, pager, next, jumper"
                @size-change="handleSizeChange"
                @current-change="handlePageChange"
              />
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Refresh,
  Folder,
  Document,
  Search,
  User,
  Calendar,
  Download,
  View
} from '@element-plus/icons-vue'
import { getAccessibleCategories, getDocumentList, downloadDocument } from '@/api/document'

const router = useRouter()

// 分类树数据
const categoryTree = ref<any[]>([])
const treeProps = {
  children: 'children',
  label: 'name'
}
const categoryTreeRef = ref()

// 文档列表数据
const documents = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(12)
const total = ref(0)

// 搜索关键词
const searchKeyword = ref('')

// 当前选中的分类
const selectedCategoryId = ref<number | null>(null)

// 用户权限
const userPermissions = ref<Map<number, any>>(new Map())

/**
 * 加载可访问的分类
 */
const loadAccessibleCategories = async () => {
  try {
    const data: any = await getAccessibleCategories()

    // 构建分类树
    categoryTree.value = buildCategoryTree(data)

    // 加载权限信息
    data.forEach((category: any) => {
      if (category.permissions) {
        userPermissions.value.set(category.id, category.permissions)
      }
    })
  } catch (error) {
    console.error('加载分类失败:', error)
    ElMessage.error('加载分类失败')
  }
}

/**
 * 构建分类树
 */
const buildCategoryTree = (categories: any[]) => {
  const map = new Map()
  const roots: any[] = []

  // 先创建映射
  categories.forEach((category) => {
    map.set(category.id, { ...category, children: [] })
  })

  // 构建树形结构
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
 * 刷新分类列表
 */
const refreshCategories = () => {
  loadAccessibleCategories()
}

/**
 * 分类点击事件
 */
const handleCategoryClick = (data: any) => {
  selectedCategoryId.value = data.id
  currentPage.value = 1
  loadDocuments()
}

/**
 * 加载文档列表
 */
const loadDocuments = async () => {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      page_size: pageSize.value
    }

    if (selectedCategoryId.value) {
      params.category_id = selectedCategoryId.value
    }

    if (searchKeyword.value) {
      params.keyword = searchKeyword.value
    }

    const response: any = await getDocumentList(params)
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
 * 搜索
 */
const handleSearch = () => {
  currentPage.value = 1
  loadDocuments()
}

/**
 * 分页大小改变
 */
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadDocuments()
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  currentPage.value = page
  loadDocuments()
}

/**
 * 文档卡片点击
 */
const handleDocumentClick = (doc: any) => {
  handleViewDetail(doc)
}

/**
 * 查看详情
 */
const handleViewDetail = (doc: any) => {
  router.push({
    name: 'DocumentDetail',
    params: { id: doc.id }
  })
}

/**
 * 下载文档
 */
const handleDownload = async (doc: any) => {
  if (!canDownload(doc)) {
    ElMessage.warning('您没有下载此文档的权限')
    return
  }

  try {
    const blob = await downloadDocument(doc.id)

    // 创建下载链接
    const url = window.URL.createObjectURL(blob as Blob)
    const link = document.createElement('a')
    link.href = url
    link.download = doc.filename || doc.title
    link.click()
    window.URL.revokeObjectURL(url)

    ElMessage.success('下载成功')
  } catch (error) {
    console.error('下载失败:', error)
    ElMessage.error('下载失败')
  }
}

/**
 * 检查是否有下载权限
 */
const canDownload = (doc: any) => {
  if (!doc.category_id) return false

  const permissions = userPermissions.value.get(doc.category_id)
  return permissions && permissions.can_download
}

/**
 * 格式化日期
 */
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN')
}

// 初始化
onMounted(() => {
  loadAccessibleCategories()
  loadDocuments()
})
</script>

<style scoped>
.document-list-page {
  padding: 20px;
}

.category-card {
  min-height: calc(100vh - 140px);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.refresh-icon {
  cursor: pointer;
  transition: transform 0.3s;
}

.refresh-icon:hover {
  transform: rotate(180deg);
}

.category-tree {
  margin-top: 10px;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
}

.node-label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-count {
  color: #909399;
  font-size: 12px;
}

.list-card {
  min-height: calc(100vh - 140px);
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.search-input {
  flex: 1;
  max-width: 400px;
}

.document-list {
  min-height: 400px;
}

.document-col {
  margin-bottom: 20px;
}

.document-card {
  cursor: pointer;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.document-card:hover {
  transform: translateY(-4px);
  transition: transform 0.3s;
}

.document-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 12px;
}

.document-info {
  flex: 1;
  margin-bottom: 16px;
}

.document-title {
  font-size: 16px;
  font-weight: 600;
  margin: 0 0 8px 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.document-description {
  font-size: 14px;
  color: #606266;
  margin: 0 0 12px 0;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  min-height: 40px;
}

.document-meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #909399;
}

.document-actions {
  display: flex;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}
</style>
