<template>
  <div class="my-team-page">
    <el-row :gutter="16">
      <!-- 左侧：项目文件夹树 -->
      <el-col :span="6">
        <el-card shadow="never" class="tree-card">
          <template #header>
            <span>我的团队</span>
          </template>
          <div v-if="loadingProjects" style="text-align: center; padding: 20px">
            <el-icon class="is-loading"><Loading /></el-icon>
          </div>
          <div v-else-if="projects.length === 0" class="empty-team">
            <el-empty description="暂无团队项目" :image-size="60">
              <el-button type="primary" size="small" @click="$router.push('/documents/join-project')">
                加入项目
              </el-button>
            </el-empty>
          </div>
          <el-tree
            v-else
            ref="treeRef"
            :data="treeData"
            :props="{ label: 'label', children: 'children' }"
            node-key="key"
            highlight-current
            default-expand-all
            :expand-on-click-node="false"
            @node-click="handleNodeClick"
          >
            <template #default="{ node, data }">
              <span class="tree-node">
                <el-icon v-if="data.type === 'project'" style="color: #409EFF"><FolderOpened /></el-icon>
                <el-icon v-else-if="data.type === 'folder'" style="color: #E6A23C"><Folder /></el-icon>
                <span style="margin-left: 4px">{{ node.label }}</span>
                <el-tag
                  v-if="data.type === 'project'"
                  size="small"
                  type="info"
                  style="margin-left: 6px"
                >
                  {{ data.docCount }} 文档
                </el-tag>
              </span>
            </template>
          </el-tree>
        </el-card>
      </el-col>

      <!-- 右侧：文档列表 -->
      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <div class="list-header">
              <span>{{ currentTitle }}</span>
              <div class="header-actions">
                <el-input
                  v-model="keyword"
                  placeholder="搜索文档..."
                  clearable
                  style="width: 200px"
                  @clear="loadDocuments"
                  @keyup.enter="loadDocuments"
                >
                  <template #prefix><el-icon><Search /></el-icon></template>
                </el-input>
                <el-button type="primary" @click="handleUpload">
                  <el-icon><Upload /></el-icon>
                  上传文档
                </el-button>
              </div>
            </div>
          </template>

          <!-- 面包屑路径 -->
          <el-breadcrumb v-if="breadcrumbs.length > 0" separator="/" style="margin-bottom: 16px">
            <el-breadcrumb-item
              v-for="crumb in breadcrumbs"
              :key="crumb.key"
              @click="navigateTo(crumb)"
            >
              <span style="cursor: pointer">{{ crumb.label }}</span>
            </el-breadcrumb-item>
          </el-breadcrumb>

          <div v-loading="loadingDocs">
            <el-table
              v-if="documents.length > 0"
              :data="documents"
              stripe
              @row-click="handleRowClick"
              style="cursor: pointer"
            >
              <el-table-column prop="title" label="文档名称" min-width="250">
                <template #default="{ row }">
                  <div style="display: flex; align-items: center; gap: 8px">
                    <el-icon :color="getFileColor(row.file_name)">
                      <Document />
                    </el-icon>
                    <span>{{ row.title }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="file_name" label="文件" width="180" show-overflow-tooltip />
              <el-table-column prop="status" label="状态" width="100" align="center">
                <template #default="{ row }">
                  <el-tag :type="statusTagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="uploader_name" label="上传者" width="100" />
              <el-table-column label="大小" width="100" align="center">
                <template #default="{ row }">{{ formatSize(row.file_size) }}</template>
              </el-table-column>
              <el-table-column label="上传时间" width="170" align="center">
                <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
              </el-table-column>
            </el-table>
            <el-empty v-else description="此文件夹暂无文档" :image-size="80" />
          </div>

          <div v-if="total > pageSize" style="margin-top: 16px; text-align: center">
            <el-pagination
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total="total"
              layout="total, prev, pager, next"
              @current-change="loadDocuments"
            />
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Folder, FolderOpened, Document, Upload, Search, Loading
} from '@element-plus/icons-vue'
import { getDocumentList } from '@/api/document'
import projectsApi from '@/api/projects'
import foldersApi, { type FolderTreeNode } from '@/api/folders'

