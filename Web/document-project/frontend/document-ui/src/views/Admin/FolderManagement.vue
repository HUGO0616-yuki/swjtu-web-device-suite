<template>
  <div class="folder-management">
    <el-card class="main-card">
      <template #header>
        <div class="card-header">
          <span>文件夹管理</span>
          <div class="toolbar">
            <el-select
              v-model="selectedProjectId"
              placeholder="选择项目"
              class="project-select"
              @change="handleProjectChange"
            >
              <el-option
                v-for="project in projects"
                :key="project.id"
                :label="project.name"
                :value="project.id"
              />
            </el-select>
            <el-input
              v-model="searchKeyword"
              placeholder="搜索文件夹"
              class="search-input"
              clearable
              :prefix-icon="Search"
            />
            <el-button
              type="primary"
              :disabled="!selectedProjectId"
              @click="showCreateDialog(null)"
            >
              <el-icon><Plus /></el-icon>
              创建根文件夹
            </el-button>
            <span class="toolbar-tip">清空搜索后可拖拽调整层级和排序</span>
          </div>
        </div>
      </template>

      <!-- 文件夹树 -->
      <div
        v-if="dragFeedbackMessage"
        class="drag-feedback"
        :class="{ 'is-dragging': isDraggingFolder, 'is-success': !isDraggingFolder }"
      >
        <span class="drag-feedback-message">{{ dragFeedbackMessage }}</span>
        <span
          v-if="dragFeedbackPath"
          class="drag-feedback-path"
        >
          {{ dragFeedbackPath }}
        </span>
      </div>

      <div
        v-loading="loading"
        class="tree-container"
      >
        <el-empty
          v-if="!selectedProjectId"
          description="请先选择一个项目"
        />
        <el-empty
          v-else-if="!folderTreeData.length && !loading"
          description="暂无文件夹数据"
        />
        <el-tree
          v-else
          :data="filteredTreeData"
          :props="defaultProps"
          node-key="id"
          :draggable="!searchKeyword"
          :allow-drop="allowFolderDrop"
          :expand-on-click-node="false"
          :default-expanded-keys="expandedKeys"
          highlight-current
          @node-drag-start="handleNodeDragStart"
          @node-drag-end="handleNodeDragEnd"
          @node-drop="handleNodeDrop"
          @node-expand="handleNodeExpand"
        >
          <template #default="{ data }">
            <div
              class="custom-tree-node"
              :class="{ 'is-recently-moved': isRecentlyMovedFolder(data.id) }"
            >
              <div class="node-left">
                <el-icon class="folder-icon">
                  <FolderIcon />
                </el-icon>
                <span class="node-name">{{ data.name }}</span>
                <el-tag
                  size="small"
                  type="info"
                  class="count-tag"
                >
                  {{ data.current_total_count }}/{{ data.cap_count }}
                </el-tag>
                <el-tag
                  v-if="data.current_approved_count > 0"
                  size="small"
                  type="success"
                  class="approved-tag"
                >
                  已审{{ data.current_approved_count }}
                </el-tag>
              </div>
              <div
                class="node-actions"
                @click.stop
              >
                <el-button
                  type="primary"
                  size="small"
                  :icon="Plus"
                  circle
                  title="添加子文件夹"
                  @click="showCreateDialog(data)"
                />
                <el-button
                  type="warning"
                  size="small"
                  :icon="Edit"
                  circle
                  title="编辑"
                  @click="showEditDialog(data)"
                />
                <el-button
                  type="danger"
                  size="small"
                  :icon="Delete"
                  circle
                  title="删除"
                  @click="handleDelete(data)"
                />
              </div>
            </div>
          </template>
        </el-tree>
      </div>
    </el-card>

    <!-- 创建/编辑文件夹对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogType === 'create' ? '创建文件夹' : '编辑文件夹'"
      width="500px"
      @closed="resetForm"
    >
      <el-form
        :model="formData"
        label-width="100px"
      >
        <el-form-item
          label="文件夹名称"
          required
        >
          <el-input
            v-model="formData.name"
            placeholder="请输入文件夹名称"
          />
        </el-form-item>
        <el-form-item label="父文件夹">
          <el-select
            v-model="formData.parent_id"
            placeholder="选择父文件夹"
            style="width: 100%"
          >
            <el-option
              v-for="option in parentNodeOptions"
              :key="option.id ?? 'root'"
              :label="option.name"
              :value="option.id"
              :disabled="option.disabled"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="排序值">
          <el-input-number
            v-model="formData.sort_order"
            :min="0"
            :max="99999"
          />
        </el-form-item>
        <el-form-item label="目标数量">
          <el-input-number
            v-model="formData.target_count"
            :min="0"
            :max="99999"
          />
        </el-form-item>
        <el-form-item label="容量上限">
          <el-input-number
            v-model="formData.cap_count"
            :min="1"
            :max="99999"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          @click="handleSubmit"
        >
          {{ dialogType === 'create' ? '创建' : '保存' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, Edit, Delete, Folder as FolderIcon } from '@element-plus/icons-vue'
import { foldersApi } from '@/api/folders'
import { projectsApi } from '@/api/projects'

// 文件夹树节点接口（匹配后端返回格式）
interface FolderTreeNode {
  id: number
  project_id: number
  parent_id: number | null
  name: string
  path_key: string
  target_count: number
  cap_count: number
  current_total_count: number
  current_approved_count: number
  status: string
  sort_order: number
  created_by: number
  created_at: string
  updated_at: string
  children?: FolderTreeNode[]
}

interface Project {
  id: number
  name: string
}

// 响应式数据
const loading = ref(false)
const submitting = ref(false)
const projects = ref<Project[]>([])
const selectedProjectId = ref<number | null>(null)
const folderTreeData = ref<FolderTreeNode[]>([])
const expandedKeys = ref<number[]>([])
const searchKeyword = ref('')
const dragSnapshot = ref<Record<number, { parent_id: number | null; sort_order: number }> | null>(null)
const dragTreeSnapshot = ref<FolderTreeNode[] | null>(null)
const dragExpandedKeysSnapshot = ref<number[] | null>(null)
const isDraggingFolder = ref(false)
const dragFeedbackMessage = ref('')
const dragFeedbackPath = ref('')
const recentlyMovedFolderIds = ref<number[]>([])
const defaultProps = {
  children: 'children',
  label: 'name'
}
let dragFeedbackTimer: ReturnType<typeof setTimeout> | null = null

const dialogVisible = ref(false)
const dialogType = ref<'create' | 'edit'>('create')
const formData = reactive({
  id: 0,
  name: '',
  parent_id: null as number | null,
  sort_order: 0,
  target_count: 0,
  cap_count: 1000
})
const parentNodeOptions = ref<{ id: number | null; name: string; disabled?: boolean }[]>([])

// 计算属性：过滤后的树数据
const filteredTreeData = computed(() => {
  if (!searchKeyword.value) return folderTreeData.value
  return filterTree(folderTreeData.value, searchKeyword.value.toLowerCase())
})

// 方法：过滤树
function filterTree(nodes: FolderTreeNode[], keyword: string): FolderTreeNode[] {
  const result: FolderTreeNode[] = []
  for (const node of nodes) {
    const nameMatch = node.name.toLowerCase().includes(keyword)
    const childrenMatch = node.children ? filterTree(node.children, keyword) : []
    if (nameMatch || childrenMatch.length > 0) {
      result.push({
        ...node,
        children: childrenMatch.length > 0 ? childrenMatch : node.children
      })
    }
  }
  return result
}

// 方法：加载项目列表
async function loadProjects() {
  try {
    const data = await projectsApi.list({ page_size: 100 })
    projects.value = data.items
    if (projects.value.length > 0 && !selectedProjectId.value) {
      selectedProjectId.value = projects.value[0].id
      await loadFolderTree()
    }
  } catch (error: any) {
    ElMessage.error(error.message || '加载项目列表失败')
  }
}

// 方法：加载文件夹树
async function loadFolderTree() {
  if (!selectedProjectId.value) return
  loading.value = true
  try {
    const data = await foldersApi.getFolderTree(selectedProjectId.value)
    folderTreeData.value = data.folders || []
    // 默认展开所有节点
    expandedKeys.value = getAllFolderIds(folderTreeData.value)
  } catch (error: any) {
    ElMessage.error(error.message || '加载文件夹树失败')
  } finally {
    loading.value = false
  }
}

// 方法：获取所有文件夹ID
function getAllFolderIds(nodes: FolderTreeNode[]): number[] {
  const ids: number[] = []
  function traverse(nodeList: FolderTreeNode[]) {
    for (const node of nodeList) {
      ids.push(node.id)
      if (node.children) {
        traverse(node.children)
      }
    }
  }
  traverse(nodes)
  return ids
}

// 方法：项目切换
function handleProjectChange() {
  loadFolderTree()
}

// 方法：节点展开
function handleNodeExpand(data: FolderTreeNode) {
  if (!expandedKeys.value.includes(data.id)) {
    expandedKeys.value.push(data.id)
  }
}

// 方法：显示创建对话框
function showCreateDialog(parentNode: FolderTreeNode | null) {
  dialogType.value = 'create'
  formData.id = 0
  formData.name = ''
  formData.parent_id = parentNode?.id || null
  formData.sort_order = getNextSortOrder(parentNode?.id || null)
  formData.target_count = 0
  formData.cap_count = 1000
  buildParentOptions()
  dialogVisible.value = true
}

// 方法：显示编辑对话框
function showEditDialog(node: FolderTreeNode) {
  dialogType.value = 'edit'
  formData.id = node.id
  formData.name = node.name
  formData.parent_id = node.parent_id
  formData.sort_order = node.sort_order
  formData.target_count = node.target_count
  formData.cap_count = node.cap_count
  buildParentOptions(node.id)
  dialogVisible.value = true
}

// 方法：构建父文件夹选项
function buildParentOptions(excludeId?: number) {
  const options: { id: number | null; name: string; disabled?: boolean }[] = [
    { id: null, name: '根目录' }
  ]

  function addOptions(nodes: FolderTreeNode[], prefix: string = '') {
    for (const node of nodes) {
      if (excludeId && node.id === excludeId) continue
      const isDisabled = excludeId ? isDescendant(node.id, excludeId) : false
      options.push({
        id: node.id,
        name: prefix + node.name,
        disabled: isDisabled
      })
      if (node.children && !isDisabled) {
        addOptions(node.children, prefix + '  ')
      }
    }
  }
  addOptions(folderTreeData.value)
  parentNodeOptions.value = options
}

// 方法：检查是否是后代
function isDescendant(folderId: number, ancestorId: number): boolean {
  function checkDescendant(nodes: FolderTreeNode[]): boolean {
    for (const node of nodes) {
      if (node.id === ancestorId) {
        return containsFolder(node.children || [], folderId)
      }
      if (node.children && checkDescendant(node.children)) {
        return true
      }
    }
    return false
  }

  function containsFolder(nodes: FolderTreeNode[], targetId: number): boolean {
    for (const node of nodes) {
      if (node.id === targetId) return true
      if (node.children && containsFolder(node.children, targetId)) return true
    }
    return false
  }

  return checkDescendant(folderTreeData.value)
}

function allowFolderDrop(
  draggingNode: { data: FolderTreeNode },
  dropNode: { data: FolderTreeNode },
  type: 'prev' | 'inner' | 'next'
) {
  if (searchKeyword.value) return false

  const targetParentId = type === 'inner' ? dropNode.data.id : dropNode.data.parent_id
  if (targetParentId === draggingNode.data.id) return false
  if (targetParentId === null) return true
  return !isDescendant(targetParentId, draggingNode.data.id)
}

function findFolderById(nodes: FolderTreeNode[], targetId: number): FolderTreeNode | null {
  for (const node of nodes) {
    if (node.id === targetId) return node
    if (node.children) {
      const matched = findFolderById(node.children, targetId)
      if (matched) return matched
    }
  }
  return null
}

function getNextSortOrder(parentId: number | null): number {
  const siblings = parentId === null
    ? folderTreeData.value
    : findFolderById(folderTreeData.value, parentId)?.children || []

  return siblings.reduce((maxOrder, folder) => Math.max(maxOrder, folder.sort_order || 0), -1) + 1
}

function cloneFolderTree(nodes: FolderTreeNode[]): FolderTreeNode[] {
  return JSON.parse(JSON.stringify(nodes)) as FolderTreeNode[]
}

function clearDragFeedbackTimer() {
  if (dragFeedbackTimer) {
    clearTimeout(dragFeedbackTimer)
    dragFeedbackTimer = null
  }
}

function toPathSegment(name: string): string {
  return name.trim().toLowerCase().split(/\s+/).join('_')
}

function syncFolderTreeMetadata(nodes: FolderTreeNode[], parentId: number | null = null, parentPath: string = '') {
  nodes.forEach((node, index) => {
    node.parent_id = parentId
    node.sort_order = index
    node.path_key = parentPath ? `${parentPath}/${toPathSegment(node.name)}` : toPathSegment(node.name)

    if (node.children?.length) {
      syncFolderTreeMetadata(node.children, node.id, node.path_key)
    }
  })
}

function isRecentlyMovedFolder(folderId: number): boolean {
  return recentlyMovedFolderIds.value.includes(folderId)
}

function findFolderDisplayPath(nodes: FolderTreeNode[], targetId: number, path: string[] = []): string[] | null {
  for (const node of nodes) {
    const nextPath = [...path, node.name]
    if (node.id === targetId) return nextPath
    if (node.children?.length) {
      const matched = findFolderDisplayPath(node.children, targetId, nextPath)
      if (matched) return matched
    }
  }
  return null
}

function buildFolderDisplayPath(folderId: number): string {
  const path = findFolderDisplayPath(folderTreeData.value, folderId)
  return path ? path.join(' / ') : ''
}

function showDragFeedback(message: string, path: string = '', movedIds: number[] = []) {
  clearDragFeedbackTimer()
  dragFeedbackMessage.value = message
  dragFeedbackPath.value = path
  recentlyMovedFolderIds.value = movedIds

  dragFeedbackTimer = setTimeout(() => {
    if (!isDraggingFolder.value) {
      dragFeedbackMessage.value = ''
      dragFeedbackPath.value = ''
      recentlyMovedFolderIds.value = []
    }
  }, 4000)
}

function collectFolderOrderUpdates(
  nodes: FolderTreeNode[],
  parentId: number | null,
  updates: Array<{ id: number; parent_id: number | null; sort_order: number }>
) {
  nodes.forEach((node, index) => {
    updates.push({
      id: node.id,
      parent_id: parentId,
      sort_order: index
    })
    if (node.children?.length) {
      collectFolderOrderUpdates(node.children, node.id, updates)
    }
  })
}

function createFolderPositionMap(nodes: FolderTreeNode[]) {
  const updates: Array<{ id: number; parent_id: number | null; sort_order: number }> = []
  collectFolderOrderUpdates(nodes, null, updates)

  return updates.reduce<Record<number, { parent_id: number | null; sort_order: number }>>((map, item) => {
    map[item.id] = {
      parent_id: item.parent_id,
      sort_order: item.sort_order
    }
    return map
  }, {})
}

function handleNodeDragStart() {
  dragSnapshot.value = createFolderPositionMap(folderTreeData.value)
  dragTreeSnapshot.value = cloneFolderTree(folderTreeData.value)
  dragExpandedKeysSnapshot.value = [...expandedKeys.value]
  isDraggingFolder.value = true
  clearDragFeedbackTimer()
  dragFeedbackMessage.value = '拖拽中，松开后将更新文件夹层级'
  dragFeedbackPath.value = ''
  recentlyMovedFolderIds.value = []
}

function handleNodeDragEnd() {
  isDraggingFolder.value = false
  if (recentlyMovedFolderIds.value.length === 0) {
    dragFeedbackMessage.value = ''
    dragFeedbackPath.value = ''
  }
}

async function handleNodeDrop() {
  const updates: Array<{ id: number; parent_id: number | null; sort_order: number }> = []
  collectFolderOrderUpdates(folderTreeData.value, null, updates)
  const previousSnapshot = dragSnapshot.value
  const changedUpdates = updates.filter((item) => {
    if (!previousSnapshot) return true
    const previous = previousSnapshot[item.id]
    return !previous || previous.parent_id !== item.parent_id || previous.sort_order !== item.sort_order
  })

  dragSnapshot.value = null

  if (changedUpdates.length === 0) {
    dragTreeSnapshot.value = null
    dragExpandedKeysSnapshot.value = null
    dragFeedbackMessage.value = ''
    dragFeedbackPath.value = ''
    return
  }

  loading.value = true
  try {
    await foldersApi.reorderFolders(selectedProjectId.value!, changedUpdates)
    syncFolderTreeMetadata(folderTreeData.value)
    const movedIds = changedUpdates.map(item => item.id)
    const primaryMovedId = movedIds[0]
    const primaryMovedFolder = findFolderById(folderTreeData.value, primaryMovedId)
    showDragFeedback(
      changedUpdates.length === 1
        ? `已移动文件夹：${primaryMovedFolder?.name || '未命名文件夹'}`
        : `已更新 ${changedUpdates.length} 个文件夹的位置`,
      primaryMovedFolder ? buildFolderDisplayPath(primaryMovedFolder.id) : '',
      movedIds
    )
    ElMessage.success('文件夹顺序已更新')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || error.message || '更新文件夹顺序失败')
    if (dragTreeSnapshot.value) {
      folderTreeData.value = cloneFolderTree(dragTreeSnapshot.value)
      expandedKeys.value = [...(dragExpandedKeysSnapshot.value || getAllFolderIds(folderTreeData.value))]
    } else {
      await loadFolderTree()
    }
    dragFeedbackMessage.value = ''
    dragFeedbackPath.value = ''
    recentlyMovedFolderIds.value = []
  } finally {
    dragTreeSnapshot.value = null
    dragExpandedKeysSnapshot.value = null
    loading.value = false
  }
}

