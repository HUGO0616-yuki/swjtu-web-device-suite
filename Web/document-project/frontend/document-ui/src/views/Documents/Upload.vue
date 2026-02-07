<template>
  <div class="document-upload-page">
    <el-row :gutter="20">
      <!-- 左侧上传区域 -->
      <el-col :span="16">
        <el-card shadow="never" class="upload-card">
          <template #header>
            <span>上传文档</span>
          </template>

          <el-form
            ref="formRef"
            :model="form"
            :rules="rules"
            label-width="100px"
            v-loading="uploading"
          >
            <!-- 文件上传 -->
            <el-form-item label="选择文件" required>
              <el-upload
                ref="uploadRef"
                class="upload-area"
                drag
                :action="uploadUrl"
                :headers="uploadHeaders"
                :auto-upload="false"
                :limit="1"
                :on-change="handleFileChange"
                :on-remove="handleFileRemove"
                :on-exceed="handleExceed"
                :before-upload="beforeUpload"
                accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.jpg,.jpeg,.png,.gif,.bmp"
              >
                <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
                <div class="el-upload__text">
                  将文件拖到此处，或<em>点击选择文件</em>
                </div>
                <template #tip>
                  <div class="el-upload__tip">
                    支持 PDF、Word、Excel、PPT、TXT、图片等格式，文件大小不超过 50MB
                  </div>
                </template>
              </el-upload>
            </el-form-item>

            <!-- 文档标题 -->
            <el-form-item label="文档标题" prop="title">
              <el-input
                v-model="form.title"
                placeholder="请输入文档标题"
                maxlength="100"
                show-word-limit
              />
            </el-form-item>

            <!-- 文档分类 -->
            <el-form-item label="文档分类" prop="category_id" required>
              <el-select
                v-model="form.category_id"
                placeholder="请选择分类"
                style="width: 100%"
                filterable
              >
                <el-option
                  v-for="category in uploadableCategories"
                  :key="category.id"
                  :label="category.name"
                  :value="category.id"
                >
                  <div class="category-option">
                    <span>{{ category.name }}</span>
                    <el-tag
                      v-if="!category.permissions?.can_upload"
                      type="danger"
                      size="small"
                    >
                      无权限
                    </el-tag>
                  </div>
                </el-option>
              </el-select>
              <div class="form-tip">
                只显示您有上传权限的分类
              </div>
            </el-form-item>

            <!-- 文档描述 -->
            <el-form-item label="文档描述" prop="description">
              <el-input
                v-model="form.description"
                type="textarea"
                :rows="4"
                placeholder="请输入文档描述（选填）"
                maxlength="500"
                show-word-limit
              />
            </el-form-item>

            <!-- 上传进度 -->
            <el-form-item v-if="uploadProgress > 0">
              <div class="progress-wrapper">
                <span>上传进度: {{ uploadProgress }}%</span>
                <el-progress
                  :percentage="uploadProgress"
                  :status="uploadProgress === 100 ? 'success' : undefined"
                />
              </div>
            </el-form-item>

            <!-- 操作按钮 -->
            <el-form-item>
              <el-button
                type="primary"
                :loading="uploading"
                @click="handleSubmit"
                :disabled="!selectedFile"
              >
                <el-icon><Upload /></el-icon>
                {{ uploading ? '上传中...' : '开始上传' }}
              </el-button>
              <el-button @click="handleReset">
                重置
              </el-button>
              <el-button @click="handleCancel" v-if="!uploading">
                取消
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧提示信息 -->
      <el-col :span="8">
        <el-card shadow="never" class="info-card">
          <template #header>
            <span>上传须知</span>
          </template>

          <div class="info-content">
            <h4><el-icon><InfoFilled /></el-icon> 文件要求</h4>
            <ul>
              <li>文件大小：不超过 50MB</li>
              <li>支持格式：PDF、Word、Excel、PPT、TXT、图片等</li>
              <li>文件名：不能包含特殊字符</li>
            </ul>

            <h4><el-icon><InfoFilled /></el-icon> 上传流程</h4>
            <ol>
              <li>选择要上传的文件</li>
              <li>填写文档标题和描述</li>
              <li>选择文档分类（需要有上传权限）</li>
              <li>点击"开始上传"按钮</li>
              <li>文档将作为草稿保存</li>
              <li>在"我的文档"中提交审批</li>
            </ol>

            <h4><el-icon><WarningFilled /></el-icon> 注意事项</h4>
            <ul>
              <li>上传的文档默认为草稿状态</li>
              <li>需要提交审批后才能发布</li>
              <li>只能上传到有权限的分类</li>
              <li>草稿状态的文档可以编辑或删除</li>
            </ul>
          </div>
        </el-card>

        <!-- 我的上传统计 -->
        <el-card shadow="never" class="stats-card">
          <template #header>
            <span>我的统计</span>
          </template>

          <div class="stats-content">
            <div class="stat-item">
              <el-icon :size="32" color="#409EFF"><Document /></el-icon>
              <div class="stat-info">
                <div class="stat-label">总上传数</div>
                <div class="stat-value">{{ stats.total }}</div>
              </div>
            </div>
            <div class="stat-item">
              <el-icon :size="32" color="#67C23A"><CircleCheckFilled /></el-icon>
              <div class="stat-info">
                <div class="stat-label">已发布</div>
                <div class="stat-value">{{ stats.published }}</div>
              </div>
            </div>
            <div class="stat-item">
              <el-icon :size="32" color="#E6A23C"><Clock /></el-icon>
              <div class="stat-info">
                <div class="stat-label">待审批</div>
                <div class="stat-value">{{ stats.pending }}</div>
              </div>
            </div>
            <div class="stat-item">
              <el-icon :size="32" color="#909399"><Edit /></el-icon>
              <div class="stat-info">
                <div class="stat-label">草稿</div>
                <div class="stat-value">{{ stats.draft }}</div>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type UploadInstance, type UploadRawFile } from 'element-plus'