const route = useRoute()
const router = useRouter()

// Projects & folders
const projects = ref<any[]>([])
const folderMap = ref<Record<number, any[]>>({})
const loadingProjects = ref(false)
const treeRef = ref()

// Documents
const documents = ref<any[]>([])
const loadingDocs = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = 20
const keyword = ref('')

// Current selection
const selectedProjectId = ref<number | null>(null)
const selectedFolderId = ref<number | null>(null)
const breadcrumbs = ref<{ key: string; label: string; projectId?: number; folderId?: number | null }[]>([])

const currentTitle = computed(() => {
  if (breadcrumbs.value.length === 0) return '选择左侧项目查看文档'
  return breadcrumbs.value[breadcrumbs.value.length - 1]?.label || '文档列表'
})

// Build tree data from projects + folders
const treeData = computed(() => {
  return projects.value.map((p) => ({
    key: `project-${p.id}`,
    label: p.name || p.project_name,
    type: 'project',
    projectId: p.id,
    docCount: p.document_count ?? 0,
    children: buildFolderNodes(folderMap.value[p.id] || [], p.id),
  }))
})

function buildFolderNodes(folders: any[], projectId: number): any[] {
  return folders.map((f) => ({
    key: `folder-${f.id}`,
    label: f.name,
    type: 'folder',
    folderId: f.id,
    projectId,
    children: buildFolderNodes(f.children || f.sub_folders || [], projectId),
  }))
}

// Load projects the user is a member of
async function loadProjects() {
  loadingProjects.value = true
  try {
    const res = await projectsApi.list({ page: 1, page_size: 100 })
    const items = (res as any)?.items || (res as any)?.data?.items || []
    projects.value = items.filter((p: any) => p.is_member)

    // Load folders for each project in parallel
    await Promise.all(
      projects.value.map(async (p) => {
        try {
          const res = await foldersApi.getFolderTree(p.id)
          folderMap.value[p.id] = (res as any)?.items || (res as any)?.data?.items || Array.isArray(res) ? res : []
        } catch {
          folderMap.value[p.id] = []
        }
      })
    )

    // Auto-select first project or current team from layout
    if (projects.value.length > 0 && !selectedProjectId.value) {
      const savedTeamId = localStorage.getItem('current_team_id')
      const savedProject = savedTeamId
        ? projects.value.find((p: any) => p.id === Number(savedTeamId))
        : null
      const target = savedProject || projects.value[0]
      selectProject(target.id, target.name || target.project_name)
    }
  } catch (e) {
    console.error('加载项目失败', e)
  } finally {
    loadingProjects.value = false
  }
}

function selectProject(projectId: number, projectName: string) {
  selectedProjectId.value = projectId
  selectedFolderId.value = null
  breadcrumbs.value = [{ key: `project-${projectId}`, label: projectName, projectId, folderId: null }]
  currentPage.value = 1
  loadDocuments()
}

function selectFolder(projectId: number, folderId: number, folderName: string) {
  selectedProjectId.value = projectId
  selectedFolderId.value = folderId
  currentPage.value = 1

  // Rebuild breadcrumbs by finding the folder path in tree
  breadcrumbs.value = [{ key: `project-${projectId}`, label: getProjectName(projectId), projectId, folderId: null }]
  appendFolderBreadcrumb(folderId, projectId, folderMap.value[projectId] || [])
  loadDocuments()
}

function appendFolderBreadcrumb(folderId: number, projectId: number, folders: any[]) {
  for (const f of folders) {
    if (f.id === folderId) {
      breadcrumbs.value.push({ key: `folder-${f.id}`, label: f.name, projectId, folderId: f.id })
      return true
    }
    const children = f.children || f.sub_folders || []
    if (children.length > 0 && appendFolderBreadcrumb(folderId, projectId, children)) {
      // Insert parent before child
      const idx = breadcrumbs.value.length - 1
      breadcrumbs.value.splice(idx, 0, { key: `folder-${f.id}`, label: f.name, projectId, folderId: f.id })
      return true
    }
  }
  return false
}

