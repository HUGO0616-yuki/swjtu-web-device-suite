<template>
  <div class="document-detail-page document-detail">
    <el-page-header
      class="page-header"
      @back="handleBack"
    >
      <template #content>
        <span class="page-title">{{ document?.title || '文档详情' }}</span>
      </template>
    </el-page-header>

    <el-row
      v-loading="loading"
      :gutter="20"
    >
      <!-- 左侧文档信息 -->
      <el-col :span="16">
        <el-card
          shadow="never"
          class="info-card"
        >
          <template #header>
            <div class="card-header">
              <span>文档信息</span>
              <el-tag
                v-if="document?.status === 'approved'"
                type="success"
              >
                已审批
              </el-tag>
              <el-tag
                v-else-if="document?.status === 'pending_approval'"
                type="warning"
              >
                待审批
              </el-tag>
              <el-tag
                v-else-if="document?.status === 'rejected'"
                type="danger"
              >
                已驳回
              </el-tag>
              <el-tag
                v-else-if="document?.status === 'draft'"
                type="info"
              >
                草稿
              </el-tag>
            </div>
          </template>

          <el-descriptions
            :column="2"
            border
          >
            <el-descriptions-item label="文档标题">
              {{ document?.title || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="所属项目">
              <el-tag
                v-if="document?.project_name"
                type="primary"
              >
                {{ document.project_name }}
              </el-tag>
              <span v-else>未分配项目</span>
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
            <el-descriptions-item label="备份状态">
              <el-tag
                :type="document?.is_backed_up ? 'success' : 'info'"
                size="small"
              >
                {{ document?.is_backed_up ? '已备份' : '未备份' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="备份盘">
              {{ document?.backup_disk_name || '-' }}
            </el-descriptions-item>
            <el-descriptions-item v-if="document?.cloud_url" label="云盘链接">
              <el-link type="primary" :href="document.cloud_url" target="_blank">
                {{ document.cloud_url }}
              </el-link>
              <el-button size="small" link style="margin-left: 8px" @click="copyCloudUrl">复制</el-button>
            </el-descriptions-item>
            <el-descriptions-item v-if="documentTags.length > 0" label="标签">
              <el-tag
                v-for="tag in documentTags"
                :key="tag.id"
                :color="tag.color"
                style="margin-right: 4px; color: #fff; border: none"
                size="small"
              >
                {{ tag.name }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item
              v-if="document?.approved_at"
              label="审批时间"
            >
              {{ formatDate(document?.approved_at) }}
            </el-descriptions-item>
            <el-descriptions-item
              v-if="document?.backed_up_at"
              label="备份时间"
            >
              {{ formatDate(document?.backed_up_at) }}
            </el-descriptions-item>
          </el-descriptions>

          <el-divider />

          <div class="description-section">
            <h3>文档描述</h3>
            <p>{{ document?.description || '暂无描述' }}</p>
          </div>

          <!-- 模板字段值 -->
          <template v-if="fieldValues && fieldValues.length > 0">
            <el-divider />
            <div class="field-values-section">
              <h3>
                <el-icon><DocumentCopy /></el-icon>
                模板字段信息
              </h3>
              <el-descriptions
                :column="2"
                border
              >
                <el-descriptions-item
                  v-for="field in fieldValues"
                  :key="field.field_id"
                  :label="field.field_name"
                >
                  <el-tag
                    v-if="field.field_type === 'date'"
                    type="info"
                  >
                    {{ field.value || '-' }}
                  </el-tag>
                  <el-tag
                    v-else-if="field.field_type === 'number'"
                    type="success"
                  >
                    {{ field.value || '-' }}
                  </el-tag>
                  <span v-else>{{ field.value || '-' }}</span>
                </el-descriptions-item>
              </el-descriptions>
            </div>
          </template>

          <!-- 驳回原因 -->
          <template v-if="document?.status === 'rejected' && latestRejectReason">
            <el-divider />
            <div class="reject-reason-section">
              <h3>
                <el-icon><WarningFilled /></el-icon>
                驳回原因
              </h3>
              <el-alert
                type="error"
                :closable="false"
                show-icon
              >
                {{ latestRejectReason }}
              </el-alert>
            </div>
          </template>

          <el-divider />

          <div class="action-section">
            <el-button
              type="primary"
              size="large"
              @click="handleDownload"
            >
              <el-icon><Download /></el-icon>
              下载文档
            </el-button>
            <el-button
              v-if="canPreview"
              size="large"
              @click="handlePreview"
            >
              <el-icon><View /></el-icon>
              在线预览
            </el-button>
            <el-button
              v-if="canManualBackup"
              type="primary"
              plain
              size="large"
              @click="showManualBackupDialog"
            >
              <el-icon><DocumentCopy /></el-icon>
              手动备份
            </el-button>
            <el-button
              v-if="canManualBackup"
              size="large"
              @click="goToBackupHistory"
            >
              <el-icon><DocumentCopy /></el-icon>
              备份历史
            </el-button>
            <!-- 重新提交按钮 - 仅被驳回文档可见 -->
            <el-button
              v-if="document?.status === 'rejected' && canResubmit"
              type="warning"
              size="large"
              @click="showResubmitDialog"
            >
              <el-icon><RefreshRight /></el-icon>
              重新提交
            </el-button>
            <!-- 审批按钮 - 仅待审批文档且用户有权限时可见 -->
            <el-button
              v-if="canApprove && (loading || !document || document?.status === 'pending_approval')"
              type="success"
              size="large"
              :disabled="!document || document.status !== 'pending_approval'"
              @click="showApproveDialog"
            >
              <el-icon><Select /></el-icon>
              审批通过
            </el-button>
            <el-button
              v-if="canApprove && (loading || !document || document?.status === 'pending_approval')"
              type="danger"
              size="large"
              :disabled="!document || document.status !== 'pending_approval'"
              @click="showRejectDialog"
            >
              <el-icon><Close /></el-icon>
              驳回
            </el-button>
          </div>
        </el-card>

        <!-- 审批历史 -->
        <el-card
          shadow="never"
          class="approval-history-card approval-history"
        >
          <template #header>
            <span>审批历史</span>
          </template>

          <el-timeline v-if="approvalHistory.length > 0">
            <el-timeline-item
              v-for="record in approvalHistory"
              :key="record.id"
              :timestamp="formatDate(record.created_at)"
              placement="top"
              :type="getTimelineType(record.action)"
            >
              <el-card>
                <div class="history-item">
                  <div class="history-header">
                    <el-tag
                      :type="getActionTagType(record.action)"
                      size="small"
                    >
                      {{ getActionText(record.action) }}
                    </el-tag>
                  </div>
                  <p
                    v-if="record.reason"
                    class="history-reason"
                  >
                    {{ record.reason }}
                  </p>
                </div>
              </el-card>
            </el-timeline-item>
          </el-timeline>
          <el-empty
            v-else
            description="暂无审批历史"
          />
        </el-card>

        <!-- 版本历史 -->
        <el-card
          shadow="never"
          class="version-card"
        >
          <template #header>
            <div class="card-header">
              <span>版本历史</span>
              <el-button
                v-if="versions.length >= 2"
                size="small"
                type="primary"
                plain
                @click="showVersionCompare"
              >
                版本对比
              </el-button>
            </div>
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
                    <el-button
                      v-else
                      type="warning"
                      size="small"
                      plain
                      @click="handleRestoreVersion(version)"
                    >
                      恢复此版本
                    </el-button>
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
        <el-card
          shadow="never"
          class="preview-card"
        >
          <template #header>
            <span>文档预览</span>
          </template>

          <div
            v-if="canPreviewFile"
            class="preview-container"
          >
            <!-- PDF预览 -->
            <iframe
              v-if="previewType === 'pdf' && previewUrl"
              :src="previewUrl"
              class="preview-frame"
            />

            <!-- 图片预览 -->
            <el-image
              v-else-if="previewType === 'image' && previewUrl"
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

            <!-- Markdown预览 -->
            <div
              v-else-if="previewType === 'markdown' && markdownContent"
              class="markdown-preview"
            >
              <div
                class="markdown-content"
                v-html="renderedMarkdown"
              />
            </div>

            <!-- 纯文本预览 -->
            <div
              v-else-if="previewType === 'text' && textContent"
              class="text-preview"
            >
              <pre class="text-content">{{ textContent }}</pre>
            </div>

            <!-- Word预览 (需要转换) -->
            <div
              v-else-if="previewType === 'word'"
              class="convert-preview"
            >
              <el-empty
                v-if="!wordPreviewUrl && !converting"
                description="Word文档需要转换后预览"
                :image-size="120"
              >
                <el-button
                  type="primary"
                  @click="handleWordPreview"
                >
                  转换并预览
                </el-button>
              </el-empty>
              <div
                v-else-if="converting"
                class="converting"
              >
                <el-icon class="is-loading">
                  <Loading />
                </el-icon>
                <span>正在转换为PDF...</span>
              </div>
              <iframe
                v-else-if="wordPreviewUrl"
                :src="wordPreviewUrl"
                class="preview-frame"
              />
            </div>

            <!-- CAD预览 (需要转换) -->
            <div
              v-else-if="previewType === 'cad'"
              class="convert-preview"
            >
              <el-empty
                v-if="!cadPreviewUrl && !convertingCad"
                description="CAD文件需要转换后预览"
                :image-size="120"
              >
                <el-button
                  type="primary"
                  @click="handleCadPreview"
                >
                  转换并预览
                </el-button>
              </el-empty>
              <div
                v-else-if="convertingCad"
                class="converting"
              >
                <el-icon class="is-loading">
                  <Loading />
                </el-icon>
                <span>正在转换为图片...</span>
              </div>
              <el-image
                v-else-if="cadPreviewUrl"
                :src="cadPreviewUrl"
                fit="contain"
                class="preview-image"
              />
            </div>

            <el-empty
              v-else-if="!previewUrl && !markdownContent"
              description="点击「在线预览」按钮加载文档内容"
              :image-size="120"
            />

            <!-- 其他文件类型 -->
            <el-empty
              v-else
              description="此文件类型不支持在线预览"
              :image-size="120"
            />
          </div>

          <el-empty
            v-else
            description="请登录后预览此文档"
            :image-size="120"
          />
        </el-card>

        <!-- 文档模板信息 -->
        <el-card
          v-if="document?.template_name"
          shadow="never"
          class="template-card"
        >
          <template #header>
            <span>文档模板</span>
          </template>
          <div class="template-info">
            <el-icon><DocumentCopy /></el-icon>
            <span>{{ document.template_name }}</span>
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
        v-if="previewType === 'pdf' && previewUrl"
        :src="previewUrl"
        class="preview-frame-full"
      />
      <el-image
        v-else-if="previewType === 'image' && previewUrl"
        :src="previewUrl"
        fit="contain"
        class="preview-image-full"
      />
      <div
        v-else-if="previewType === 'markdown' && markdownContent"
        class="markdown-preview dialog-markdown-preview"
      >
        <div
          class="markdown-content"
          v-html="renderedMarkdown"
        />
      </div>
      <div
        v-else-if="previewType === 'word'"
        class="convert-preview dialog-preview-container"
      >
        <el-empty
          v-if="!wordPreviewUrl && !converting"
          description="Word文档需要转换后预览"
          :image-size="120"
        >
          <el-button
            type="primary"
            @click="handleWordPreview"
          >
            转换并预览
          </el-button>
        </el-empty>
        <div
          v-else-if="converting"
          class="converting"
        >
          <el-icon class="is-loading">
            <Loading />
          </el-icon>
          <span>正在转换为PDF...</span>
        </div>
        <iframe
          v-else-if="wordPreviewUrl"
          :src="wordPreviewUrl"
          class="preview-frame-full"
        />
      </div>
      <div
        v-else-if="previewType === 'cad'"
        class="convert-preview dialog-preview-container"
      >
        <el-empty
          v-if="!cadPreviewUrl && !convertingCad"
          description="CAD文件需要转换后预览"
          :image-size="120"
        >
          <el-button
            type="primary"
            @click="handleCadPreview"
          >
            转换并预览
          </el-button>
        </el-empty>
        <div
          v-else-if="convertingCad"
          class="converting"
        >
          <el-icon class="is-loading">
            <Loading />
          </el-icon>
          <span>正在转换为图片...</span>
        </div>
        <el-image
          v-else-if="cadPreviewUrl"
          :src="cadPreviewUrl"
          fit="contain"
          class="preview-image-full"
        />
      </div>
      <el-empty
        v-else
        description="暂无可预览内容"
        :image-size="120"
      />
    </el-dialog>

    <!-- 手动备份对话框 -->
    <el-dialog
      v-model="manualBackupDialogVisible"
      title="手动备份文档"
      width="520px"
    >
      <el-form
        label-width="100px"
        class="manual-backup-form"
      >
        <el-form-item label="文档">
          <span>{{ document?.title || '-' }}</span>
        </el-form-item>
        <el-form-item label="目标备份盘">
          <el-select
            v-model="manualBackupForm.backup_disk_id"
            class="backup-disk-select"
            placeholder="请选择备份盘"
            :loading="loadingBackupDisks"
          >
            <el-option
              v-for="disk in activeBackupDisks"
              :key="disk.id"
              :label="`${disk.name} (${disk.mount_path})`"
              :value="disk.id"
            />
          </el-select>
          <div class="form-tip">
            仅超级管理员可手动触发文档备份，可选择具体备份盘。
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="manualBackupDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="manualBackupLoading"
          @click="handleManualBackup"
        >
          立即备份
        </el-button>
      </template>
    </el-dialog>

    <!-- 重新提交对话框 -->
    <el-dialog
      v-model="resubmitDialogVisible"
      title="重新提交文档"
      width="500px"
    >
      <el-form
        :model="resubmitForm"
        label-width="80px"
      >
        <el-form-item label="说明">
          <el-input
            v-model="resubmitForm.reason"
            type="textarea"
            :rows="3"
            placeholder="请输入重新提交说明（选填）"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resubmitDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="resubmitLoading"
          @click="handleResubmit"
        >
          确认重新提交
        </el-button>
      </template>
    </el-dialog>

    <!-- 审批通过对话框 -->
    <el-dialog
      v-model="approveDialogVisible"
      title="审批通过"
      width="500px"
    >
      <el-form
        :model="approveForm"
        label-width="80px"
      >
        <el-form-item label="备注">
          <el-input
            v-model="approveForm.reason"
            type="textarea"
            :rows="3"
            placeholder="请输入审批备注（选填）"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="approveDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="success"
          :loading="approveLoading"
          @click="handleApprove"
        >
          确认通过
        </el-button>
      </template>
    </el-dialog>

    <!-- 驳回对话框 -->
    <el-dialog
      v-model="rejectDialogVisible"
      title="驳回文档"
      width="500px"
    >
      <div class="reject-dialog">
        <el-form
          ref="rejectFormRef"
          :model="rejectForm"
          label-width="80px"
          :rules="rejectRules"
        >
          <el-form-item
            label="驳回原因"
            prop="reason"
          >
            <el-input
              v-model="rejectForm.reason"
              class="reject-reason"
              type="textarea"
              :rows="3"
              placeholder="请输入驳回原因（必填）"
            />
          </el-form-item>
        </el-form>
        <el-button
          type="danger"
          :loading="rejectLoading"
          @click="handleReject"
        >
          确定
        </el-button>
      </div>
      <template #footer>
        <el-button @click="rejectDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="danger"
          :loading="rejectLoading"
          @click="handleReject"
        >
          确认驳回
        </el-button>
      </template>
    </el-dialog>

    <!-- 版本对比对话框 -->
    <el-dialog
      v-model="compareDialogVisible"
      title="版本对比"
      width="80%"
      top="5vh"
    >
      <div class="compare-header">
        <div class="compare-selectors">
          <el-select
            v-model="compareSourceId"
            placeholder="选择源版本"
            style="width: 200px"
          >
            <el-option
              v-for="v in versions"
              :key="v.id"
              :label="`v${v.version}`"
              :value="v.id"
            />
          </el-select>
          <span class="compare-arrow">&rarr;</span>
          <el-select
            v-model="compareTargetId"
            placeholder="选择目标版本"
            style="width: 200px"
          >
            <el-option
              v-for="v in versions"
              :key="v.id"
              :label="`v${v.version}`"
              :value="v.id"
            />
          </el-select>
          <el-button
            type="primary"
            :loading="comparing"
            :disabled="!compareSourceId || !compareTargetId || compareSourceId === compareTargetId"
            @click="handleCompare"
          >
            对比
          </el-button>
        </div>
      </div>

      <div
        v-if="compareResult"
        class="compare-result"
      >
        <el-alert
          :title="`共 ${compareResult.summary.total_changes} 处变更：新增 ${compareResult.summary.added} 行，删除 ${compareResult.summary.removed} 行`"
          :type="compareResult.summary.total_changes > 0 ? 'warning' : 'success'"
          :closable="false"
          show-icon
          style="margin-bottom: 16px"
        />
        <div
          v-if="compareResult.diff_lines.length > 0"
          class="diff-viewer"
        >
          <pre class="diff-content"><code><template v-for="(line, idx) in compareResult.diff_lines" :key="idx"><span :class="diffLineClass(line)">{{ line }}
</span></template></code></pre>
        </div>
        <el-empty
          v-else
          description="两个版本内容完全一致"
          :image-size="80"
        />
      </div>

      <el-empty
        v-else
        description="请选择两个版本进行对比"
        :image-size="80"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import DOMPurify from 'dompurify'
import {
  Download,
  View,
  PictureFilled,
  DocumentCopy,
  RefreshRight,
  Select,
  Close,
  WarningFilled,
  Loading
} from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import {
  getDocumentDetail,
  downloadDocument,
  getDocumentVersions,
  restoreDocumentVersion,
  compareVersions,
  getDocumentTags
} from '@/api/document'
import {
  resubmitDocument,
  approveDocument,
  rejectDocument,
  getApprovalHistory,
  type ApprovalRecord
} from '@/api/approvals'
import backupsApi, { type BackupDisk } from '@/api/backups'
import {
  getPreviewInfo,
  getPreviewContent,
  getConvertedPreview,
  type PreviewInfo
} from '@/api/preview'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

// 文档详情
const document = ref<any>(null)
const versions = ref<any[]>([])
const fieldValues = ref<any[]>([])
const approvalHistory = ref<ApprovalRecord[]>([])
const loading = ref(false)
const documentTags = ref<any[]>([])

// 预览
const previewDialogVisible = ref(false)
const previewObjectUrl = ref('')
const markdownContent = ref('')
const textContent = ref('')
const wordPreviewUrl = ref('')
const cadPreviewUrl = ref('')
const converting = ref(false)
const convertingCad = ref(false)
const previewInfo = ref<PreviewInfo | null>(null)
const manualBackupDialogVisible = ref(false)
const manualBackupLoading = ref(false)
const loadingBackupDisks = ref(false)
const backupDisks = ref<BackupDisk[]>([])
const manualBackupForm = ref({
  backup_disk_id: null as number | null
})

// 重新提交对话框
const resubmitDialogVisible = ref(false)
const resubmitForm = ref({
  reason: ''
})
const resubmitLoading = ref(false)

// 审批对话框
const approveDialogVisible = ref(false)
const approveForm = ref({
  reason: ''
})
const approveLoading = ref(false)

// 驳回对话框
const rejectDialogVisible = ref(false)
const rejectFormRef = ref<FormInstance>()
const rejectForm = ref({
  reason: ''
})
const rejectLoading = ref(false)
const rejectRules: FormRules = {
  reason: [{ required: true, message: '请输入驳回原因', trigger: 'blur' }]
}

// 预览URL
const previewUrl = computed(() => {
  return previewObjectUrl.value || wordPreviewUrl.value || cadPreviewUrl.value
})

type PreviewDisplayKind = 'pdf' | 'image' | 'markdown' | 'text' | 'word' | 'cad'

// Markdown渲染 - 允许的安全标签和属性
const MARKDOWN_ALLOWED_TAGS = [
  'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  'p', 'br', 'hr',
  'ul', 'ol', 'li',
  'strong', 'em', 'del', 's',
  'code', 'pre',
  'blockquote',
  'a', 'img',
  'table', 'thead', 'tbody', 'tr', 'th', 'td',
  'span', 'div'
]
const MARKDOWN_ALLOWED_ATTR = ['href', 'src', 'alt', 'title', 'class', 'target', 'rel']

const renderedMarkdown = computed(() => {
  if (!markdownContent.value) return ''
  // 简单的Markdown渲染（生产环境应使用marked等库）
  const rawHtml = markdownContent.value
    .replace(/^### (.*$)/gim, '<h3>$1</h3>')
    .replace(/^## (.*$)/gim, '<h2>$1</h2>')
    .replace(/^# (.*$)/gim, '<h1>$1</h1>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/`(.*?)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br>')
  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: MARKDOWN_ALLOWED_TAGS,
    ALLOWED_ATTR: MARKDOWN_ALLOWED_ATTR
  })
})

// 是否可以预览文件
const canPreviewFile = computed(() => {
  return authStore.isLoggedIn && !!document.value
})

const normalizeFileType = (fileType?: string) => {
  if (!fileType) return ''
  const normalized = fileType.toLowerCase()
  if (normalized.includes('/')) {
    return normalized.split('/')[1]
  }
  return normalized.replace(/^\./, '')
}

const isPdf = (fileType?: string) => {
  return normalizeFileType(fileType) === 'pdf'
}

// 判断是否是Markdown
const isMarkdown = (fileType?: string) => {
  const mdTypes = ['markdown', 'x-markdown', 'md']
  const normalized = normalizeFileType(fileType)
  return mdTypes.includes(normalized) || fileType?.endsWith('.md')
}

// 判断是否是Word文档
const isWord = (fileType?: string) => {
  const wordTypes = ['msword', 'vnd.openxmlformats-officedocument.wordprocessingml.document', 'vnd.ms-word', 'doc', 'docx']
  const normalized = normalizeFileType(fileType)
  return wordTypes.includes(normalized) || wordTypes.some(t => fileType?.includes(t))
}

// 判断是否是CAD文件
const isCad = (fileName?: string) => {
  if (!fileName) return false
  const cadExtensions = ['.dwg', '.dxf', '.dxfx']
  return cadExtensions.some(ext => fileName.toLowerCase().endsWith(ext))
}

const resolveDirectPreviewType = (fileType?: string, fileName?: string): PreviewDisplayKind | null => {
  if (isPdf(fileType)) return 'pdf'
  if (isImage(fileType)) return 'image'
  if (isMarkdown(fileType) || isMarkdown(fileName)) return 'markdown'
  // 纯文本类型
  if (fileType?.startsWith('text/') || fileType === 'application/json' || fileType === 'application/xml') return 'text'
  const textExts = ['.txt', '.csv', '.json', '.xml', '.log', '.yaml', '.yml', '.toml', '.ini', '.cfg']
  if (fileName && textExts.some(ext => fileName.toLowerCase().endsWith(ext))) return 'text'
  return null
}

// 预览类型
const previewType = computed<PreviewDisplayKind | null>(() => {
  if (!document.value || !previewInfo.value?.can_preview) return null
  if (previewInfo.value.preview_type === 'word') return 'word'
  if (previewInfo.value.preview_type === 'cad') return 'cad'
  if (previewInfo.value.preview_type === 'direct') {
    return resolveDirectPreviewType(
      previewInfo.value.file_type || document.value.file_type,
      previewInfo.value.file_name || document.value.file_name
    )
  }
  return null
})

// 是否可以预览（文件类型支持）
const canPreview = computed(() => {
  return !!document.value && !!previewInfo.value?.can_preview && previewType.value !== null
})

// 是否可以审批
const canApprove = computed(() => {
  return !!document.value?.can_approve
})

// 是否可以重新提交（文档创建者）
const canResubmit = computed(() => {
  if (!authStore.isLoggedIn || !document.value) return false
  return document.value.created_by === authStore.user?.id
})
const canManualBackup = computed(() => {
  return !!document.value && authStore.isSuperAdminOrHigher()
})
const activeBackupDisks = computed(() => {
  return backupDisks.value.filter((disk) => disk.is_active)
})

// 获取最新的驳回原因
const latestRejectReason = computed(() => {
  const rejectRecord = approvalHistory.value.find(r => r.action === 'reject')
  return rejectRecord?.reason || ''
})

// 判断是否是图片
const isImage = (fileType?: string) => {
  if (!fileType) return false
  const imageTypes = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']
  return imageTypes.includes(normalizeFileType(fileType))
}

// 获取时间线类型
const getTimelineType = (action: string) => {
  const types: Record<string, string> = {
    submit: 'primary',
    approve: 'success',
    reject: 'danger',
    resubmit: 'warning'
  }
  return types[action] || 'info'
}

// 获取操作标签类型
const getActionTagType = (action: string) => {
  const types: Record<string, 'primary' | 'success' | 'danger' | 'warning' | 'info'> = {
    submit: 'primary',
    approve: 'success',
    reject: 'danger',
    resubmit: 'warning'
  }
  return types[action] || 'info'
}

// 获取操作文本
const getActionText = (action: string) => {
  const texts: Record<string, string> = {
    submit: '提交审批',
    approve: '审批通过',
    reject: '驳回',
    resubmit: '重新提交'
  }
  return texts[action] || action
}

const revokeObjectUrl = (url: string) => {
  if (url) {
    window.URL.revokeObjectURL(url)
  }
}

const clearPreviewAssets = () => {
  revokeObjectUrl(previewObjectUrl.value)
  revokeObjectUrl(wordPreviewUrl.value)
  revokeObjectUrl(cadPreviewUrl.value)
  previewObjectUrl.value = ''
  wordPreviewUrl.value = ''
  cadPreviewUrl.value = ''
  markdownContent.value = ''
  textContent.value = ''
  previewDialogVisible.value = false
  converting.value = false
  convertingCad.value = false
}

const parsePreviewErrorPayload = async (payload: unknown): Promise<string | null> => {
  if (payload instanceof Blob) {
    const text = await payload.text()
    if (!text) return null
    try {
      const parsed = JSON.parse(text)
      return parsed?.error?.message || parsed?.message || parsed?.detail || text
    } catch {
      return text
    }
  }

  if (payload && typeof payload === 'object') {
    const parsed = payload as Record<string, any>
    return parsed?.error?.message || parsed?.message || parsed?.detail || null
  }

  if (typeof payload === 'string' && payload.trim()) {
    return payload
  }

  return null
}

const extractPreviewErrorMessage = async (error: unknown, fallback: string) => {
  const parsedMessage = await parsePreviewErrorPayload((error as any)?.response?.data)
  if (parsedMessage) {
    return parsedMessage
  }

  const message = (error as any)?.message
  if (typeof message === 'string' && message && !/status code \d+/i.test(message)) {
    return message
  }

  return fallback
}

const loadPreviewInfo = async (documentId: number) => {
  try {
    previewInfo.value = await getPreviewInfo(documentId)
    return previewInfo.value
  } catch (error) {
    previewInfo.value = null
    console.error('加载预览信息失败:', error)
    return null
  }
}

const ensurePreviewInfo = async () => {
  if (!document.value) return null
  if (previewInfo.value?.document_id === document.value.id) {
    return previewInfo.value
  }
  return loadPreviewInfo(document.value.id)
}

const loadBackupDiskOptions = async () => {
  if (!canManualBackup.value) {
    backupDisks.value = []
    return []
  }

  loadingBackupDisks.value = true
  try {
    const data = await backupsApi.listDisks()
    backupDisks.value = data.items || []
    return backupDisks.value
  } catch (error) {
    console.error('加载备份盘列表失败:', error)
    ElMessage.error('加载备份盘列表失败')
    backupDisks.value = []
    return []
  } finally {
    loadingBackupDisks.value = false
  }
}

/**
 * 加载文档详情
 */
const loadDocumentDetail = async (id: number) => {
  loading.value = true
  try {
    const data = await getDocumentDetail(id) as any
    document.value = data
    fieldValues.value = data.field_values || []
    await loadPreviewInfo(id)
  } catch (error) {
    document.value = null
    fieldValues.value = []
    previewInfo.value = null
    console.error('加载文档详情失败:', error)
    ElMessage.error('加载文档详情失败')
  } finally {
    loading.value = false
  }
}

/**
 * 加载版本历史
 */
const loadVersions = async (id: number) => {
  try {
    const data = await getDocumentVersions(id) as any
    versions.value = data.items || []
  } catch (error) {
    versions.value = []
    console.error('加载版本历史失败:', error)
  }
}

/**
 * 加载文档标签
 */
const loadDocumentTags = async (id: number) => {
  try {
    const data = await getDocumentTags(id) as any
    documentTags.value = data || []
  } catch {
    documentTags.value = []
  }
}

/**
 * 复制云盘链接
 */
const copyCloudUrl = () => {
  if (document.value?.cloud_url) {
    navigator.clipboard.writeText(document.value.cloud_url)
    ElMessage.success('链接已复制')
  }
}

/**
 * 加载审批历史
 */
const loadApprovalHistory = async (id: number) => {
  try {
    approvalHistory.value = await getApprovalHistory(id)
  } catch (error) {
    approvalHistory.value = []
    console.error('加载审批历史失败:', error)
  }
}

const loadPageData = async () => {
  const id = Number(route.params.id)
  if (!Number.isFinite(id) || id <= 0) {
    return
  }

  clearPreviewAssets()
  previewInfo.value = null
  document.value = null
  fieldValues.value = []
  versions.value = []
  approvalHistory.value = []

  await loadDocumentDetail(id)
  await Promise.all([
    loadVersions(id),
    loadApprovalHistory(id),
    loadDocumentTags(id)
  ])
}

/**
 * 下载文档
 */
const handleDownload = async () => {
  try {
    const blob = await downloadDocument(document.value.id) as Blob

    const url = window.URL.createObjectURL(blob)
    const link = window.document.createElement('a')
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
const handlePreview = async () => {
  const info = await ensurePreviewInfo()
  if (!info || !canPreview.value) {
    ElMessage.warning('此文件类型不支持在线预览')
    return
  }

  clearPreviewAssets()

  // 根据预览类型选择不同的处理方式
  switch (previewType.value) {
    case 'markdown':
      try {
        const blob = await getPreviewContent(document.value.id) as Blob
        const text = await blob.text()
        markdownContent.value = text
        document.value.view_count = (document.value.view_count || 0) + 1
        previewDialogVisible.value = true
      } catch (error) {
        console.error('加载Markdown失败:', error)
        ElMessage.error(await extractPreviewErrorMessage(error, '加载Markdown失败'))
      }
      break

    case 'text':
      try {
        const blob = await getPreviewContent(document.value.id) as Blob
        const text = await blob.text()
        textContent.value = text
        document.value.view_count = (document.value.view_count || 0) + 1
        previewDialogVisible.value = true
      } catch (error) {
        console.error('加载文本内容失败:', error)
        ElMessage.error(await extractPreviewErrorMessage(error, '加载文本内容失败'))
      }
      break

    case 'word':
      // Word需要先提示用户
      previewDialogVisible.value = true
      break

    case 'cad':
      // CAD需要先提示用户
      previewDialogVisible.value = true
      break

    default:
      try {
        const blob = await getPreviewContent(document.value.id) as Blob
        previewObjectUrl.value = window.URL.createObjectURL(blob)
        document.value.view_count = (document.value.view_count || 0) + 1
        previewDialogVisible.value = true
      } catch (error) {
        console.error('预览加载失败:', error)
        ElMessage.error(await extractPreviewErrorMessage(error, '预览加载失败'))
      }
  }
}

/**
 * 处理Word文档预览（转换）
 */
const handleWordPreview = async () => {
  if (!document.value) return

  converting.value = true
  try {
    const blob = await getConvertedPreview(document.value.id) as Blob
    revokeObjectUrl(wordPreviewUrl.value)
    wordPreviewUrl.value = window.URL.createObjectURL(blob)
    document.value.view_count = (document.value.view_count || 0) + 1
    ElMessage.success('Word文档已转换为PDF')
  } catch (error) {
    console.error('Word转换失败:', error)
    ElMessage.error(await extractPreviewErrorMessage(error, 'Word转换失败，请确保已安装LibreOffice'))
  } finally {
    converting.value = false
  }
}

/**
 * 处理CAD文件预览（转换）
 */
const handleCadPreview = async () => {
  if (!document.value) return

  convertingCad.value = true
  try {
    const blob = await getConvertedPreview(document.value.id) as Blob
    revokeObjectUrl(cadPreviewUrl.value)
    cadPreviewUrl.value = window.URL.createObjectURL(blob)
    document.value.view_count = (document.value.view_count || 0) + 1
    ElMessage.success('CAD文件已转换为图片')
  } catch (error) {
    console.error('CAD转换失败:', error)
    ElMessage.error(await extractPreviewErrorMessage(error, 'CAD转换失败，请确保已安装相关工具'))
  } finally {
    convertingCad.value = false
  }
}

const showManualBackupDialog = async () => {
  if (!document.value) return

  const disks = await loadBackupDiskOptions()
  const activeDisks = disks.filter((disk) => disk.is_active)
  if (activeDisks.length === 0) {
    ElMessage.warning('当前没有可用的备份盘')
    return
  }

  manualBackupForm.value.backup_disk_id =
    activeDisks.find((disk) => disk.is_default)?.id || activeDisks[0]?.id || null
  manualBackupDialogVisible.value = true
}

const handleManualBackup = async () => {
  if (!document.value) return
  if (!manualBackupForm.value.backup_disk_id) {
    ElMessage.warning('请选择备份盘')
    return
  }

  manualBackupLoading.value = true
  try {
    await backupsApi.backupDocument(document.value.id, manualBackupForm.value.backup_disk_id)
    ElMessage.success('文档备份成功')
    manualBackupDialogVisible.value = false
    await loadPageData()
  } catch (error) {
    console.error('手动备份失败:', error)
    ElMessage.error(await extractPreviewErrorMessage(error, '手动备份失败'))
  } finally {
    manualBackupLoading.value = false
  }
}

const goToBackupHistory = () => {
  if (!document.value) return
  router.push({
    name: 'BackupCenter',
    query: {
      document_id: String(document.value.id)
    }
  })
}

/**
 * 显示重新提交对话框
 */
const showResubmitDialog = () => {
  resubmitForm.value.reason = ''
  resubmitDialogVisible.value = true
}

/**
 * 处理重新提交
 */
const handleResubmit = async () => {
  resubmitLoading.value = true
  try {
    await resubmitDocument(document.value.id, {
      reason: resubmitForm.value.reason || undefined
    })
    ElMessage.success('文档已重新提交')
    resubmitDialogVisible.value = false
    await loadPageData()
  } catch (error) {
    console.error('重新提交失败:', error)
    ElMessage.error('重新提交失败')
  } finally {
    resubmitLoading.value = false
  }
}

/**
 * 显示审批通过对话框
 */
const showApproveDialog = () => {
  approveForm.value.reason = ''
  approveDialogVisible.value = true
}

/**
 * 处理审批通过
 */
const handleApprove = async () => {
  approveLoading.value = true
  try {
    await approveDocument(document.value.id, {
      reason: approveForm.value.reason || undefined
    })
    ElMessage.success('文档审批通过')
    approveDialogVisible.value = false
    await loadPageData()
  } catch (error) {
    console.error('审批失败:', error)
    ElMessage.error('审批失败')
  } finally {
    approveLoading.value = false
  }
}

/**
 * 显示驳回对话框
 */
const showRejectDialog = () => {
  rejectForm.value.reason = ''
  rejectDialogVisible.value = true
}

/**
 * 处理驳回
 */
const handleReject = async () => {
  if (!rejectFormRef.value) return

  await rejectFormRef.value.validate(async (valid) => {
    if (!valid) return

    rejectLoading.value = true
    try {
      await rejectDocument(document.value.id, {
        reason: rejectForm.value.reason
      })
      ElMessage.success('文档已驳回')
      rejectDialogVisible.value = false
      await loadPageData()
    } catch (error) {
      console.error('驳回失败:', error)
      ElMessage.error('驳回失败')
    } finally {
      rejectLoading.value = false
    }
  })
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

/**
 * 版本对比
 */
const compareDialogVisible = ref(false)
const compareSourceId = ref<number | null>(null)
const compareTargetId = ref<number | null>(null)
const comparing = ref(false)
const compareResult = ref<any>(null)

const showVersionCompare = () => {
  if (versions.value.length >= 2) {
    compareSourceId.value = versions.value[versions.value.length - 1].id
    compareTargetId.value = versions.value[0].id
  }
  compareResult.value = null
  compareDialogVisible.value = true
}

const diffLineClass = (line: string) => {
  if (line.startsWith('+++') || line.startsWith('---')) return 'diff-info'
  if (line.startsWith('+')) return 'diff-add'
  if (line.startsWith('-')) return 'diff-remove'
  if (line.startsWith('@@')) return 'diff-hunk'
  return 'diff-context'
}

const handleCompare = async () => {
  if (!compareSourceId.value || !compareTargetId.value) return
  comparing.value = true
  try {
    const docId = Number(route.params.id)
    compareResult.value = await compareVersions(docId, compareSourceId.value, compareTargetId.value) as any
  } catch (error: any) {
    const msg = error?.response?.data?.detail || '版本对比失败'
    ElMessage.error(msg)
  } finally {
    comparing.value = false
  }
}

/**
 * 恢复文档版本
 */
const handleRestoreVersion = async (version: any) => {
  try {
    await ElMessageBox.confirm(
      `确定要恢复到版本 v${version.version} 吗？系统将创建一个新版本记录。`,
      '恢复版本确认',
      { confirmButtonText: '确认恢复', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    const docId = Number(route.params.id)
    await restoreDocumentVersion(docId, version.id)
    ElMessage.success('版本恢复成功')
    await loadPageData()
  } catch (error) {
    console.error('版本恢复失败:', error)
    ElMessage.error('版本恢复失败')
  }
}

watch(
  () => route.params.id,
  () => {
    void loadPageData()
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  clearPreviewAssets()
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
.template-card,
.approval-history-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.description-section h3,
.field-values-section h3,
.reject-reason-section h3 {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.description-section p {
  color: #606266;
  line-height: 1.6;
}

.reject-reason-section {
  margin-top: 16px;
}

.action-section {
  display: flex;
  gap: 12px;
  justify-content: center;
  flex-wrap: wrap;
}

.manual-backup-form {
  padding-top: 8px;
}

.backup-disk-select {
  width: 100%;
}

.history-item,
.version-item {
  padding: 12px;
}

.history-header,
.version-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.history-reason {
  color: #606266;
  margin: 8px 0;
  font-size: 14px;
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

.dialog-preview-container {
  min-height: calc(100vh - 160px);
}

.text-preview {
  background-color: #f5f7fa;
  border-radius: 4px;
  padding: 16px;
  max-height: 500px;
  overflow: auto;
}

.text-content {
  margin: 0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  color: #303133;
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

.template-info {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #606266;
}

/* Markdown预览样式 */
.markdown-preview {
  min-height: 400px;
  padding: 20px;
  background-color: #fafafa;
  border-radius: 8px;
  overflow: auto;
}

.dialog-markdown-preview {
  max-height: calc(100vh - 160px);
}

.markdown-content {
  font-size: 14px;
  line-height: 1.8;
  color: #333;
}

.markdown-content :deep(h1),
.markdown-content :deep(h2),
.markdown-content :deep(h3) {
  margin: 16px 0 8px;
  color: #333;
}

.markdown-content :deep(code) {
  background-color: #f5f5f5;
  padding: 2px 6px;
  border-radius: 4px;
  font-family: monospace;
}

/* 转换预览样式 */
.convert-preview {
  min-height: 400px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.converting {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  color: #409EFF;
  font-size: 16px;
}

.converting .el-icon {
  font-size: 32px;
}

/* 版本对比 */
.compare-header {
  margin-bottom: 16px;
}

.compare-selectors {
  display: flex;
  align-items: center;
  gap: 12px;
}

.compare-arrow {
  font-size: 20px;
  color: #909399;
  font-weight: bold;
}

.compare-result {
  max-height: 60vh;
  overflow-y: auto;
}

.diff-viewer {
  background-color: #f5f5f5;
  border-radius: 4px;
  border: 1px solid #e4e7ed;
  overflow-x: auto;
}

.diff-content {
  margin: 0;
  padding: 12px;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre;
}

.diff-content code {
  font-family: inherit;
}

.diff-add {
  background-color: #e6ffec;
  color: #22863a;
}

.diff-remove {
  background-color: #ffebe9;
  color: #cb2431;
}

.diff-info {
  color: #032f62;
  font-weight: bold;
}

.diff-hunk {
  color: #6f42c1;
  font-weight: bold;
}

.diff-context {
  color: #24292e;
}

/* 响应式 */
@media (max-width: 768px) {
  .document-detail-page .el-col-16,
  .document-detail-page .el-col-8 {
    max-width: 100%;
    flex: 0 0 100%;
  }

  .action-section {
    flex-direction: column;
  }

  .preview-frame,
  .preview-image {
    height: 300px;
    max-height: 300px;
  }
}
</style>