import {
  Upload,
  UploadFilled,
  InfoFilled,
  WarningFilled,
  Document,
  CircleCheckFilled,
  Clock,
  Edit
} from '@element-plus/icons-vue'
import { uploadLocalDocument, getMyDocuments, getAccessibleCategories } from '@/api/document'

const router = useRouter()

// 表单
const formRef = ref<FormInstance>()
const uploadRef = ref<UploadInstance>()
const form = ref({
  title: '',
  category_id: null,
  description: ''
})

// 表单验证规则
const rules = {
  title: [
    { required: true, message: '请输入文档标题', trigger: 'blur' },
    { min: 2, max: 100, message: '标题长度在 2 到 100 个字符', trigger: 'blur' }
  ],
  category_id: [
    { required: true, message: '请选择文档分类', trigger: 'change' }
  ]
}

// 文件
const selectedFile = ref<File | null>(null)

// 上传状态
const uploading = ref(false)
const uploadProgress = ref(0)

// 可上传的分类
const uploadableCategories = ref<any[]>([])

// 我的统计
const stats = ref({
  total: 0,
  published: 0,
  pending: 0,
  draft: 0
})

// 上传URL和headers
const uploadUrl = computed(() => {
  return `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001'}/documents/uploads/local`
})

const uploadHeaders = computed(() => {
  const token = localStorage.getItem('access_token')
  return {
    Authorization: `Bearer ${token}`
  }
})

/**
 * 加载可上传的分类
 */
const loadUploadableCategories = async () => {
  try {
    const data: any = await getAccessibleCategories()
    // 过滤出有上传权限的分类
    uploadableCategories.value = data.filter((cat: any) =>
      cat.permissions && cat.permissions.can_upload
    )
  } catch (error) {
    console.error('加载分类失败:', error)
  }
}

/**
 * 加载我的统计
 */
const loadMyStats = async () => {
  try {
    const response: any = await getMyDocuments({ page: 1, page_size: 1 })
    const total = response.total || 0

    // 获取各状态的文档数
    const [draftRes, pendingRes, publishedRes] = await Promise.all([
      getMyDocuments({ status: 'draft', page: 1, page_size: 1 }),
      getMyDocuments({ status: 'pending', page: 1, page_size: 1 }),
      getMyDocuments({ status: 'published', page: 1, page_size: 1 })
    ])

    stats.value = {
      total,
      draft: draftRes.total || 0,
      pending: pendingRes.total || 0,
      published: publishedRes.total || 0
    }
  } catch (error) {
    console.error('加载统计失败:', error)
  }
}

