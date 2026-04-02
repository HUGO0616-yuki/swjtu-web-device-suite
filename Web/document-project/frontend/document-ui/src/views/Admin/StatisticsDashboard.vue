<template>
  <div class="statistics-dashboard">
    <el-row
      :gutter="20"
      class="overview-cards"
    >
      <!-- 项目统计 -->
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon project-icon">
              <el-icon><Folder /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ overview.projects?.total || 0 }}
              </div>
              <div class="stat-label">
                项目总数
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <span>活跃: {{ overview.projects?.active || 0 }}</span>
            <span>归档: {{ overview.projects?.archived || 0 }}</span>
          </div>
        </el-card>
      </el-col>

      <!-- 成员统计 -->
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon member-icon">
              <el-icon><UserFilled /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ overview.members?.total || 0 }}
              </div>
              <div class="stat-label">
                成员总数
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <el-badge
              :value="overview.members?.pending_requests || 0"
              type="warning"
            >
              <span>待审批申请</span>
            </el-badge>
          </div>
        </el-card>
      </el-col>

      <!-- 文档统计 -->
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon document-icon">
              <el-icon><Document /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ overview.documents?.total || 0 }}
              </div>
              <div class="stat-label">
                文档总数
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <span>待审批: {{ overview.documents?.pending_approval || 0 }}</span>
          </div>
        </el-card>
      </el-col>

      <!-- 存储统计 -->
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon storage-icon">
              <el-icon><Coin /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ formatSize(overview.storage?.used || 0) }}
              </div>
              <div class="stat-label">
                已用存储
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <el-progress
              :percentage="overview.storage?.usage_percentage || 0"
              :color="getProgressColor(overview.storage?.usage_percentage)"
              :stroke-width="6"
            />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 硬盘告警 -->
    <el-card
      v-if="overview.disk_warnings?.length > 0"
      class="warning-card"
    >
      <template #header>
        <div class="card-header">
          <span><el-icon><Warning /></el-icon> 硬盘空间告警</span>
        </div>
      </template>
      <el-alert
        v-for="disk in overview.disk_warnings"
        :key="disk.id"
        :title="`硬盘 ${disk.name} 使用率达到 ${disk.usage_percentage.toFixed(1)}%`"
        type="warning"
        :closable="false"
        show-icon
        class="warning-item"
      >
        <template #default>
          剩余空间: {{ formatSize(disk.free_space) }} / {{ formatSize(disk.total_space) }}
        </template>
      </el-alert>
    </el-card>

    <el-card class="overall-progress-card">
      <template #header>
        <div class="card-header">
          <span>项目总进度</span>
          <el-button
            type="primary"
            size="small"
            @click="refreshProgressSection"
          >
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>

      <div class="overall-progress-content">
        <div class="overall-progress-main">
          <div class="progress-panel progress-panel-primary">
            <div class="progress-panel-head">
              <span class="progress-panel-title">综合审批进度</span>
              <span class="progress-panel-inline-value">
                {{ globalProgress.summary.progress_percentage }}%
              </span>
            </div>
            <div class="overall-progress-label">
              汇总所有活跃项目后的综合审批进度
            </div>
            <el-progress
              :percentage="globalProgress.summary.progress_percentage"
              :color="getProgressColor(globalProgress.summary.progress_percentage)"
              :stroke-width="18"
              class="overall-progress-bar"
            />
          </div>

          <div class="progress-panel progress-panel-secondary">
            <div class="progress-panel-head">
              <span class="progress-panel-title">项目累计进度</span>
              <span class="progress-panel-inline-value">
                {{ projectProgressSummary.totalProgress }}%
              </span>
            </div>
            <div class="overall-progress-label">
              将每个项目进度直接累加，当前平均每个项目 {{ projectProgressSummary.averageProgress }}%
            </div>
            <el-progress
              :percentage="projectProgressSummary.averageProgress"
              :color="getProgressColor(projectProgressSummary.averageProgress)"
              :stroke-width="14"
              class="overall-progress-bar"
            />
            <div class="progress-panel-foot">
              <span>累计 {{ projectProgressSummary.totalProgress }}/{{ projectProgressSummary.maxProgress }}%</span>
              <span>已完成项目 {{ projectProgressSummary.completedProjects }}/{{ projectProgressSummary.projectCount }}</span>
            </div>
          </div>

          <div class="project-breakdown-card">
            <div class="project-breakdown-head">
              <div>
                <div class="project-breakdown-title">
                  项目累计分布
                </div>
                <div class="project-breakdown-subtitle">
                  每一段代表一个项目，填充长度就是该项目完成度
                </div>
              </div>
              <div class="project-breakdown-tools">
                <el-input
                  v-model="projectSearchKeyword"
                  size="small"
                  clearable
                  placeholder="搜索项目"
                  class="project-search-input"
                />
                <el-badge
                  :hidden="activeProjectFilterCount === 0"
                  :value="activeProjectFilterCount"
                  type="primary"
                >
                  <el-badge
                    :hidden="activeProjectFilterCount === 0"
                    :value="activeProjectFilterCount"
                    type="primary"
                  >
                    <el-button
                      size="small"
                      @click="toggleAdvancedProjectFilters"
                    >
                      {{ showAdvancedProjectFilters ? '收起筛选' : '高级筛选' }}
                    </el-button>
                  </el-badge>
                </el-badge>
                <el-tag
                  v-if="displayProjectProgress.length > 0"
                  type="info"
                  effect="plain"
                >
                  {{ displayProjectProgress.length }} 个项目
                </el-tag>
              </div>
            </div>

            <div
              v-if="showAdvancedProjectFilters"
              class="project-advanced-filters"
            >
              <el-radio-group
                v-model="projectStatusFilter"
                size="small"
              >
                <el-radio-button label="all">
                  全部
                </el-radio-button>
                <el-radio-button label="completed">
                  已完成
                </el-radio-button>
                <el-radio-button label="active">
                  推进中
                </el-radio-button>
                <el-radio-button label="risk">
                  待加速
                </el-radio-button>
              </el-radio-group>
              <el-select
                v-model="projectSortBy"
                size="small"
                class="project-sort-select"
              >
                <el-option
                  label="按进度排序"
                  value="progress"
                />
                <el-option
                  label="按项目名排序"
                  value="name"
                />
                <el-option
                  label="按目标量排序"
                  value="target"
                />
              </el-select>
              <el-button
                size="small"
                @click="exportFilteredProjects"
              >
                导出当前结果
              </el-button>
              <el-button
                size="small"
                :disabled="!hasActiveProjectFilters"
                @click="resetProjectFilters"
              >
                清空筛选
              </el-button>
            </div>

            <div class="project-filter-summary">
              <span class="project-filter-summary-text">{{ projectResultSummary }}</span>
              <el-tag
                v-for="item in projectFilterSummaryItems"
                :key="item.key"
                size="small"
                effect="plain"
                closable
                class="project-filter-tag"
                @close="removeProjectFilter(item.key)"
              >
                {{ item.label }}
              </el-tag>
            </div>

            <template v-if="displayProjectProgress.length > 0">
              <div class="project-status-grid">
                <div class="project-status-card is-completed">
                  <span class="project-status-label">已完成</span>
                  <strong class="project-status-value">{{ projectStatusSummary.completed }}</strong>
                  <span class="project-status-note">进度达到 100%</span>
                </div>
                <div class="project-status-card is-active">
                  <span class="project-status-label">推进中</span>
                  <strong class="project-status-value">{{ projectStatusSummary.inProgress }}</strong>
                  <span class="project-status-note">进度在 50%-99%</span>
                </div>
                <div class="project-status-card is-risk">
                  <span class="project-status-label">待加速</span>
                  <strong class="project-status-value">{{ projectStatusSummary.needsAttention }}</strong>
                  <span class="project-status-note">进度低于 50%</span>
                </div>
                <div class="project-status-card is-spread">
                  <span class="project-status-label">进度跨度</span>
                  <strong class="project-status-value">{{ projectProgressSpread }}%</strong>
                  <span class="project-status-note">领先与末位项目差值</span>
                </div>
              </div>

              <div class="project-highlight-grid">
                <div
                  v-if="displayLeadingProject"
                  class="project-highlight-card is-leading"
                >
                  <div class="project-highlight-top">
                    <span class="project-highlight-label">领先项目</span>
                    <el-button
                      link
                      size="small"
                      @click="goToProjectDetail(displayLeadingProject.project_id)"
                    >
                      查看项目
                    </el-button>
                  </div>
                  <strong class="project-highlight-name">{{ displayLeadingProject.project_name }}</strong>
                  <span class="project-highlight-value">{{ displayLeadingProject.progress_percentage }}%</span>
                </div>
                <div
                  v-if="displayTrailingProject"
                  class="project-highlight-card is-trailing"
                >
                  <div class="project-highlight-top">
                    <span class="project-highlight-label">待推进项目</span>
                    <el-button
                      link
                      size="small"
                      @click="goToProjectDetail(displayTrailingProject.project_id)"
                    >
                      查看项目
                    </el-button>
                  </div>
                  <strong class="project-highlight-name">{{ displayTrailingProject.project_name }}</strong>
                  <span class="project-highlight-value">{{ displayTrailingProject.progress_percentage }}%</span>
                </div>
              </div>

              <div class="project-segment-track">
                <div
                  v-for="project in displayProjectProgress"
                  :key="project.project_id"
                  class="project-segment"
                  :title="`${project.project_name} ${project.progress_percentage}%`"
                >
                  <div
                    class="project-segment-fill"
                    :style="{
                      width: `${project.progress_percentage}%`,
                      backgroundColor: getProgressColor(project.progress_percentage)
                    }"
                  />
                </div>
              </div>

              <div class="project-breakdown-list">
                <div
                  v-for="project in displayProjectProgress"
                  :key="project.project_id"
                  class="project-breakdown-item"
                >
                  <div class="project-breakdown-row">
                    <button
                      type="button"
                      class="project-breakdown-link"
                      @click="goToProjectDetail(project.project_id)"
                    >
                      {{ project.project_name }}
                    </button>
                    <span class="project-breakdown-value">{{ project.progress_percentage }}%</span>
                  </div>
                  <el-progress
                    :percentage="project.progress_percentage"
                    :color="getProgressColor(project.progress_percentage)"
                    :stroke-width="10"
                  />
                  <div class="project-breakdown-meta">
                    <span>{{ project.approved_count }}/{{ project.target_count }} 已审批</span>
                    <span>{{ project.current_count }} 当前文档</span>
                  </div>
                  <div class="project-breakdown-actions">
                    <el-button
                      link
                      size="small"
                      @click="goToProjectDetail(project.project_id)"
                    >
                      打开项目详情
                    </el-button>
                  </div>
                </div>
              </div>
            </template>

            <div
              v-else
              class="project-empty-state"
            >
              <el-empty
                :description="globalProgress.projects.length > 0 ? '当前筛选条件下无项目' : '暂无项目进度数据'"
                :image-size="60"
              />
              <el-button
                v-if="globalProgress.projects.length > 0 && hasActiveProjectFilters"
                type="primary"
                plain
                size="small"
                @click="resetProjectFilters"
              >
                恢复全部项目
              </el-button>
            </div>
          </div>
        </div>

        <div class="overall-progress-metrics">
          <div class="metric-item">
            <span class="metric-label">项目数</span>
            <span class="metric-value">{{ globalProgress.summary.project_count }}</span>
          </div>
          <div class="metric-item">
            <span class="metric-label">已审批 / 目标</span>
            <span class="metric-value">
              {{ globalProgress.summary.total_approved }}/{{ globalProgress.summary.total_target }}
            </span>
          </div>
          <div class="metric-item">
            <span class="metric-label">当前文档 / 容量</span>
            <span class="metric-value">
              {{ globalProgress.summary.total_current }}/{{ globalProgress.summary.total_capacity }}
            </span>
          </div>
          <div class="metric-item">
            <span class="metric-label">容量使用率</span>
            <span class="metric-value">{{ globalProgress.summary.capacity_percentage }}%</span>
          </div>
          <div class="metric-item">
            <span class="metric-label">累计项目进度</span>
            <span class="metric-value">{{ projectProgressSummary.totalProgress }}%</span>
          </div>
          <div class="metric-item">
            <span class="metric-label">平均项目进度</span>
            <span class="metric-value">{{ projectProgressSummary.averageProgress }}%</span>
          </div>
        </div>
      </div>
    </el-card>

    <!-- 文件夹层级统计 -->
    <el-card class="folder-hierarchy-card">
      <template #header>
        <div class="card-header">
          <span>文件夹层级统计</span>
          <div class="header-actions">
            <el-switch
              v-model="expandAllFolders"
              active-text="全部展开"
              inactive-text="全部折叠"
              @change="handleExpandChange"
            />
            <el-button
              type="primary"
              size="small"
              @click="refreshFolderHierarchy"
            >
              <el-icon><Refresh /></el-icon> 刷新
            </el-button>
          </div>
        </div>
      </template>

      <div
        v-if="folderHierarchy.projects.length === 0"
        class="empty-folder"
      >
        <el-empty description="暂无文件夹数据" />
      </div>

      <el-collapse
        v-else
        v-model="activeProjectCollapse"
        class="folder-collapse"
      >
        <el-collapse-item
          v-for="project in folderHierarchy.projects"
          :key="project.project_id"
          :name="project.project_id"
        >
          <template #title>
            <div class="project-title">
              <el-icon><Folder /></el-icon>
              <span class="project-name">{{ project.project_name }}</span>
              <div class="project-summary">
                <el-tag
                  size="small"
                  type="success"
                >
                  进度: {{ project.summary.progress_percentage }}%
                </el-tag>
                <el-tag
                  size="small"
                  :type="project.summary.capacity_percentage > 80 ? 'danger' : 'info'"
                >
                  容量: {{ project.summary.capacity_percentage }}%
                </el-tag>
                <span class="summary-text">
                  {{ project.summary.total_approved }}/{{ project.summary.total_target }} 已审批
                </span>
              </div>
            </div>
          </template>

          <el-tree
            v-if="project.folders.length > 0"
            :ref="(el: any) => setTreeRef(project.project_id, el)"
            :data="project.folders"
            :props="treeProps"
            node-key="id"
            :default-expand-all="expandAllFolders"
            :expand-on-click-node="false"
            class="folder-tree"
          >
            <template #default="{ data }">
              <div class="folder-node">
                <span class="folder-name">
                  <el-icon v-if="data.children?.length"><FolderOpened /></el-icon>
                  <el-icon v-else><Document /></el-icon>
                  {{ data.name }}
                </span>
                <div class="folder-stats">
                  <el-progress
                    :percentage="data.progress_percentage"
                    :color="getProgressColor(data.progress_percentage)"
                    :stroke-width="6"
                    class="folder-progress"
                  />
                  <span class="folder-count">
                    {{ data.current_approved_count }}/{{ data.target_count }} 审批
                  </span>
                  <span class="folder-capacity">
                    {{ data.current_total_count }}/{{ data.cap_count }} 容量
                  </span>
                </div>
              </div>
            </template>
          </el-tree>
          <el-empty
            v-else
            description="该项目暂无文件夹"
            :image-size="60"
          />
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <!-- 热门文档 -->
    <el-card class="popular-docs-card">
      <template #header>
        <div class="card-header">
          <span>热门文档排行</span>
          <el-select
            v-model="popularDays"
            size="small"
            @change="loadPopularDocs"
          >
            <el-option
              label="最近7天"
              :value="7"
            />
            <el-option
              label="最近14天"
              :value="14"
            />
            <el-option
              label="最近30天"
              :value="30"
            />
          </el-select>
        </div>
      </template>
      <el-table
        :data="popularDocs"
        stripe
        style="width: 100%"
      >
        <el-table-column
          type="index"
          label="排名"
          width="60"
        />
        <el-table-column
          prop="title"
          label="文档标题"
          min-width="200"
        />
        <el-table-column
          prop="file_name"
          label="文件名"
          min-width="150"
        />
        <el-table-column
          prop="view_count"
          label="浏览量"
          width="100"
        />
        <el-table-column
          prop="download_count"
          label="下载量"
          width="100"
        />
        <el-table-column
          prop="score"
          label="热度"
          width="100"
        >
          <template #default="{ row }">
            <el-tag :type="row.score > 50 ? 'danger' : row.score > 20 ? 'warning' : 'info'">
              {{ row.score }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 存储空间监控 -->
    <el-card class="storage-card">
      <template #header>
        <div class="card-header">
          <span>存储空间监控</span>
          <el-button
            type="primary"
            size="small"
            @click="loadStorageData"
          >
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>
      <el-table
        :data="storageData.disks"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="name"
          label="硬盘名称"
          width="150"
        />
        <el-table-column
          prop="mount_path"
          label="挂载路径"
          min-width="200"
        />
        <el-table-column
          label="使用情况"
          width="300"
        >
          <template #default="{ row }">
            <div class="storage-progress">
              <el-progress
                :percentage="row.usage_percentage"
                :color="getProgressColor(row.usage_percentage)"
                :stroke-width="12"
              />
              <span class="storage-text">
                {{ formatSize(row.used_space) }} / {{ formatSize(row.total_space) }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column
          prop="project_count"
          label="项目数"
          width="100"
        />
        <el-table-column
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? '正常' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="120"
        >
          <template #default>
            <el-button
              type="primary"
              link
              size="small"
              @click="goToDiskManagement"
            >
              管理
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card class="logs-card">
      <template #header>
        <div class="card-header">
          <span>操作日志</span>
          <div class="header-actions">
            <el-select
              v-model="logAction"
              size="small"
              clearable
              placeholder="操作类型"
              @change="loadLogs"
            >
              <el-option
                label="上传"
                value="document_upload"
              />
              <el-option
                label="浏览"
                value="document_view"
              />
              <el-option
                label="下载"
                value="document_download"
              />
              <el-option
                label="提交审批"
                value="document_submit"
              />
              <el-option
                label="审批通过"
                value="document_approve"
              />
              <el-option
                label="驳回"
                value="document_reject"
              />
              <el-option
                label="重新提交"
                value="document_resubmit"
              />
            </el-select>
            <el-button
              type="primary"
              size="small"
              @click="loadLogs"
            >
              <el-icon><Refresh /></el-icon> 刷新
            </el-button>
          </div>
        </div>
      </template>
      <el-table
        :data="operationLogs.items"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="created_at"
          label="时间"
          width="180"
        >
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column
          prop="action"
          label="操作"
          width="160"
        >
          <template #default="{ row }">
            {{ getLogActionText(row.action) }}
          </template>
        </el-table-column>
        <el-table-column
          prop="resource_name"
          label="对象"
          min-width="200"
        />
        <el-table-column
          prop="user_id"
          label="用户ID"
          width="100"
        />
        <el-table-column
          label="详情"
          min-width="260"
        >
          <template #default="{ row }">
            {{ formatLogDetails(row.details) }}
          </template>
        </el-table-column>
      </el-table>
      <div
        v-if="operationLogs.total > 0"
        class="pagination-bar"
      >
        <el-pagination
          v-model:current-page="logsPage"
          v-model:page-size="logsPageSize"
          :page-sizes="[10, 20, 50]"
          :total="operationLogs.total"
          layout="total, sizes, prev, pager, next"
          @size-change="loadLogs"
          @current-change="loadLogs"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Folder,
  FolderOpened,
  UserFilled,
  Document,
  Coin,
  Warning,
  Refresh
} from '@element-plus/icons-vue'
import statisticsApi from '@/api/statistics'
import type {
  OverviewStatistics,
  PopularDocument,
  StorageStatistics,
  FolderHierarchyStatistics,
  OperationLogsResponse,
  GlobalProgressStatistics
} from '@/api/statistics'

const router = useRouter()
const PROJECT_VIEW_STATE_KEY = 'statistics_dashboard_project_filters_v1'

// 数据
const overview = ref<OverviewStatistics>({
  projects: { total: 0, active: 0, archived: 0 },
  members: { total: 0, pending_requests: 0 },
  documents: { total: 0, pending_approval: 0, approved: 0 },
  storage: { total: 0, used: 0, free: 0, usage_percentage: 0 },
  disk_warnings: [],
  updated_at: ''
})

const popularDocs = ref<PopularDocument[]>([])
const popularDays = ref(7)
const projectSortBy = ref<'progress' | 'name' | 'target'>('progress')
const projectStatusFilter = ref<'all' | 'completed' | 'active' | 'risk'>('all')
const projectSearchKeyword = ref('')
const showAdvancedProjectFilters = ref(false)

const storageData = ref<StorageStatistics>({
  disks: [],
  summary: {
    total_disks: 0,
    active_disks: 0,
    warning_disks: 0,
    total_space: 0,
    used_space: 0,
    free_space: 0,
    usage_percentage: 0
  }
})
const globalProgress = ref<GlobalProgressStatistics>({
  summary: {
    project_count: 0,
    total_target: 0,
    total_approved: 0,
    total_current: 0,
    total_capacity: 0,
    progress_percentage: 0,
    capacity_percentage: 0
  },
  projects: []
})

const roundValue = (value: number, precision: number = 2) => Number(value.toFixed(precision))

const projectProgressSummary = computed(() => {
  const projectCount = globalProgress.value.projects.length
  const totalProgress = roundValue(
    globalProgress.value.projects.reduce((sum, project) => sum + project.progress_percentage, 0)
  )
  const averageProgress = projectCount > 0 ? roundValue(totalProgress / projectCount) : 0
  const maxProgress = projectCount * 100
  const completedProjects = globalProgress.value.projects.filter(
    project => project.progress_percentage >= 100
  ).length

  return {
    projectCount,
    totalProgress,
    averageProgress,
    maxProgress,
    completedProjects
  }
})

const sortedProjectProgress = computed(() => (
  [...globalProgress.value.projects].sort((a, b) => {
    if (projectSortBy.value === 'name') {
      return a.project_name.localeCompare(b.project_name, 'zh-CN')
    }
    if (projectSortBy.value === 'target') {
      return b.target_count - a.target_count || b.progress_percentage - a.progress_percentage
    }
    return b.progress_percentage - a.progress_percentage || b.target_count - a.target_count
  })
))

const displayProjectProgress = computed(() => {
  const keyword = projectSearchKeyword.value.trim().toLowerCase()

  return sortedProjectProgress.value.filter((project) => {
    if (projectStatusFilter.value === 'completed' && project.progress_percentage < 100) return false
    if (projectStatusFilter.value === 'active') {
      if (project.progress_percentage < 50 || project.progress_percentage >= 100) return false
    }
    if (projectStatusFilter.value === 'risk' && project.progress_percentage >= 50) return false
    if (keyword && !project.project_name.toLowerCase().includes(keyword)) return false
    return true
  })
})

const hasActiveProjectFilters = computed(() => (
  projectSortBy.value !== 'progress' ||
  projectStatusFilter.value !== 'all' ||
  projectSearchKeyword.value.trim() !== ''
))

const projectFilterSummaryItems = computed(() => {
  const items: Array<{ key: 'status' | 'sort' | 'search'; label: string }> = []

  if (projectStatusFilter.value !== 'all') {
    const statusLabelMap = {
      completed: '已完成',
      active: '推进中',
      risk: '待加速'
    } as const
    items.push({
      key: 'status',
      label: `状态：${statusLabelMap[projectStatusFilter.value as 'completed' | 'active' | 'risk']}`
    })
  }

  if (projectSortBy.value !== 'progress') {
    const sortLabelMap = {
      name: '按项目名排序',
      target: '按目标量排序'
    } as const
    items.push({
      key: 'sort',
      label: `排序：${sortLabelMap[projectSortBy.value as 'name' | 'target']}`
    })
  }

  if (projectSearchKeyword.value.trim()) {
    items.push({
      key: 'search',
      label: `搜索：${projectSearchKeyword.value.trim()}`
    })
  }

  return items
})

const activeProjectFilterCount = computed(() => projectFilterSummaryItems.value.length)

const projectResultSummary = computed(() => {
  const total = globalProgress.value.projects.length
  const visible = displayProjectProgress.value.length
  const hidden = Math.max(0, total - visible)
  const filterCount = activeProjectFilterCount.value

  if (total === 0) return '暂无项目数据'
  if (hidden === 0) {
    return filterCount > 0
      ? `当前显示全部 ${visible} 个项目，已启用 ${filterCount} 个筛选条件`
      : `当前显示全部 ${visible} 个项目`
  }
  return filterCount > 0
    ? `当前显示 ${visible}/${total} 个项目，已隐藏 ${hidden} 个，启用 ${filterCount} 个筛选条件`
    : `当前显示 ${visible}/${total} 个项目，已隐藏 ${hidden} 个`
})

const leadingProject = computed(() => sortedProjectProgress.value[0] || null)

const trailingProject = computed(() => (
  sortedProjectProgress.value.length > 0
    ? sortedProjectProgress.value[sortedProjectProgress.value.length - 1]
    : null
))

const displayLeadingProject = computed(() => displayProjectProgress.value[0] || null)

const displayTrailingProject = computed(() => (
  displayProjectProgress.value.length > 0
    ? displayProjectProgress.value[displayProjectProgress.value.length - 1]
    : null
))

const projectStatusSummary = computed(() => {
  const completed = sortedProjectProgress.value.filter(project => project.progress_percentage >= 100).length
  const inProgress = sortedProjectProgress.value.filter(
    project => project.progress_percentage >= 50 && project.progress_percentage < 100
  ).length
  const needsAttention = sortedProjectProgress.value.filter(project => project.progress_percentage < 50).length

  return {
    completed,
    inProgress,
    needsAttention
  }
})

const projectProgressSpread = computed(() => {
  if (!leadingProject.value || !trailingProject.value) return 0
  return roundValue(leadingProject.value.progress_percentage - trailingProject.value.progress_percentage)
})

const getProjectStatusText = (progress: number) => {
  if (progress >= 100) return '已完成'
  if (progress >= 50) return '推进中'
  return '待加速'
}

// 文件夹层级数据
const folderHierarchy = ref<FolderHierarchyStatistics>({ projects: [] })
const activeProjectCollapse = ref<number[]>([])
const expandAllFolders = ref(true)
const treeRefs = ref<Record<number, any>>({})
const treeProps = {
  children: 'children',
  label: 'name'
}
const logAction = ref('')
const logsPage = ref(1)
const logsPageSize = ref(10)
const operationLogs = ref<OperationLogsResponse>({
  items: [],
  total: 0,
  page: 1,
  page_size: 10
})

// 加载数据
const loadOverview = async () => {
  try {
    const data = await statisticsApi.getOverview()
    overview.value = data
  } catch (error) {
    ElMessage.error('加载统计数据失败')
  }
}

const loadPopularDocs = async () => {
  try {
    const data = await statisticsApi.getPopularDocuments({ days: popularDays.value, limit: 10 })
    popularDocs.value = data.items
  } catch (error) {
    ElMessage.error('加载热门文档失败')
  }
}

const loadStorageData = async () => {
  try {
    const data = await statisticsApi.getStorage()
    storageData.value = data
  } catch (error) {
    ElMessage.error('加载存储数据失败')
  }
}

const loadGlobalProgress = async () => {
  try {
    const data = await statisticsApi.getGlobalProgress()
    globalProgress.value = data
  } catch (error) {
    ElMessage.error('加载项目总进度失败')
  }
}

const loadFolderHierarchy = async () => {
  try {
    const data = await statisticsApi.getFolderHierarchy()
    folderHierarchy.value = data
    // 默认展开第一个项目
    if (data.projects.length > 0) {
      activeProjectCollapse.value = [data.projects[0].project_id]
    }
  } catch (error) {
    ElMessage.error('加载文件夹层级数据失败')
  }
}

const refreshProgressSection = () => {
  loadGlobalProgress()
}

const refreshFolderHierarchy = () => {
  loadGlobalProgress()
  loadFolderHierarchy()
}

const loadLogs = async () => {
  try {
    const data = await statisticsApi.getLogs({
      action: logAction.value || undefined,
      page: logsPage.value,
      page_size: logsPageSize.value
    })
    operationLogs.value = data
  } catch (error) {
    ElMessage.error('加载操作日志失败')
  }
}

// 设置树组件引用
const setTreeRef = (projectId: number, el: any) => {
  if (el) {
    treeRefs.value[projectId] = el
  }
}

// 处理展开/折叠切换
const handleExpandChange = (expand: boolean) => {
  Object.values(treeRefs.value).forEach(treeRef => {
    if (treeRef) {
      if (expand) {
        // 展开所有节点
        const nodes = treeRef.store?.nodesMap || {}
        Object.keys(nodes).forEach(key => {
          nodes[key].expanded = true
        })
      } else {
        // 折叠所有节点
        const nodes = treeRef.store?.nodesMap || {}
        Object.keys(nodes).forEach(key => {
          nodes[key].expanded = false
        })
      }
    }
  })
}

// 工具函数
const formatSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const formatDateTime = (value: string) => new Date(value).toLocaleString()

const getProgressColor = (percentage: number): string => {
  if (percentage >= 90) return '#f56c6c'
  if (percentage >= 80) return '#e6a23c'
  return '#67c23a'
}

const getLogActionText = (action: string) => {
  const map: Record<string, string> = {
    auth_login_success: '登录成功',
    auth_login_failed: '登录失败',
    auth_login_locked: '账户锁定',
    auth_register_success: '注册成功',
    auth_logout: '退出登录',
    password_reset_requested: '发起密码重置',
    password_reset_completed: '完成密码重置',
    password_change_completed: '修改密码',
    document_upload: '上传文档',
    document_view: '浏览文档',
    document_preview: '预览文档',
    document_download: '下载文档',
    document_submit: '提交审批',
    document_approve: '审批通过',
    document_reject: '驳回文档',
    document_resubmit: '重新提交',
    document_update: '更新文档',
    document_delete: '删除文档',
    document_backup: '备份文档',
    document_backup_batch: '批量备份文档',
    document_restore: '恢复文档',
    project_create: '创建项目',
    project_update: '更新项目',
    project_delete: '删除项目',
    project_status_update: '更新项目状态',
    project_migrate: '迁移项目',
    member_request_create: '提交加入申请',
    member_request_approve: '批准加入申请',
    member_request_reject: '拒绝加入申请',
    member_request_batch_review: '批量审批成员申请',
    project_member_add: '添加项目成员',
    project_member_remove: '移除项目成员',
    project_member_move: '移动项目成员',
    project_member_role_update: '修改成员角色',
    disk_create: '新增硬盘',
    disk_update: '更新硬盘',
    disk_disable: '停用硬盘',
    disk_delete: '删除硬盘',
    folder_create: '创建文件夹',
    folder_update: '更新文件夹',
    folder_reorder: '调整文件夹顺序',
    folder_delete: '删除文件夹'
  }
  return map[action] || action
}

const formatLogDetails = (details?: Record<string, any>) => {
  if (!details) return '-'
  return Object.entries(details)
    .filter(([, value]) => value !== null && value !== undefined && value !== '')
    .map(([key, value]) => `${key}: ${value}`)
    .join(' | ') || '-'
}

const goToDiskManagement = () => {
  router.push('/admin/disks')
}

const goToProjectDetail = (projectId: number) => {
  router.push({
    name: 'ProjectDetail',
    params: { id: projectId }
  })
}

const persistProjectViewState = () => {
  try {
    localStorage.setItem(PROJECT_VIEW_STATE_KEY, JSON.stringify({
      sortBy: projectSortBy.value,
      statusFilter: projectStatusFilter.value,
      searchKeyword: projectSearchKeyword.value,
      showAdvanced: showAdvancedProjectFilters.value
    }))
  } catch (error) {
    console.warn('保存统计筛选状态失败:', error)
  }
}

const restoreProjectViewState = () => {
  try {
    const rawState = localStorage.getItem(PROJECT_VIEW_STATE_KEY)
    if (!rawState) return

    const parsedState = JSON.parse(rawState) as {
      sortBy?: 'progress' | 'name' | 'target'
      statusFilter?: 'all' | 'completed' | 'active' | 'risk'
      searchKeyword?: string
      showAdvanced?: boolean
    }

    if (parsedState.sortBy && ['progress', 'name', 'target'].includes(parsedState.sortBy)) {
      projectSortBy.value = parsedState.sortBy
    }
    if (parsedState.statusFilter && ['all', 'completed', 'active', 'risk'].includes(parsedState.statusFilter)) {
      projectStatusFilter.value = parsedState.statusFilter
    }
    if (typeof parsedState.searchKeyword === 'string') {
      projectSearchKeyword.value = parsedState.searchKeyword
    }
    if (typeof parsedState.showAdvanced === 'boolean') {
      showAdvancedProjectFilters.value = parsedState.showAdvanced
    }
  } catch (error) {
    console.warn('恢复统计筛选状态失败:', error)
    localStorage.removeItem(PROJECT_VIEW_STATE_KEY)
  }
}

const resetProjectFilters = () => {
  projectSortBy.value = 'progress'
  projectStatusFilter.value = 'all'
  projectSearchKeyword.value = ''
}

const removeProjectFilter = (key: 'status' | 'sort' | 'search') => {
  if (key === 'status') {
    projectStatusFilter.value = 'all'
    return
  }

  if (key === 'sort') {
    projectSortBy.value = 'progress'
    return
  }

  projectSearchKeyword.value = ''
}

const toggleAdvancedProjectFilters = () => {
  showAdvancedProjectFilters.value = !showAdvancedProjectFilters.value
}

const exportFilteredProjects = () => {
  if (displayProjectProgress.value.length === 0) {
    ElMessage.warning('当前没有可导出的项目')
    return
  }

  const headers = ['项目ID', '项目名称', '进度状态', '进度(%)', '目标数量', '已审批数量', '当前文档数']
  const rows = displayProjectProgress.value.map(project => ([
    project.project_id,
    project.project_name,
    getProjectStatusText(project.progress_percentage),
    project.progress_percentage,
    project.target_count,
    project.approved_count,
    project.current_count
  ]))

  const escapeCsvCell = (value: string | number) => {
    const text = String(value)
    if (text.includes(',') || text.includes('"') || text.includes('\n')) {
      return `"${text.replace(/"/g, '""')}"`
    }
    return text
  }

  const summaryRows = [
    ['筛选状态', projectStatusFilter.value],
    ['排序方式', projectSortBy.value],
    ['搜索关键词', projectSearchKeyword.value || '-'],
    ['导出项目数', displayProjectProgress.value.length]
  ]

  const csvContent = [
    ...summaryRows.map(row => row.map(escapeCsvCell).join(',')),
    '',
    headers.map(escapeCsvCell).join(','),
    ...rows.map(row => row.map(escapeCsvCell).join(','))
  ].join('\n')

  const blob = new Blob([`\uFEFF${csvContent}`], { type: 'text/csv;charset=utf-8;' })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  const date = new Date()
  const timestamp = [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
    String(date.getHours()).padStart(2, '0'),
    String(date.getMinutes()).padStart(2, '0')
  ].join('')
  link.href = url
  link.download = `project-progress-${timestamp}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
  ElMessage.success('已导出当前筛选结果')
}

// 初始化
onMounted(() => {
  restoreProjectViewState()
  loadOverview()
  loadPopularDocs()
  loadStorageData()
  loadGlobalProgress()
  loadFolderHierarchy()
  loadLogs()
})

watch([projectSortBy, projectStatusFilter, projectSearchKeyword, showAdvancedProjectFilters], () => {
  persistProjectViewState()
})

watch(hasActiveProjectFilters, (active) => {
  if (!active) {
    showAdvancedProjectFilters.value = false
  }
})
</script>

<style scoped>
.statistics-dashboard {
  padding: 20px;
}

.overview-cards {
  margin-bottom: 20px;
}

.stat-card {
  height: 140px;
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  color: #fff;
}

.project-icon {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.member-icon {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
}

.document-icon {
  background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
}

.storage-icon {
  background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 4px;
}

.stat-footer {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
  font-size: 13px;
  color: #909399;
  display: flex;
  justify-content: space-between;
}

.warning-card {
  margin-bottom: 20px;
}

.overall-progress-card {
  margin-bottom: 20px;
}

.warning-item {
  margin-bottom: 10px;
}

.warning-item:last-child {
  margin-bottom: 0;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header .el-icon {
  margin-right: 6px;
}

.popular-docs-card,
.storage-card,
.logs-card,
.folder-hierarchy-card {
  margin-bottom: 20px;
}

.overall-progress-content {
  display: grid;
  grid-template-columns: minmax(280px, 2fr) minmax(320px, 1fr);
  gap: 24px;
  align-items: center;
}

.overall-progress-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.progress-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 20px;
  border-radius: 16px;
}

.progress-panel-primary {
  background: linear-gradient(135deg, #f8fbff 0%, #eef5ff 100%);
}

.progress-panel-secondary {
  background: linear-gradient(135deg, #f7fcf7 0%, #edf8f0 100%);
  border: 1px solid #d8eadc;
}

.progress-panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.progress-panel-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.progress-panel-inline-value {
  font-size: 30px;
  font-weight: 700;
  color: #303133;
  white-space: nowrap;
}

.overall-progress-value {
  font-size: 36px;
  font-weight: 700;
  color: #303133;
}

.overall-progress-label {
  font-size: 14px;
  color: #909399;
}

.overall-progress-bar {
  max-width: 720px;
}

.progress-panel-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 12px;
  color: #909399;
  flex-wrap: wrap;
}

.project-breakdown-card {
  padding: 20px;
  border-radius: 16px;
  background: #fff;
  border: 1px solid #ebeef5;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.project-breakdown-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.project-breakdown-tools {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

.project-advanced-filters {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px;
  border-radius: 12px;
  background: #f8fafc;
  border: 1px solid #edf2f7;
}

.project-filter-summary {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: 12px;
  background: #f8fafc;
  border: 1px solid #edf2f7;
}

.project-filter-summary-text {
  font-size: 13px;
  color: #606266;
}

.project-filter-tag {
  margin: 0;
}

.project-empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.project-search-input {
  width: 180px;
}

.project-sort-select {
  width: 140px;
}

.project-breakdown-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.project-breakdown-subtitle {
  margin-top: 4px;
  font-size: 13px;
  color: #909399;
}

.project-segment-track {
  display: flex;
  align-items: stretch;
  gap: 6px;
  min-height: 28px;
}

.project-status-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(130px, 1fr));
  gap: 12px;
}

.project-status-card {
  padding: 14px 16px;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.project-status-card.is-completed {
  background: linear-gradient(135deg, #eef9f1 0%, #e6f7ea 100%);
  border: 1px solid #d1ead9;
}

.project-status-card.is-active {
  background: linear-gradient(135deg, #eef5ff 0%, #e5f0ff 100%);
  border: 1px solid #d5e5ff;
}

.project-status-card.is-risk {
  background: linear-gradient(135deg, #fff8ed 0%, #fff1dd 100%);
  border: 1px solid #f1dec1;
}

.project-status-card.is-spread {
  background: linear-gradient(135deg, #f7f8fa 0%, #f1f3f5 100%);
  border: 1px solid #e4e7ed;
}

.project-status-label {
  font-size: 12px;
  color: #909399;
}

.project-status-value {
  font-size: 24px;
  font-weight: 700;
  color: #303133;
}

.project-status-note {
  font-size: 12px;
  color: #909399;
}

.project-highlight-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(180px, 1fr));
  gap: 12px;
}

.project-highlight-card {
  padding: 14px 16px;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.project-highlight-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.project-highlight-card.is-leading {
  background: linear-gradient(135deg, #eef9f1 0%, #e4f6ea 100%);
  border: 1px solid #cfe9d8;
}

.project-highlight-card.is-trailing {
  background: linear-gradient(135deg, #fff8ed 0%, #fff1dd 100%);
  border: 1px solid #f2dcc0;
}

.project-highlight-label {
  font-size: 12px;
  color: #909399;
}

.project-highlight-name {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.project-highlight-value {
  font-size: 24px;
  font-weight: 700;
  color: #303133;
}

.project-segment {
  flex: 1 1 0;
  position: relative;
  min-width: 28px;
  border-radius: 999px;
  background: #f2f6fc;
  overflow: hidden;
}

.project-segment-fill {
  height: 100%;
  min-width: 4px;
  border-radius: inherit;
  transition: width 0.25s ease;
}

.project-breakdown-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(220px, 1fr));
  gap: 12px;
}

.project-breakdown-item {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f8fafc;
  border: 1px solid #edf2f7;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.project-breakdown-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.project-breakdown-name {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.project-breakdown-link {
  padding: 0;
  border: none;
  background: transparent;
  color: #303133;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
}

.project-breakdown-link:hover {
  color: #409eff;
}

.project-breakdown-value {
  font-size: 16px;
  font-weight: 700;
  color: #303133;
  white-space: nowrap;
}

.project-breakdown-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #909399;
}

.project-breakdown-actions {
  display: flex;
  justify-content: flex-end;
}

.overall-progress-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(120px, 1fr));
  gap: 12px;
}

.metric-item {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f5f7fa;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.metric-label {
  font-size: 12px;
  color: #909399;
}

.metric-value {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.folder-collapse {
  border: none;
}

.project-title {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.project-title .el-icon {
  color: #409eff;
}

.project-name {
  font-weight: 500;
  color: #303133;
}

.project-summary {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
}

.summary-text {
  font-size: 12px;
  color: #909399;
}

.folder-tree {
  background: transparent;
}

.folder-node {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex: 1;
  padding-right: 8px;
}

.folder-name {
  display: flex;
  align-items: center;
  gap: 4px;
}

.folder-name .el-icon {
  color: #e6a23c;
}

.folder-stats {
  display: flex;
  align-items: center;
  gap: 12px;
}

.folder-progress {
  width: 100px;
}

.folder-count,
.folder-capacity {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
}

.empty-folder {
  padding: 20px;
}

.storage-progress {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.storage-text {
  font-size: 12px;
  color: #909399;
}

.pagination-bar {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 1200px) {
  .overall-progress-content {
    grid-template-columns: 1fr;
  }

  .project-breakdown-list {
    grid-template-columns: 1fr;
  }

  .project-breakdown-tools {
    justify-content: flex-start;
  }

  .project-advanced-filters {
    align-items: flex-start;
  }

  .project-filter-summary {
    align-items: flex-start;
  }

  .project-status-grid {
    grid-template-columns: repeat(2, minmax(140px, 1fr));
  }

  .project-highlight-grid {
    grid-template-columns: 1fr;
  }
}
</style>