// 方法：提交表单
async function handleSubmit() {
  if (!formData.name.trim()) {
    ElMessage.warning('请输入文件夹名称')
    return
  }
  if (!selectedProjectId.value) return
  submitting.value = true
  try {
    if (dialogType.value === 'create') {
      await foldersApi.createFolder(selectedProjectId.value, {
        name: formData.name,
        parent_id: formData.parent_id,
        sort_order: formData.sort_order,
        target_count: formData.target_count,
        cap_count: formData.cap_count
      })
      ElMessage.success('文件夹创建成功')
    } else {
      await foldersApi.updateFolder(formData.id, {
        name: formData.name,
        parent_id: formData.parent_id,
        sort_order: formData.sort_order,
        target_count: formData.target_count,
        cap_count: formData.cap_count
      })
      ElMessage.success('文件夹更新成功')
    }
    dialogVisible.value = false
    await loadFolderTree()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || error.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

// 方法：删除文件夹
async function handleDelete(node: FolderTreeNode) {
  try {
    await ElMessageBox.confirm(
      `确定要删除文件夹"${node.name}"吗？如果文件夹下有子文件夹或文档，将无法删除。`,
      '确认删除',
      { type: 'warning' }
    )
    await foldersApi.deleteFolder(node.id)
    ElMessage.success('文件夹删除成功')
    await loadFolderTree()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || error.message || '删除失败')
    }
  }
}