/**
 * 文件选择事件
 */
const handleFileChange = (file: any) => {
  selectedFile.value = file.raw

  // 自动填充标题（使用文件名，去掉扩展名）
  if (!form.value.title) {
    const fileName = file.name
    const title = fileName.substring(0, fileName.lastIndexOf('.'))
    form.value.title = title
  }
}

/**
 * 文件移除事件
 */
const handleFileRemove = () => {
  selectedFile.value = null
  form.value.title = ''
}

/**
 * 超出文件数量限制
 */
const handleExceed = () => {
  ElMessage.warning('最多只能上传 1 个文件')
}

/**
 * 上传前校验
 */
const beforeUpload = (file: UploadRawFile) => {
  const maxSize = 50 * 1024 * 1024 // 50MB

  if (file.size > maxSize) {
    ElMessage.error('文件大小不能超过 50MB')
    return false
  }

  return true
}

/**
 * 提交上传
 */
const handleSubmit = async () => {
  if (!formRef.value) return

  // 验证表单
  await formRef.value.validate(async (valid) => {
    if (!valid) {
      return false
    }

    if (!selectedFile.value) {
      ElMessage.warning('请选择要上传的文件')
      return false
    }

    uploading.value = true
    uploadProgress.value = 0

    try {
      // 创建FormData
      const formData = new FormData()
      formData.append('file', selectedFile.value)
      formData.append('title', form.value.title)
      formData.append('category_id', form.value.category_id.toString())
      if (form.value.description) {
        formData.append('description', form.value.description)
      }

      // 模拟上传进度
      const progressInterval = setInterval(() => {
        if (uploadProgress.value < 90) {
          uploadProgress.value += 10
        }
      }, 200)

      // 上传文档
      await uploadLocalDocument(formData)

      clearInterval(progressInterval)
      uploadProgress.value = 100

      ElMessage.success('文档上传成功！')

      // 延迟跳转
      setTimeout(() => {
        ElMessageBox.confirm(
          '文档上传成功，是否继续上传？',
          '提示',
          {
            confirmButtonText: '继续上传',
            cancelButtonText: '返回我的文档',
            type: 'success'
          }
        ).then(() => {
          handleReset()
        }).catch(() => {
          router.push('/documents/my')
        })
      }, 500)

    } catch (error) {
      console.error('上传失败:', error)
      ElMessage.error('上传失败，请重试')
    } finally {
      uploading.value = false
    }
  })
}

/**
 * 重置表单
 */
const handleReset = () => {
  formRef.value?.resetFields()
  uploadRef.value?.clearFiles()
  selectedFile.value = null
  uploadProgress.value = 0
}

/**
 * 取消上传
 */
const handleCancel = () => {
  router.back()
}

// 初始化
onMounted(() => {
  loadUploadableCategories()
  loadMyStats()
})
</script>

<style scoped>
.document-upload-page {
  padding: 20px;
}

.upload-card,
.info-card,
.stats-card {
  margin-bottom: 20px;
}

.upload-area {
  width: 100%;
}

.el-icon--upload {
  font-size: 67px;
  color: #409EFF;
  margin-bottom: 16px;
}

.el-upload__text {
  font-size: 14px;
  color: #606266;
}

.el-upload__text em {
  color: #409EFF;
  font-style: normal;
}

.el-upload__tip {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.progress-wrapper {
  width: 100%;
}

.progress-wrapper span {
  display: block;
  margin-bottom: 8px;
  font-size: 14px;
  color: #606266;
}

.category-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.info-content h4 {
  font-size: 16px;
  font-weight: 600;
  margin: 16px 0 12px 0;
  display: flex;
  align-items: center;
  gap: 6px;
}

.info-content h4:first-child {
  margin-top: 0;
}

.info-content ul,
.info-content ol {
  margin: 0;
  padding-left: 20px;
  color: #606266;
  font-size: 14px;
}

.info-content li {
  margin-bottom: 6px;
  line-height: 1.6;
}

.stats-content {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.stat-info {
  flex: 1;
}

.stat-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}
</style>
