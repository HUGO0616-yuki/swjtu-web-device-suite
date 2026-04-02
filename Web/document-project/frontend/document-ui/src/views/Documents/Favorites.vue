<template>
  <div class="favorites-page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>我的收藏</span>
          <el-button
            :loading="loading"
            @click="refreshFavorites"
          >
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </div>
      </template>

      <!-- 收藏列表 -->
      <div
        v-loading="loading"
        class="favorites-content"
      >
        <!-- 网格视图 -->
        <el-row
          v-if="viewMode === 'grid'"
          :gutter="20"
        >
          <el-col
            v-for="item in favorites"
            :key="item.id"
            :span="8"
            class="favorite-col"
          >
            <el-card
              shadow="hover"
              class="favorite-card"
            >
              <div class="favorite-header">
                <el-icon
                  :size="40"
                  color="#F7BA2A"
                >
                  <StarFilled />
                </el-icon>
                <el-dropdown @command="handleCommand($event, item)">
                  <el-icon class="more-icon">
                    <MoreFilled />
                  </el-icon>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="view">
                        <el-icon><View /></el-icon>
                        查看详情
                      </el-dropdown-item>
                      <el-dropdown-item command="download">
                        <el-icon><Download /></el-icon>
                        下载
                      </el-dropdown-item>
                      <el-dropdown-item
                        command="unfavorite"
                        divided
                      >
                        <el-icon><Star /></el-icon>
                        取消收藏
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>

              <div
                class="favorite-body"
                @click="handleViewDetail(item.document)"
              >
                <h3
                  class="document-title"
                  :title="item.document.title"
                >
                  {{ item.document.title }}
                </h3>
                <p class="document-description">
                  {{ item.document.description || '暂无描述' }}
                </p>

                <div class="document-meta">
                  <div class="meta-item">
                    <el-icon><Folder /></el-icon>
                    <span>{{ item.document.project_name || '未分配项目' }}</span>
                  </div>
                  <div class="meta-item">
                    <el-icon><User /></el-icon>
                    <span>{{ item.document.uploader_name || '未知' }}</span>
                  </div>
                  <div class="meta-item">
                    <el-icon><Calendar /></el-icon>
                    <span>{{ formatDate(item.created_at) }}</span>
                  </div>
                </div>
              </div>

              <div class="favorite-footer">
                <el-button
                  type="primary"
                  size="small"
                  @click="handleDownload(item.document)"
                >
                  <el-icon><Download /></el-icon>
                  下载
                </el-button>
                <el-button
                  size="small"
                  @click="handleUnfavorite(item)"
                >
                  <el-icon><Star /></el-icon>
                  取消收藏
                </el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <!-- 空状态 -->
        <el-empty
          v-if="!loading && favorites.length === 0"
          description="暂无收藏的文档"
        >
          <el-button
            type="primary"
            @click="goToBrowse"
          >
            去浏览文档
          </el-button>
        </el-empty>

        <!-- 分页 -->
        <div
          v-if="total > 0"
          class="pagination-wrapper"
        >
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

    <!-- 统计卡片 -->
    <el-row
      :gutter="20"
      class="stats-row"
    >
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <el-statistic
            title="收藏总数"
            :value="total"
          >
            <template #prefix>
              <el-icon
                :size="20"
                color="#F7BA2A"
              >
                <StarFilled />
              </el-icon>
            </template>
          </el-statistic>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <el-statistic
            title="今日新增"
            :value="todayCount"
          >
            <template #prefix>
              <el-icon
                :size="20"
                color="#67C23A"
              >
                <CirclePlusFilled />
              </el-icon>
            </template>
          </el-statistic>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <el-statistic
            title="本周新增"
            :value="weekCount"
          >
            <template #prefix>
              <el-icon
                :size="20"
                color="#409EFF"
              >
                <TrendCharts />
              </el-icon>
            </template>
          </el-statistic>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <el-statistic
            title="最近收藏"
            :value="recentCount"
          >
            <template #prefix>
              <el-icon
                :size="20"
                color="#E6A23C"
              >
                <Clock />
              </el-icon>
            </template>
          </el-statistic>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Refresh,
  StarFilled,
  Star,
  MoreFilled,
  View,
  Download,
  Folder,
  User,
  Calendar,
  CirclePlusFilled,
  TrendCharts,
  Clock
} from '@element-plus/icons-vue'
import {
  getFavoriteDocuments,
  unfavoriteDocument,
  downloadDocument
} from '@/api/document'

