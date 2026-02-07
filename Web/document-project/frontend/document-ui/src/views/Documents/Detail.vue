<template>
  <div class="document-detail-page">
    <el-page-header @back="handleBack" class="page-header">
      <template #content>
        <span class="page-title">{{ document?.title || '文档详情' }}</span>
      </template>
    </el-page-header>

    <el-row :gutter="20" v-loading="loading">
      <!-- 左侧文档信息 -->
      <el-col :span="16">
        <el-card shadow="never" class="info-card">
          <template #header>
            <div class="card-header">
              <span>文档信息</span>
              <el-tag
                v-if="document?.status === 'published'"
                type="success"
              >
                已发布
              </el-tag>
              <el-tag
                v-else-if="document?.status === 'pending'"
                type="warning"
              >
                待审批
              </el-tag>
              <el-tag
                v-else-if="document?.status === 'draft'"
                type="info"
              >
                草稿
              </el-tag>
            </div>
          </template>

          <el-descriptions :column="2" border>
            <el-descriptions-item label="文档标题">
              {{ document?.title || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="文档分类">
              {{ document?.category_name || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="上传者">
              {{ document?.uploader_name || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="上传时间">
              {{ formatDate(document?.upload_time) }}
            </el-descriptions-item>
            <el-descriptions-item label="文件类型">
              {{ document?.file_type || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="文件大小">
              {{ formatFileSize(document?.file_size) }}
            </el-descriptions-item>
            <el-descriptions-item label="版本号">
              v{{ document?.version || 1 }}
            </el-descriptions-item>
            <el-descriptions-item label="下载次数">
              {{ document?.download_count || 0 }} 次
            </el-descriptions-item>
            <el-descriptions-item label="查看次数">
              {{ document?.view_count || 0 }} 次
            </el-descriptions-item>
          </el-descriptions>

          <el-divider />

          <div class="description-section">
            <h3>文档描述</h3>
            <p>{{ document?.description || '暂无描述' }}</p>
          </div>

          <el-divider />

          <div class="action-section">
            <el-button
              type="primary"
              size="large"
              @click="handleDownload"
              :disabled="!canDownload"
            >
              <el-icon><Download /></el-icon>
              下载文档
            </el-button>
            <el-button size="large" @click="handlePreview" v-if="canPreview">
              <el-icon><View /></el-icon>
              在线预览
            </el-button>
          </div>
        </el-card>

        <!-- 版本历史 -->
        <el-card shadow="never" class="version-card">
          <template #header>
            <span>版本历史</span>
          </template>

          <el-timeline>
            <el-timeline-item
              v-for="version in versions"
              :key="version.id"
              :timestamp="formatDate(version.created_at)"
              placement="top"
            >
              <el-card>
                <div class="version-item">
                  <div class="version-header">
                    <h4>v{{ version.version }} - {{ version.version_name }}</h4>
                    <el-tag
                      v-if="version.is_current"
                      type="success"
                      size="small"
                    >
                      当前版本
                    </el-tag>
                  </div>
                  <p>{{ version.changelog || '无更新说明' }}</p>
                  <div class="version-meta">
                    <span>创建者: {{ version.creator_name || '未知' }}</span>
                    <span>文件大小: {{ formatFileSize(version.file_size) }}</span>
                  </div>
                </div>
              </el-card>
            </el-timeline-item>
          </el-timeline>
        </el-card>
      </el-col>

      <!-- 右侧预览 -->
      <el-col :span="8">
        <el-card shadow="never" class="preview-card">
          <template #header>
            <span>文档预览</span>
          </template>

          <div v-if="canPreview" class="preview-container">
            <!-- PDF预览 -->
            <iframe
              v-if="document?.file_type === 'pdf'"
              :src="previewUrl"
              class="preview-frame"
            ></iframe>

            <!-- 图片预览 -->
            <el-image
              v-else-if="isImage(document?.file_type)"
              :src="previewUrl"
              fit="contain"
              class="preview-image"
            >
              <template #error>
                <div class="image-error">
                  <el-icon><PictureFilled /></el-icon>
                  <span>图片加载失败</span>
                </div>
              </template>
            </el-image>

            <!-- 其他文件类型 -->
            <el-empty
              v-else
              description="此文件类型不支持在线预览"
              :image-size="120"
            />
          </div>

          <el-empty
            v-else
            description="您没有预览此文档的权限"
            :image-size="120"
          />
        </el-card>

        <!-- 权限信息 -->
        <el-card shadow="never" class="permission-card">
          <template #header>
            <span>您的权限</span>
          </template>

          <div class="permission-list">
            <div class="permission-item">
              <el-icon :color="canView ? '#67C23A' : '#909399'">
                <View />
              </el-icon>
              <span>查看权限</span>
              <el-tag :type="canView ? 'success' : 'info'" size="small">
                {{ canView ? '有权限' : '无权限' }}
              </el-tag>
            </div>
            <div class="permission-item">
              <el-icon :color="canDownload ? '#67C23A' : '#909399'">
                <Download />
              </el-icon>
              <span>下载权限</span>
              <el-tag :type="canDownload ? 'success' : 'info'" size="small">
                {{ canDownload ? '有权限' : '无权限' }}
              </el-tag>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 预览对话框 -->
    <el-dialog
      v-model="previewDialogVisible"
      title="文档预览"
      width="80%"
      fullscreen
    >
      <iframe
        v-if="document?.file_type === 'pdf'"
        :src="previewUrl"
        class="preview-frame-full"
      ></iframe>
      <el-image
        v-else-if="isImage(document?.file_type)"
        :src="previewUrl"
        fit="contain"
        class="preview-image-full"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Download,
  View,
  PictureFilled
} from '@element-plus/icons-vue'
import {
  getDocumentDetail,
  downloadDocument,
  getDocumentVersions,
  checkPermission
} from '@/api/document'

const route = useRoute()
const router = useRouter()

// 文档详情
const document = ref<any>(null)
const versions = ref<any[]>([])
const loading = ref(false)

// 权限
const canView = ref(false)
const canDownload = ref(false)

// 预览
const previewDialogVisible = ref(false)

// 预览URL
const previewUrl = computed(() => {
  if (!document.value) return ''

  // 构建预览URL（这里假设后端提供预览接口）
  const baseUrl = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001'
  return `${baseUrl}/documents/${document.value.id}/preview`
})

// 是否可以预览
const canPreview = computed(() => {
  if (!document.value || !canView.value) return false

  // 只有PDF和图片支持预览
  return document.value.file_type === 'pdf' || isImage(document.value.file_type)
})

// 判断是否是图片
const isImage = (fileType?: string) => {
  if (!fileType) return false
  const imageTypes = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']
  return imageTypes.includes(fileType.toLowerCase())
}

/**
 * 加载文档详情
 */
const loadDocumentDetail = async () => {
  loading.value = true
  try {
    const id = Number(route.params.id)
    const data: any = await getDocumentDetail(id)
    document.value = data

    // 检查权限
    await checkPermissions()
  } catch (error) {
    console.error('加载文档详情失败:', error)
    ElMessage.error('加载文档详情失败')
  } finally {
    loading.value = false
  }
}

/**
 * 加载版本历史
 */
const loadVersions = async () => {
  try {
    const id = Number(route.params.id)
    const data: any = await getDocumentVersions(id)
    versions.value = data.items || data.data || []
  } catch (error) {
    console.error('加载版本历史失败:', error)
  }
}

/**
 * 检查权限
 */
const checkPermissions = async () => {
  if (!document.value?.category_id) return

  try {
    // 检查查看权限
    const viewPermission: any = await checkPermission(
      document.value.category_id,
      'view'
    )
    canView.value = viewPermission.has_permission || false

    // 检查下载权限
    const downloadPermission: any = await checkPermission(
      document.value.category_id,
      'download'
    )
    canDownload.value = downloadPermission.has_permission || false
  } catch (error) {
    console.error('检查权限失败:', error)
  }
}

/**
 * 下载文档
 */
const handleDownload = async () => {
  if (!canDownload.value) {
    ElMessage.warning('您没有下载此文档的权限')
    return
  }

  try {
    const blob = await downloadDocument(document.value.id)

    // 创建下载链接
    const url = window.URL.createObjectURL(blob as Blob)
    const link = document.createElement('a')
    link.href = url
    link.download = document.value.filename || document.value.title
    link.click()
    window.URL.revokeObjectURL(url)

    ElMessage.success('下载成功')
  } catch (error) {
    console.error('下载失败:', error)
    ElMessage.error('下载失败')
  }
}

/**
 * 预览文档
 */
const handlePreview = () => {
  if (!canPreview.value) {
    ElMessage.warning('此文件类型不支持在线预览')
    return
  }

  previewDialogVisible.value = true
}

/**
 * 返回上一页
 */
const handleBack = () => {
  router.back()
}

/**
 * 格式化日期
 */
const formatDate = (dateStr?: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

/**
 * 格式化文件大小
 */
const formatFileSize = (bytes?: number) => {
  if (!bytes) return '-'

  const units = ['B', 'KB', 'MB', 'GB']
  let size = bytes
  let unitIndex = 0

  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024
    unitIndex++
  }

  return `${size.toFixed(2)} ${units[unitIndex]}`
}

// 初始化
onMounted(() => {
  loadDocumentDetail()
  loadVersions()
})
</script>

<style scoped>
.document-detail-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
}

.info-card,
.version-card,
.preview-card,
.permission-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.description-section h3 {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 12px;
}

.description-section p {
  color: #606266;
  line-height: 1.6;
}

.action-section {
  display: flex;
  gap: 12px;
  justify-content: center;
}

.version-item {
  padding: 12px;
}

.version-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.version-header h4 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.version-item p {
  color: #606266;
  margin: 8px 0;
}

.version-meta {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: #909399;
}

.preview-container {
  min-height: 400px;
}

.preview-frame {
  width: 100%;
  height: 500px;
  border: none;
}

.preview-frame-full {
  width: 100%;
  height: calc(100vh - 120px);
  border: none;
}

.preview-image {
  width: 100%;
  max-height: 500px;
}

.preview-image-full {
  width: 100%;
  max-height: calc(100vh - 120px);
}

.image-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 200px;
  color: #909399;
}

.image-error .el-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.permission-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.permission-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.permission-item span {
  flex: 1;
  font-weight: 500;
}
</style>
