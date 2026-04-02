<template>
  <div class="folder-manager">
    <!-- 工具栏 -->
    <div class="toolbar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索文件夹"
        clearable
        :prefix-icon="Search"
        class="search-input"
      />
      <el-button
        type="primary"
        @click="handleCreate(null)"
      >
        <el-icon><Plus /></el-icon>
        新建根文件夹
      </el-button>
      <el-button @click="refresh">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button @click="expandAll">
        全部展开
      </el-button>
      <el-button @click="collapseAll">
        全部折叠
      </el-button>
      <span class="toolbar-tip">支持拖拽文件夹调整层级和排序</span>
    </div>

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
      v-if="folderTreeData.length > 0"
      class="summary-strip"
    >
      <div class="summary-card">
        <span class="summary-label">根文件夹</span>
        <strong class="summary-value">{{ rootFolderCount }}</strong>
      </div>
      <div class="summary-card">
        <span class="summary-label">总文件夹</span>
        <strong class="summary-value">{{ totalFolderCount }}</strong>
      </div>
      <div class="summary-card">
        <span class="summary-label">最大层级</span>
        <strong class="summary-value">{{ maxDepth }}</strong>
      </div>
      <div class="summary-card">
        <span class="summary-label">已审文档</span>
        <strong class="summary-value">{{ approvedDocumentCount }}</strong>
      </div>
    </div>

    <div
      v-if="selectedFolder"
      v-loading="breadcrumbLoading"
      class="selection-panel"
    >
      <div class="selection-head">
        <div>
          <div class="selection-label">
            当前选中文件夹
          </div>
          <div class="selection-title">
            {{ selectedFolder.name }}
          </div>
        </div>
        <div class="selection-head-actions">
          <el-tag
            :type="selectedFolder.status === 'active' ? 'success' : 'info'"
            effect="light"
          >
            {{ selectedFolder.status === 'active' ? '启用中' : '已归档' }}
          </el-tag>
          <el-button
            type="primary"
            size="small"
            @click="handleCreate(selectedFolder)"
          >
            新建子文件夹
          </el-button>
          <el-button
            type="warning"
            size="small"
            @click="handleEdit(selectedFolder)"
          >
            编辑当前
          </el-button>
          <el-button
            v-if="authStore.isRootAdmin"
            type="danger"
            size="small"
            @click="handleDelete(selectedFolder)"
          >
            删除当前
          </el-button>
        </div>
      </div>

      <el-breadcrumb
        separator="/"
        class="selection-breadcrumb"
      >
        <el-breadcrumb-item
          v-for="item in selectedFolderBreadcrumb"
          :key="item.id"
        >
          <button
            type="button"
            class="breadcrumb-button"
            @click="handleBreadcrumbSelect(item.id)"
          >
            {{ item.name }}
          </button>
        </el-breadcrumb-item>
      </el-breadcrumb>

      <div class="selection-path-box">
        <span class="selection-path-label">完整路径</span>
        <code class="selection-path-value">{{ selectedFolderFullPath || '/' }}</code>
      </div>

      <div class="selection-metrics">
        <div class="selection-metric">
          <span class="selection-metric-label">目标数量</span>
          <strong class="selection-metric-value">{{ selectedFolder.target_count || 0 }}</strong>
        </div>
        <div class="selection-metric">
          <span class="selection-metric-label">当前文档</span>
          <strong class="selection-metric-value">{{ selectedFolder.current_total_count || 0 }}</strong>
        </div>
        <div class="selection-metric">
          <span class="selection-metric-label">已审批</span>
          <strong class="selection-metric-value">{{ selectedFolder.current_approved_count || 0 }}</strong>
        </div>
        <div class="selection-metric">
          <span class="selection-metric-label">剩余容量</span>
          <strong class="selection-metric-value">{{ selectedFolderAvailableSlots }}</strong>
        </div>
        <div class="selection-metric">
          <span class="selection-metric-label">直属子文件夹</span>
          <strong class="selection-metric-value">{{ selectedFolderChildCount }}</strong>
        </div>
      </div>

      <div class="selection-progress-grid">
        <div class="selection-progress-card">
          <div class="selection-progress-head">
            <span>审批进度</span>
            <strong>{{ getFolderProgress(selectedFolder) }}%</strong>
          </div>
          <el-progress
            :percentage="getFolderProgress(selectedFolder)"
            :color="getProgressColor(getFolderProgress(selectedFolder))"
            :stroke-width="12"
          />
        </div>
        <div class="selection-progress-card">
          <div class="selection-progress-head">
            <span>容量使用率</span>
            <strong>{{ getCapacityUsage(selectedFolder) }}%</strong>
          </div>
          <el-progress
            :percentage="getCapacityUsage(selectedFolder)"
            :color="getProgressColor(getCapacityUsage(selectedFolder))"
            :stroke-width="12"
          />
        </div>
      </div>
    </div>

    <!-- 文件夹树形结构 -->
    <div
      v-loading="loading"
      class="tree-container"
    >
      <el-empty
        v-if="!loading && filteredTreeData.length === 0"
        :description="emptyDescription"
      />
      <el-tree
        v-else
        ref="treeRef"
        :data="filteredTreeData"
        :props="treeProps"
        node-key="id"
        :draggable="!searchKeyword"
        :allow-drop="allowFolderDrop"
        :expand-on-click-node="false"
        :default-expanded-keys="expandedKeys"
        highlight-current
        @node-click="handleNodeClick"
        @node-drag-start="handleNodeDragStart"
        @node-drag-end="handleNodeDragEnd"
        @node-drop="handleNodeDrop"
        @node-expand="handleNodeExpand"
        @node-collapse="handleNodeCollapse"
      >
        <template #default="{ node, data }">
          <div
            class="custom-tree-node"
            :class="{
              'is-selected-node': isSelectedFolder(data.id),
              'is-path-node': isPathFolder(data.id),
              'is-recently-moved': isRecentlyMovedFolder(data.id)
            }"
          >
            <div class="node-main">
              <div class="node-left">
                <el-icon class="folder-icon">
                  <FolderOpened v-if="data.children?.length && node.expanded" />
                  <FolderIcon v-else />
                </el-icon>
                <span
                  class="node-name"
                  v-html="renderFolderName(data.name)"
                />
                <el-tag
                  size="small"
                  type="info"
                  class="count-tag"
                >
                  {{ data.current_total_count || 0 }}/{{ data.cap_count || 0 }}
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
              <div class="node-meta">
                <span>层级 {{ node.level }}</span>
                <span>进度 {{ getFolderProgress(data) }}%</span>
                <span>审批 {{ data.current_approved_count || 0 }}/{{ data.target_count || 0 }}</span>
                <span>容量 {{ getCapacityUsage(data) }}%</span>
                <span>{{ getChildFolderLabel(data) }}</span>
              </div>
            </div>
            <div
              class="node-actions"
              @click.stop
            >
              <el-button
                type="primary"
                size="small"
                :icon="Plus"
                link
                title="添加子文件夹"
                @click="handleCreate(data)"
              />
              <el-button
                type="warning"
                size="small"
                :icon="Edit"
                link
                title="编辑"
                @click="handleEdit(data)"
              />
              <el-button
                v-if="authStore.isRootAdmin"
                type="danger"
                size="small"
                :icon="Delete"
                link
                title="删除"
                @click="handleDelete(data)"
              />
            </div>
          </div>
        </template>
      </el-tree>
    </div>

    <!-- 创建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑文件夹' : dialogParentFolder ? '新建子文件夹' : '新建根文件夹'"
      width="500px"
      @closed="resetForm"
    >
      <el-form
        ref="formRef"
        :model="formData"
        :rules="formRules"
        label-width="100px"
      >
        <el-form-item
          label="文件夹名称"
          prop="name"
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
              v-for="option in folderOptions"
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
            controls-position="right"
          />
        </el-form-item>
        <el-form-item
          label="目标数量"
          prop="target_count"
        >
          <el-input-number
            v-model="formData.target_count"
            :min="0"
            :max="99999"
            controls-position="right"
          />
        </el-form-item>
        <el-form-item
          label="容量上限"
          prop="cap_count"
        >
          <el-input-number
            v-model="formData.cap_count"
            :min="1"
            :max="99999"
            controls-position="right"
          />
          <span class="form-tip">* 容量上限为必填项</span>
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
          {{ isEdit ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, nextTick, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, Edit, Delete, Refresh, Folder as FolderIcon, FolderOpened } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import {
  foldersApi,
  getFolderTree,
  createFolder,
  updateFolder,
  deleteFolder,
type Folder
} from '@/api/folders'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{
  projectId: number
}>()

const authStore = useAuthStore()

// 状态
const loading = ref(false)
const submitting = ref(false)
const breadcrumbLoading = ref(false)
const folderTreeData = ref<Folder[]>([])
const searchKeyword = ref('')
const expandedKeys = ref<number[]>([])
const treeRef = ref<any>(null)
const dragSnapshot = ref<Record<number, { parent_id: number | null; sort_order: number }> | null>(null)
const dragTreeSnapshot = ref<Folder[] | null>(null)
const dragExpandedKeysSnapshot = ref<number[] | null>(null)
const dragSelectedFolderId = ref<number | null>(null)
const isDraggingFolder = ref(false)
const dragFeedbackMessage = ref('')
const dragFeedbackPath = ref('')
const recentlyMovedFolderIds = ref<number[]>([])
const selectedFolder = ref<Folder | null>(null)
const selectedFolderBreadcrumb = ref<Array<{ id: number; name: string; parent_id: number | null }>>([])
const selectedFolderFullPath = ref('')
const dialogVisible = ref(false)
const isEdit = ref(false)
const dialogParentFolder = ref<Folder | null>(null)
const formRef = ref<FormInstance>()

// 树形配置
const treeProps = {
  children: 'children',
  label: 'name'
}

// 表单数据
const formData = reactive({
  id: 0,
  name: '',
  parent_id: null as number | null,
  sort_order: 0,
  target_count: 0,
  cap_count: 100
})

// 表单校验规则
const formRules: FormRules = {
  name: [
    { required: true, message: '请输入文件夹名称', trigger: 'blur' },
    { min: 1, max: 50, message: '名称长度为1-50个字符', trigger: 'blur' }
  ],
  cap_count: [
    { required: true, message: '容量上限为必填项', trigger: 'blur' },
    { type: 'number', min: 1, message: '容量上限必须大于0', trigger: 'blur' }
  ]
}

// 过滤后的树数据
const filteredTreeData = computed(() => {
  if (!searchKeyword.value) return folderTreeData.value
  return filterTree(folderTreeData.value, searchKeyword.value.toLowerCase())
})

const emptyDescription = computed(() => (
  searchKeyword.value ? '未找到匹配文件夹' : '暂无文件夹'
))

const rootFolderCount = computed(() => folderTreeData.value.length)
const totalFolderCount = computed(() => getAllFolderIds(folderTreeData.value).length)
const maxDepth = computed(() => getMaxDepth(folderTreeData.value))
const approvedDocumentCount = computed(() => getApprovedDocumentCount(folderTreeData.value))
const selectedFolderAvailableSlots = computed(() => (
  selectedFolder.value
    ? Math.max(0, (selectedFolder.value.cap_count || 0) - (selectedFolder.value.current_total_count || 0))
    : 0
))
const selectedFolderChildCount = computed(() => selectedFolder.value?.children?.length || 0)
const selectedPathIds = computed(() => new Set(selectedFolderBreadcrumb.value.map(item => item.id)))
let dragFeedbackTimer: ReturnType<typeof setTimeout> | null = null

// 文件夹选项（用于选择父文件夹）
const folderOptions = computed(() => {
  const options: { id: number | null; name: string; disabled?: boolean }[] = [
    { id: null, name: '根目录' }
  ]

  function addOptions(items: Folder[], prefix: string = '') {
    for (const item of items) {
      // 编辑时排除自己和自己的子文件夹
      const isDisabled = isEdit.value && formData.id
        ? item.id === formData.id || isDescendant(item.id, formData.id)
        : false
      options.push({
        id: item.id,
        name: prefix + item.name,
        disabled: isDisabled
      })
      if (item.children && !isDisabled) {
        addOptions(item.children, prefix + '  ')
      }
    }
  }
  addOptions(folderTreeData.value)
  return options
})

// 过滤树
const filterTree = (nodes: Folder[], keyword: string): Folder[] => {
  const result: Folder[] = []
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

// 检查是否是后代
const isDescendant = (folderId: number, ancestorId: number): boolean => {
  function checkDescendant(nodes: Folder[]): boolean {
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

  function containsFolder(nodes: Folder[], targetId: number): boolean {
    for (const node of nodes) {
      if (node.id === targetId) return true
      if (node.children && containsFolder(node.children, targetId)) return true
    }
    return false
  }

  return checkDescendant(folderTreeData.value)
}

// 加载文件夹列表
const loadFolders = async () => {
  loading.value = true
  try {
    const data = await getFolderTree(props.projectId)
    folderTreeData.value = data.folders || []
    await setExpandedKeys(getAllFolderIds(folderTreeData.value))
    await selectInitialFolder()
  } catch (error) {
    console.error('加载文件夹失败:', error)
    ElMessage.error('加载文件夹失败')
  } finally {
    loading.value = false
  }
}

const roundValue = (value: number, precision: number = 2) => Number(value.toFixed(precision))

const getAllFolderIds = (nodes: Folder[]): number[] => {
  const ids: number[] = []

  const traverse = (items: Folder[]) => {
    for (const item of items) {
      ids.push(item.id)
      if (item.children?.length) {
        traverse(item.children)
      }
    }
  }

  traverse(nodes)
  return ids
}

const getMaxDepth = (nodes: Folder[]): number => {
  if (nodes.length === 0) return 0

  const traverse = (items: Folder[], depth: number): number => {
    let currentMax = depth
    for (const item of items) {
      if (item.children?.length) {
        currentMax = Math.max(currentMax, traverse(item.children, depth + 1))
      }
    }
    return currentMax
  }

  return traverse(nodes, 1)
}

const getApprovedDocumentCount = (nodes: Folder[]): number => nodes.reduce((sum, node) => (
  sum + (node.current_approved_count || 0) + getApprovedDocumentCount(node.children || [])
), 0)

const getFolderProgress = (folder: Folder): number => (
  folder.target_count > 0 ? roundValue((folder.current_approved_count / folder.target_count) * 100) : 0
)

const getCapacityUsage = (folder: Folder): number => (
  folder.cap_count > 0 ? roundValue((folder.current_total_count / folder.cap_count) * 100) : 0
)

const getChildFolderLabel = (folder: Folder): string => {
  const childCount = folder.children?.length || 0
  return childCount > 0 ? `${childCount} 个子文件夹` : '末级文件夹'
}

const cloneFolderTree = (nodes: Folder[]): Folder[] => JSON.parse(JSON.stringify(nodes)) as Folder[]

const clearDragFeedbackTimer = () => {
  if (dragFeedbackTimer) {
    clearTimeout(dragFeedbackTimer)
    dragFeedbackTimer = null
  }
}

const getNextSortOrder = (parentId: number | null): number => {
  const siblings = parentId === null
    ? folderTreeData.value
    : findFolderById(folderTreeData.value, parentId)?.children || []

  return siblings.reduce((maxOrder, folder) => Math.max(maxOrder, folder.sort_order || 0), -1) + 1
}

const toPathSegment = (name: string) => name.trim().toLowerCase().split(/\s+/).join('_')

const syncFolderTreeMetadata = (nodes: Folder[], parentId: number | null = null, parentPath: string = '') => {
  nodes.forEach((node, index) => {
    node.parent_id = parentId
    node.sort_order = index
    node.path_key = parentPath ? `${parentPath}/${toPathSegment(node.name)}` : toPathSegment(node.name)

    if (node.children?.length) {
      syncFolderTreeMetadata(node.children, node.id, node.path_key)
    }
  })
}

const getProgressColor = (percentage: number): string => {
  if (percentage >= 90) return '#67c23a'
  if (percentage >= 60) return '#409eff'
  if (percentage >= 30) return '#e6a23c'
  return '#f56c6c'
}

const escapeHtml = (value: string) => value
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&#39;')

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

const renderFolderName = (name: string): string => {
  const safeName = escapeHtml(name)
  const keyword = searchKeyword.value.trim()
  if (!keyword) return safeName

  const pattern = new RegExp(`(${escapeRegExp(keyword)})`, 'ig')
  return safeName.replace(pattern, '<mark class="folder-highlight">$1</mark>')
}

const isSelectedFolder = (folderId: number) => selectedFolder.value?.id === folderId

const isPathFolder = (folderId: number) => selectedPathIds.value.has(folderId)

const isRecentlyMovedFolder = (folderId: number) => recentlyMovedFolderIds.value.includes(folderId)

const findFolderById = (nodes: Folder[], id: number): Folder | null => {
  for (const node of nodes) {
    if (node.id === id) return node
    if (node.children?.length) {
      const matched = findFolderById(node.children, id)
      if (matched) return matched
    }
  }
  return null
}

const findFolderDisplayPath = (nodes: Folder[], id: number, path: string[] = []): string[] | null => {
  for (const node of nodes) {
    const nextPath = [...path, node.name]
    if (node.id === id) return nextPath
    if (node.children?.length) {
      const matched = findFolderDisplayPath(node.children, id, nextPath)
      if (matched) return matched
    }
  }
  return null
}

const buildFolderDisplayPath = (folderId: number) => {
  const path = findFolderDisplayPath(folderTreeData.value, folderId)
  return path ? path.join(' / ') : ''
}

const showDragFeedback = (message: string, path: string = '', movedIds: number[] = []) => {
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

const loadBreadcrumb = async (folderId: number) => {
  breadcrumbLoading.value = true
  try {
    const data = await foldersApi.getBreadcrumb(folderId)
    selectedFolderBreadcrumb.value = data.items || []
    selectedFolderFullPath.value = data.full_path || ''
  } catch (error) {
    console.error('加载文件夹路径失败:', error)
    selectedFolderBreadcrumb.value = []
    selectedFolderFullPath.value = ''
  } finally {
    breadcrumbLoading.value = false
  }
}

const setSelectedFolder = async (folder: Folder | null) => {
  selectedFolder.value = folder
  if (!folder) {
    selectedFolderBreadcrumb.value = []
    selectedFolderFullPath.value = ''
    return
  }

  await nextTick()
  treeRef.value?.setCurrentKey?.(folder.id)
  await loadBreadcrumb(folder.id)
}

const selectInitialFolder = async () => {
  if (folderTreeData.value.length === 0) {
    await setSelectedFolder(null)
    return
  }

  const currentId = selectedFolder.value?.id
  const nextFolder = currentId
    ? findFolderById(folderTreeData.value, currentId) || folderTreeData.value[0]
    : folderTreeData.value[0]

  await setSelectedFolder(nextFolder)
}

const syncExpandedState = (keys: number[]) => {
  const nodesMap = treeRef.value?.store?.nodesMap || {}
  Object.keys(nodesMap).forEach((key) => {
    const nodeId = Number(key)
    if (!Number.isNaN(nodeId)) {
      nodesMap[key].expanded = keys.includes(nodeId)
    }
  })
}

const setExpandedKeys = async (keys: number[]) => {
  expandedKeys.value = [...keys]
  await nextTick()
  syncExpandedState(expandedKeys.value)
}

// 节点展开
const handleNodeExpand = (data: Folder) => {
  if (!expandedKeys.value.includes(data.id)) {
    expandedKeys.value.push(data.id)
  }
}

// 节点折叠
const handleNodeCollapse = (data: Folder) => {
  expandedKeys.value = expandedKeys.value.filter(id => id !== data.id)
}

const handleNodeClick = (data: Folder) => {
  setSelectedFolder(data)
}

const handleBreadcrumbSelect = async (folderId: number) => {
  const folder = findFolderById(folderTreeData.value, folderId)
  if (!folder) return

  await setExpandedKeys(getAllFolderIds(folderTreeData.value))
  await setSelectedFolder(folder)
}

const allowFolderDrop = (
  draggingNode: { data: Folder },
  dropNode: { data: Folder },
  type: 'prev' | 'inner' | 'next'
) => {
  if (searchKeyword.value) {
    return false
  }
  const targetParentId = type === 'inner' ? dropNode.data.id : dropNode.data.parent_id
  if (targetParentId === draggingNode.data.id) {
    return false
  }
  if (targetParentId === null) {
    return true
  }
  return !isDescendant(targetParentId, draggingNode.data.id)
}

const collectFolderOrderUpdates = (
  nodes: Folder[],
  parentId: number | null,
  updates: Array<{ id: number; parent_id: number | null; sort_order: number }>
) => {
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

const createFolderPositionMap = (nodes: Folder[]) => {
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

const handleNodeDragStart = () => {
  dragSnapshot.value = createFolderPositionMap(folderTreeData.value)
  dragTreeSnapshot.value = cloneFolderTree(folderTreeData.value)
  dragExpandedKeysSnapshot.value = [...expandedKeys.value]
  dragSelectedFolderId.value = selectedFolder.value?.id ?? null
  isDraggingFolder.value = true
  clearDragFeedbackTimer()
  dragFeedbackMessage.value = '拖拽中，松开后将更新文件夹层级'
  dragFeedbackPath.value = ''
  recentlyMovedFolderIds.value = []
}

const handleNodeDragEnd = () => {
  isDraggingFolder.value = false
  if (recentlyMovedFolderIds.value.length === 0) {
    dragFeedbackMessage.value = ''
    dragFeedbackPath.value = ''
  }
}

const handleNodeDrop = async () => {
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
    dragSelectedFolderId.value = null
    dragFeedbackMessage.value = ''
    dragFeedbackPath.value = ''
    return
  }

  loading.value = true
  try {
    await foldersApi.reorderFolders(props.projectId, changedUpdates)
    syncFolderTreeMetadata(folderTreeData.value)
    const movedIds = changedUpdates.map(item => item.id)
    const primaryMovedFolder = findFolderById(folderTreeData.value, movedIds[0])
    const primaryMovedPath = primaryMovedFolder ? buildFolderDisplayPath(primaryMovedFolder.id) : ''

    if (selectedFolder.value) {
      const refreshedSelectedFolder = findFolderById(folderTreeData.value, selectedFolder.value.id)
      await setSelectedFolder(refreshedSelectedFolder)
    }

    showDragFeedback(
      changedUpdates.length === 1
        ? `已移动文件夹：${primaryMovedFolder?.name || '未命名文件夹'}`
        : `已更新 ${changedUpdates.length} 个文件夹的位置`,
      primaryMovedPath,
      movedIds
    )
    ElMessage.success('文件夹顺序已更新')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || error.message || '更新文件夹顺序失败')
    if (dragTreeSnapshot.value) {
      folderTreeData.value = cloneFolderTree(dragTreeSnapshot.value)
      await setExpandedKeys(dragExpandedKeysSnapshot.value || getAllFolderIds(folderTreeData.value))
      if (dragSelectedFolderId.value !== null) {
        const restoredSelectedFolder = findFolderById(folderTreeData.value, dragSelectedFolderId.value)
        await setSelectedFolder(restoredSelectedFolder)
      }
    } else {
      await loadFolders()
    }
    dragFeedbackMessage.value = ''
    dragFeedbackPath.value = ''
    recentlyMovedFolderIds.value = []
  } finally {
    dragTreeSnapshot.value = null
    dragExpandedKeysSnapshot.value = null
    dragSelectedFolderId.value = null
    loading.value = false
  }
}

const expandAll = async () => {
  await setExpandedKeys(getAllFolderIds(filteredTreeData.value))
}

const collapseAll = async () => {
  await setExpandedKeys([])
}

// 新建文件夹
const handleCreate = (parentFolder: Folder | null) => {
  isEdit.value = false
  dialogParentFolder.value = parentFolder
  formData.id = 0
  formData.name = ''
  formData.parent_id = parentFolder?.id || null
  formData.sort_order = getNextSortOrder(parentFolder?.id || null)
  formData.target_count = 0
  formData.cap_count = 100
  dialogVisible.value = true
}

// 编辑文件夹
const handleEdit = (folder: Folder) => {
  isEdit.value = true
  dialogParentFolder.value = null
  formData.id = folder.id
  formData.name = folder.name
  formData.parent_id = folder.parent_id
  formData.sort_order = folder.sort_order || 0
  formData.target_count = folder.target_count || 0
  formData.cap_count = folder.cap_count || 100
  dialogVisible.value = true
}

// 删除文件夹
const handleDelete = async (folder: Folder) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除文件夹"${folder.name}"吗？如果文件夹下有子文件夹或文档，将无法删除。`,
      '确认删除',
      { type: 'warning' }
    )
    await deleteFolder(folder.id)
    ElMessage.success('文件夹删除成功')
    loadFolders()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || error.message || '删除失败')
    }
  }
}

// 提交表单
const handleSubmit = async () => {
  const valid = await formRef.value?.validate()
  if (!valid) return

  submitting.value = true
  try {
    if (isEdit.value) {
      await updateFolder(formData.id, {
        name: formData.name,
        parent_id: formData.parent_id,
        sort_order: formData.sort_order,
        target_count: formData.target_count,
        cap_count: formData.cap_count
      })
      ElMessage.success('更新成功')
    } else {
      await createFolder({
        project_id: props.projectId,
        name: formData.name,
        parent_id: formData.parent_id,
        sort_order: formData.sort_order,
        target_count: formData.target_count,
        cap_count: formData.cap_count
      })
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadFolders()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || error.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

// 重置表单
const resetForm = () => {
  formData.id = 0
  formData.name = ''
  formData.parent_id = null
  formData.sort_order = 0
  formData.target_count = 0
  formData.cap_count = 100
}

// 刷新
const refresh = () => {
  searchKeyword.value = ''
  loadFolders()
}

// 监听项目变化
watch(() => props.projectId, () => {
  loadFolders()
})

watch(searchKeyword, async () => {
  await nextTick()
  const targetTree = searchKeyword.value ? filteredTreeData.value : folderTreeData.value
  await setExpandedKeys(getAllFolderIds(targetTree))
})

onMounted(() => {
  loadFolders()
})

defineExpose({ refresh })
</script>

<style scoped>
.folder-manager {
  min-height: 400px;
  display: flex;
  flex-direction: column;
}

.toolbar {
  margin-bottom: 16px;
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
  margin-bottom: 16px;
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

.search-input {
  width: 200px;
}

.summary-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.summary-card {
  padding: 14px 16px;
  border-radius: 12px;
  background: linear-gradient(135deg, #f8fbff 0%, #eef5ff 100%);
  border: 1px solid #dce8ff;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.summary-label {
  font-size: 12px;
  color: #909399;
}

.summary-value {
  font-size: 22px;
  font-weight: 700;
  color: #303133;
}

.selection-panel {
  margin-bottom: 16px;
  padding: 18px 20px;
  border-radius: 14px;
  background: linear-gradient(135deg, #ffffff 0%, #f7fbff 100%);
  border: 1px solid #dbe9f6;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.selection-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.selection-head-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.selection-label {
  font-size: 12px;
  color: #909399;
}

.selection-title {
  margin-top: 4px;
  font-size: 22px;
  font-weight: 700;
  color: #303133;
}

.selection-breadcrumb {
  flex-wrap: wrap;
}

.selection-path-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.selection-path-label {
  font-size: 12px;
  color: #909399;
}

.selection-path-value {
  display: block;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f5f7fa;
  border: 1px solid #e4e7ed;
  color: #606266;
  word-break: break-all;
}

.breadcrumb-button {
  padding: 0;
  border: none;
  background: transparent;
  color: #409eff;
  cursor: pointer;
  font: inherit;
}

.breadcrumb-button:hover {
  color: #66b1ff;
}

.selection-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 12px;
}

.selection-metric {
  padding: 12px 14px;
  border-radius: 12px;
  background: #f5f9ff;
  border: 1px solid #e3eefc;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.selection-metric-label {
  font-size: 12px;
  color: #909399;
}

.selection-metric-value {
  font-size: 20px;
  font-weight: 700;
  color: #303133;
}

.selection-progress-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(220px, 1fr));
  gap: 12px;
}

.selection-progress-card {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f9fbfd;
  border: 1px solid #edf2f7;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.selection-progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  color: #606266;
}

.tree-container {
  flex: 1;
  overflow: auto;
  padding: 12px;
  background: linear-gradient(180deg, #f8fbff 0%, #f4f7fb 100%);
  border-radius: 8px;
  border: 1px solid #e5edf7;
}

.custom-tree-node {
  position: relative;
  flex: 1;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  transition: background-color 0.2s, box-shadow 0.2s;
}

.custom-tree-node:hover {
  background-color: #ecf5ff;
  box-shadow: inset 0 0 0 1px #d9ecff;
}

.custom-tree-node.is-path-node {
  background: linear-gradient(135deg, #f7fbff 0%, #eef6ff 100%);
  box-shadow: inset 0 0 0 1px #d8e8ff;
}

.custom-tree-node.is-selected-node {
  background: linear-gradient(135deg, #eef7ff 0%, #e0f0ff 100%);
  box-shadow: inset 0 0 0 1px #9ecbff;
}

.custom-tree-node.is-recently-moved {
  background: linear-gradient(135deg, #f0f9eb 0%, #e7f6df 100%);
  box-shadow: inset 0 0 0 1px #95d475;
}

.node-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.node-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.folder-icon {
  color: #e6a23c;
  font-size: 16px;
}

.node-name {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

:deep(.folder-highlight) {
  padding: 0 2px;
  border-radius: 4px;
  background: #fff3bf;
  color: #7c5500;
}

.node-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-left: 24px;
  font-size: 12px;
  color: #909399;
}

.count-tag {
  margin-left: 4px;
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

.form-tip {
  color: #f56c6c;
  font-size: 12px;
  margin-left: 8px;
}

:deep(.el-tree-node__content) {
  height: auto !important;
  padding: 4px 0 !important;
}

:deep(.el-tree-node__expand-icon) {
  font-size: 16px;
  color: #409eff;
}

:deep(.el-tree-node__children) {
  margin-left: 12px;
  padding-left: 18px;
  border-left: 1px dashed #d7e4f2;
  overflow: visible;
}

:deep(.el-tree-node__content .custom-tree-node::before) {
  content: '';
  position: absolute;
  left: -18px;
  top: 22px;
  width: 12px;
  border-top: 1px dashed #d7e4f2;
}

:deep(.el-tree > .el-tree-node > .el-tree-node__content .custom-tree-node::before) {
  display: none;
}

:deep(.el-tree-node__children) {
  overflow: visible;
}

@media (max-width: 768px) {
  .node-actions {
    opacity: 1;
  }

  .node-meta {
    margin-left: 0;
  }

  .selection-head {
    flex-direction: column;
  }

  .selection-head-actions {
    justify-content: flex-start;
  }

  .selection-progress-grid {
    grid-template-columns: 1fr;
  }
}
</style>