const router = useRouter()

// 数据
const favorites = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(12)
const total = ref(0)

// 视图模式
const viewMode = ref<'grid' | 'list'>('grid')

// 统计数据
const todayCount = ref(0)
const weekCount = ref(0)
const recentCount = ref(0)

/**
 * 加载收藏列表
 */
const loadFavorites = async () => {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      page_size: pageSize.value
    }

    const response: any = await getFavoriteDocuments(params)
    favorites.value = response.items || response.data || []
    total.value = response.total || 0
    calculateStats()
  } catch (error) {
    console.error('加载收藏失败:', error)
    ElMessage.error('加载收藏失败')
  } finally {
    loading.value = false
  }
}

/**
 * 刷新收藏列表
 */
const refreshFavorites = () => {
  loadFavorites()
}

/**
 * 分页大小改变
 */
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadFavorites()
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  currentPage.value = page
  loadFavorites()
}

/**
 * 命令处理
 */
const handleCommand = (command: string, item: any) => {
  switch (command) {
    case 'view':
      handleViewDetail(item.document)
      break
    case 'download':
      handleDownload(item.document)
      break
    case 'unfavorite':
      handleUnfavorite(item)
      break
  }
}

/**
 * 查看详情
 */
const handleViewDetail = (document: any) => {
  router.push({
    name: 'DocumentDetail',
    params: { id: document.id }
  })
}

/**
 * 下载文档
 */
const handleDownload = async (document: any) => {
  try {
    const blob = await downloadDocument(document.id)

    const url = window.URL.createObjectURL(blob as Blob)
    const link = window.document.createElement('a')
    link.href = url
    link.download = document.filename || document.title
    link.click()
    window.URL.revokeObjectURL(url)

    ElMessage.success('下载成功')
  } catch (error) {
    console.error('下载失败:', error)
    ElMessage.error('下载失败')
  }
}

/**
 * 取消收藏
 */
const handleUnfavorite = async (item: any) => {
  try {
    await unfavoriteDocument(item.document.id)
    ElMessage.success('已取消收藏')
    loadFavorites()
  } catch (error) {
    console.error('取消收藏失败:', error)
    ElMessage.error('取消收藏失败')
  }
}

/**
 * 去浏览文档
 */
const goToBrowse = () => {
  router.push('/documents/list')
}

/**
 * 格式化日期
 */
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN')
}

/**
 * 计算统计数据
 */
const calculateStats = () => {
  const now = new Date()
  const todayDate = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const weekAgo = new Date(todayDate.getTime() - 7 * 24 * 60 * 60 * 1000)

  let todayDocs = 0
  let weekDocs = 0
  let recentDocs = 0

  favorites.value.forEach((item: any) => {
    const createdAt = new Date(item.created_at)

    if (createdAt >= todayDate) {
      todayDocs++
      weekDocs++
      recentDocs++
    } else if (createdAt >= weekAgo) {
      weekDocs++
      recentDocs++
    }
  })

  todayCount.value = todayDocs
  weekCount.value = weekDocs
  recentCount.value = recentDocs
}

// 初始化
onMounted(() => {
  loadFavorites()
})
</script>

<style scoped>
.favorites-page {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.favorites-content {
  min-height: 400px;
}

.favorite-col {
  margin-bottom: 20px;
}

.favorite-card {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.favorite-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 12px;
}

.more-icon {
  cursor: pointer;
  transition: transform 0.3s;
}

.more-icon:hover {
  transform: rotate(90deg);
}

.favorite-body {
  flex: 1;
  cursor: pointer;
  margin-bottom: 16px;
}

.favorite-body:hover .document-title {
  color: #409EFF;
}

.document-title {
  font-size: 16px;
  font-weight: 600;
  margin: 0 0 8px 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition: color 0.3s;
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

.favorite-footer {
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

.stats-row {
  margin-top: 20px;
}

.stat-card {
  text-align: center;
}

.stat-card :deep(.el-statistic__head) {
  font-size: 14px;
  color: #909399;
}

.stat-card :deep(.el-statistic__content) {
  font-size: 28px;
  font-weight: 600;
}
</style>