function getProjectName(projectId: number): string {
  return projects.value.find((p) => p.id === projectId)?.name || ''
}

function handleNodeClick(data: any) {
  if (data.type === 'project') {
    selectProject(data.projectId, data.label)
  } else if (data.type === 'folder') {
    selectFolder(data.projectId, data.folderId, data.label)
  }
}

function navigateTo(crumb: any) {
  if (crumb.folderId) {
    selectedFolderId.value = crumb.folderId
    selectedProjectId.value = crumb.projectId
    breadcrumbs.value = breadcrumbs.value.slice(0, breadcrumbs.value.indexOf(crumb) + 1)
  } else {
    selectedFolderId.value = null
    selectedProjectId.value = crumb.projectId
    breadcrumbs.value = [crumb]
  }
  currentPage.value = 1
  loadDocuments()
}

async function loadDocuments() {
  if (!selectedProjectId.value) return
  loadingDocs.value = true
  try {
    const params: any = {
      project_id: selectedProjectId.value,
      page: currentPage.value,
      page_size: pageSize,
    }
    if (selectedFolderId.value) params.folder_id = selectedFolderId.value
    if (keyword.value) params.keyword = keyword.value

    const res = await getDocumentList(params) as any
    documents.value = res?.items || []
    total.value = res?.total || 0
  } catch {
    documents.value = []
    total.value = 0
  } finally {
    loadingDocs.value = false
  }
}

function handleRowClick(row: any) {
  router.push(`/documents/${row.id}`)
}

function handleUpload() {
  router.push('/documents/upload')
}

// Helpers
function statusTagType(s: string) {
  const map: Record<string, string> = { approved: 'success', pending_approval: 'warning', rejected: 'danger', draft: 'info' }
  return map[s] || 'info'
}
function statusLabel(s: string) {
  const map: Record<string, string> = { approved: '已审批', pending_approval: '待审批', rejected: '已驳回', draft: '草稿' }
  return map[s] || s
}
function formatSize(bytes?: number) {
  if (!bytes) return '-'
  const u = ['B', 'KB', 'MB', 'GB']
  let s = bytes, i = 0
  while (s >= 1024 && i < u.length - 1) { s /= 1024; i++ }
  return `${s.toFixed(1)} ${u[i]}`
}
function formatDate(d?: string) {
  if (!d) return '-'
  return new Date(d).toLocaleString('zh-CN')
}
function getFileColor(fileName?: string) {
  if (!fileName) return '#909399'
  const ext = fileName.split('.').pop()?.toLowerCase() || ''
  if (['pdf'].includes(ext)) return '#F56C6C'
  if (['doc', 'docx'].includes(ext)) return '#409EFF'
  if (['xls', 'xlsx'].includes(ext)) return '#67C23A'
  if (['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp'].includes(ext)) return '#E6A23C'
  if (['zip', 'rar', '7z'].includes(ext)) return '#9C27B0'
  return '#909399'
}

onMounted(() => { loadProjects() })
</script>

<style scoped>
.my-team-page { padding: 16px; height: calc(100vh - 120px); }
.el-row, .el-col { height: 100%; }
.tree-card { height: 100%; overflow-y: auto; }
.tree-card :deep(.el-card__body) { padding: 8px; }
.tree-node { display: flex; align-items: center; font-size: 14px; }
.list-header { display: flex; justify-content: space-between; align-items: center; }
.header-actions { display: flex; gap: 8px; align-items: center; }
.empty-team { padding: 20px 0; }

@media (max-width: 768px) {
  .el-col-6, .el-col-18 { max-width: 100%; flex: 0 0 100%; margin-bottom: 16px; }
  .my-team-page { height: auto; }
}
</style>