// 方法：重置表单
function resetForm() {
  formData.id = 0
  formData.name = ''
  formData.parent_id = null
  formData.sort_order = 0
  formData.target_count = 0
  formData.cap_count = 1000
}

// 生命周期
onMounted(() => {
  loadProjects()
})
</script>

<style scoped>
.folder-management {
  padding: 20px;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.main-card {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.main-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.toolbar-tip {
  font-size: 12px;
  color: #909399;
}

.drag-feedback {
  margin-bottom: 12px;
  padding: 10px 14px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.drag-feedback.is-dragging {
  background: #f4f4f5;
  border: 1px solid #e4e7ed;
}

.drag-feedback.is-success {
  background: #f0f9eb;
  border: 1px solid #d9ecff;
}

.drag-feedback-message {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.drag-feedback-path {
  font-size: 12px;
  color: #606266;
}

.project-select {
  width: 200px;
}

.search-input {
  width: 250px;
}

.tree-container {
  flex: 1;
  overflow: auto;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
  margin-top: 16px;
}

.custom-tree-node {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 8px;
  border-radius: 4px;
  transition: background-color 0.2s;
}

.custom-tree-node:hover {
  background-color: #ecf5ff;
}

.custom-tree-node.is-recently-moved {
  background: linear-gradient(135deg, #f0f9eb 0%, #e7f6df 100%);
  box-shadow: inset 0 0 0 1px #95d475;
}

.node-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.folder-icon {
  color: #409eff;
  margin-right: 4px;
}

.node-name {
  font-size: 14px;
  color: #303133;
}

.count-tag {
  margin-left: 8px;
}

.approved-tag {
  margin-left: 4px;
}

.node-actions {
  display: flex;
  gap: 4px;
  opacity: 0;
  transition: opacity 0.2s;
}

.custom-tree-node:hover .node-actions {
  opacity: 1;
}

:deep(.el-tree-node__content) {
  height: auto !important;
  padding: 4px 0 !important;
}

:deep(.el-tree-node) {
  white-space: nowrap;
}
</style>
