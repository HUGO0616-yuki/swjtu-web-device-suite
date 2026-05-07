<template>
  <el-container class="document-layout">
    <!-- 侧边栏 -->
    <el-aside
      :width="isCollapse ? '64px' : '240px'"
      class="sidebar"
    >
      <div class="logo">
        <el-icon><Folder /></el-icon>
        <span v-if="!isCollapse">文档中心</span>
      </div>

      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapse"
        :collapse-transition="false"
        router
        class="menu"
      >
        <!-- 1. 加入项目 -->
        <el-menu-item index="/documents/join-project">
          <el-icon><Plus /></el-icon>
          <template #title>
            加入项目
          </template>
        </el-menu-item>

        <!-- 2. 我的团队 -->
        <el-menu-item index="/documents/my-team">
          <el-icon><HomeFilled /></el-icon>
          <template #title>
            我的团队
          </template>
        </el-menu-item>

        <!-- 3. 文档列表 -->
        <el-menu-item index="/documents/list">
          <el-icon><Document /></el-icon>
          <template #title>
            文档列表
          </template>
        </el-menu-item>

        <!-- 4. 上传文档 -->
        <el-menu-item index="/documents/upload">
          <el-icon><Upload /></el-icon>
          <template #title>
            上传文档
          </template>
        </el-menu-item>

        <!-- 4. 个人中心 -->
        <el-menu-item index="/documents/profile">
          <el-icon><User /></el-icon>
          <template #title>
            个人中心
          </template>
        </el-menu-item>

        <!-- 5. 团队管理 - 项目管理员和超级管理员可见 -->
        <el-menu-item
          v-if="canAccessTeamManage"
          index="/documents/team-manage"
        >
          <el-icon><UserFilled /></el-icon>
          <template #title>
            团队管理
          </template>
        </el-menu-item>

        <!-- 6. 管理后台 - 超级管理员 -->
        <el-menu-item
          v-if="authStore.isSuperAdminOrHigher()"
          index="/admin/statistics"
        >
          <el-icon><Setting /></el-icon>
          <template #title>
            管理后台
          </template>
        </el-menu-item>
      </el-menu>

      <div
        class="collapse-btn"
        @click="toggleCollapse"
      >
        <el-icon>
          <Fold v-if="!isCollapse" />
          <Expand v-else />
        </el-icon>
      </div>
    </el-aside>

    <!-- 主内容区 -->
    <el-container>
      <!-- 顶部导航栏 -->
      <el-header class="header">
        <div class="header-left">
          <el-breadcrumb separator="/">
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>

        <div class="header-right">
          <el-tag
            :type="identityTagType"
            size="small"
            class="role-tag"
          >
            {{ identityLabel }}
          </el-tag>
          <el-tooltip
            v-if="teamProjectNames.length > 0"
            :content="teamProjectNames.length > 1 ? `所有团队: ${teamDisplayText}` : teamPreviewText"
            placement="bottom"
            effect="light"
          >
            <el-tag
              type="info"
              size="small"
              class="team-tag"
              style="cursor: pointer"
              @click="myProjects.length > 1 && (teamSwitchDialogVisible = true)"
            >
              团队: {{ teamPreviewText }}
              <el-icon v-if="myProjects.length > 1" style="margin-left: 4px"><SwitchButton /></el-icon>
            </el-tag>
          </el-tooltip>
          <el-tag
            v-else
            type="warning"
            size="small"
            class="team-tag"
          >
            团队: 暂未加入
          </el-tag>

          <el-dropdown
            trigger="click"
            @visible-change="handleNotificationVisibleChange"
          >
            <span class="notification-trigger">
              <el-badge
                :value="unreadCount"
                :hidden="unreadCount === 0"
                type="danger"
              >
                <el-icon><Bell /></el-icon>
              </el-badge>
            </span>
            <template #dropdown>
              <div class="notification-panel">
                <div class="notification-header">
                  <span>通知中心</span>
                  <el-button
                    link
                    size="small"
                    @click="markAllNotificationsRead"
                  >
                    全部已读
                  </el-button>
                </div>
                <div
                  v-if="notifications.length > 0"
                  class="notification-list"
                >
                  <div
                    v-for="notification in notifications"
                    :key="notification.id"
                    class="notification-item"
                    @click="openNotification(notification)"
                  >
                    <div class="notification-title-row">
                      <span class="notification-title">{{ notification.title }}</span>
                      <el-tag
                        v-if="!notification.is_read"
                        type="danger"
                        size="small"
                      >
                        未读
                      </el-tag>
                    </div>
                    <div class="notification-content">
                      {{ notification.content }}
                    </div>
                    <div class="notification-time">
                      {{ formatNotificationTime(notification.created_at) }}
                    </div>
                  </div>
                </div>
                <el-empty
                  v-else
                  description="暂无通知"
                  :image-size="60"
                />
              </div>
            </template>
          </el-dropdown>

          <el-dropdown @command="handleCommand">
            <span class="user-info">
              <el-avatar :size="32">
                {{ authStore.user?.username?.charAt(0)?.toUpperCase() }}
              </el-avatar>
              <span class="username">{{ authStore.user?.nickname || authStore.user?.username }}</span>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">
                  个人信息
                </el-dropdown-item>
                <el-dropdown-item
                  v-if="myProjects.length > 1"
                  command="switch-team"
                >
                  <el-icon><SwitchButton /></el-icon>
                  切换团队
                </el-dropdown-item>
                <el-dropdown-item command="shortcuts" divided>
                  快捷键说明
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <!-- 页面内容 -->
      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>

    <!-- 反馈浮动按钮 -->
    <div class="feedback-fab" @click="feedbackDialogVisible = true">
      <el-tooltip content="意见反馈" placement="left">
        <el-icon :size="20"><EditPen /></el-icon>
      </el-tooltip>
    </div>

    <!-- 反馈对话框 -->
    <el-dialog v-model="feedbackDialogVisible" title="意见反馈" width="480px">
      <el-form :model="feedbackForm" label-width="80px">
        <el-form-item label="类型">
          <el-radio-group v-model="feedbackForm.type">
            <el-radio value="question">问题反馈</el-radio>
            <el-radio value="suggestion">功能建议</el-radio>
            <el-radio value="other">其他</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="内容">
          <el-input
            v-model="feedbackForm.content"
            type="textarea"
            :rows="4"
            placeholder="请描述您遇到的问题或建议（至少5个字）"
          />
        </el-form-item>
        <el-form-item label="联系方式">
          <el-input v-model="feedbackForm.contact" placeholder="选填，方便我们联系您" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="feedbackDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submittingFeedback" @click="handleSubmitFeedback">提交</el-button>
      </template>
    </el-dialog>

    <!-- 团队切换对话框 -->
    <el-dialog v-model="teamSwitchDialogVisible" title="切换团队" width="400px">
      <div class="team-switch-list">
        <div
          v-for="project in myProjects"
          :key="project.id"
          class="team-switch-item"
          :class="{ active: project.id === currentTeamId }"
          @click="handleSwitchTeam(project.id)"
        >
          <el-icon><FolderOpened /></el-icon>
          <span class="team-switch-name">{{ project.name }}</span>
          <el-icon v-if="project.id === currentTeamId" class="team-switch-check"><Check /></el-icon>
        </div>
      </div>
      <el-empty
        v-if="myProjects.length === 0"
        description="暂未加入任何团队"
        :image-size="60"
      />
    </el-dialog>
  </el-container>
</template>

<script setup lang="ts">
import { ref, computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Folder,
  Upload,
  User,
  EditPen,
  Bell,
  Fold,
  Expand,
  ArrowDown,
  Document,
  Plus,
  Setting,
  UserFilled,
  HomeFilled,
  SwitchButton,
  FolderOpened,
  Check
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useKeyboardShortcuts } from '@/composables/useKeyboardShortcuts'
import projectsApi from '@/api/projects'
import feedbackApi from '@/api/feedback'
import teamApi from '@/api/team'
import authApi from '@/api/auth'
import notificationsApi, { type NotificationItem } from '@/api/notifications'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

useKeyboardShortcuts()

const isCollapse = ref(false)
const teamProjectNames = ref<string[]>([])
const myProjects = ref<{ id: number; name: string }[]>([])
const managedProjectCount = ref(0)
const notifications = ref<NotificationItem[]>([])
const unreadCount = ref(0)
let unreadPollingTimer: number | null = null

// 团队切换
const currentTeamId = ref<number | null>(null)
const teamSwitchDialogVisible = ref(false)

// 反馈
const feedbackDialogVisible = ref(false)
const submittingFeedback = ref(false)
const feedbackForm = ref({ type: 'question', content: '', contact: '' })

const activeMenu = computed(() => route.path)
const currentTitle = computed(() => route.meta.title as string || '文档中心')

const canAccessTeamManage = computed(() => {
  return managedProjectCount.value > 0 || authStore.isSuperAdminOrHigher()
})

const identityLabel = computed(() => {
  if (authStore.isRootAdmin) return 'ROOT超级管理员'
  if (authStore.isSuperAdmin) return '超级管理员'
  if (managedProjectCount.value > 0) return '项目管理员'
  if (teamProjectNames.value.length > 0) return '项目成员'
  return '普通用户'
})
const identityTagType = computed(() => {
  if (authStore.isRootAdmin) return 'danger'
  if (authStore.isSuperAdmin) return 'warning'
  if (managedProjectCount.value > 0) return 'success'
  if (teamProjectNames.value.length > 0) return 'info'
  return 'info'
})
const teamDisplayText = computed(() => teamProjectNames.value.join('、'))
const teamPreviewText = computed(() => {
  const currentTeam = myProjects.value.find((p) => p.id === currentTeamId.value)
  if (currentTeam) return currentTeam.name
  if (teamProjectNames.value.length <= 2) return teamProjectNames.value.join('、')
  return `${teamProjectNames.value.slice(0, 2).join('、')} 等${teamProjectNames.value.length}个`
})

const toggleCollapse = () => {
  isCollapse.value = !isCollapse.value
}

const loadNotifications = async () => {
  if (!authStore.isLoggedIn) {
    notifications.value = []
    unreadCount.value = 0
    return
  }

  try {
    const data = await notificationsApi.list()
    notifications.value = data.items || []
    unreadCount.value = data.unread_count || 0
  } catch {
    notifications.value = []
    unreadCount.value = 0
  }
}

const loadUnreadCount = async () => {
  if (!authStore.isLoggedIn) {
    unreadCount.value = 0
    return
  }

  try {
    const data = await notificationsApi.unreadCount()
    unreadCount.value = data.unread_count || 0
  } catch {
    unreadCount.value = 0
  }
}

const handleNotificationVisibleChange = (visible: boolean) => {
  if (visible) {
    loadNotifications()
  }
}

const markAllNotificationsRead = async () => {
  try {
    const data = await notificationsApi.markRead()
    unreadCount.value = data.unread_count || 0
    notifications.value = notifications.value.map((notification) => ({
      ...notification,
      is_read: true
    }))
  } catch {
    // Ignore notification refresh failures in layout.
  }
}

const openNotification = async (notification: NotificationItem) => {
  try {
    if (!notification.is_read) {
      const data = await notificationsApi.markRead(notification.id)
      unreadCount.value = data.unread_count || 0
      notifications.value = notifications.value.map((item) => (
        item.id === notification.id ? { ...item, is_read: true } : item
      ))
    }
  } catch {
    // Ignore notification state sync failures before navigation.
  }

  if (notification.document_id) {
    router.push(`/documents/${notification.document_id}`)
  }
}

const formatNotificationTime = (value: string) => {
  return new Date(value).toLocaleString()
}

const loadSidebarContext = async () => {
  if (!authStore.isLoggedIn) {
    teamProjectNames.value = []
    myProjects.value = []
    managedProjectCount.value = 0
    return
  }

  try {
    const [projectsData, managedProjectsData] = await Promise.all([
      projectsApi.list({ page: 1, page_size: 100 }),
      teamApi.getMyManagedProjects()
    ])

    const memberProjects = (projectsData.items || []).filter((project: any) => project.is_member)
    teamProjectNames.value = memberProjects.map((project: any) => project.name)
    myProjects.value = memberProjects.map((project: any) => ({ id: project.id, name: project.name }))
    managedProjectCount.value = managedProjectsData.items?.length || 0

    // Restore current team from localStorage
    const savedTeamId = localStorage.getItem('current_team_id')
    if (savedTeamId && myProjects.value.some((p) => p.id === Number(savedTeamId))) {
      currentTeamId.value = Number(savedTeamId)
    } else if (myProjects.value.length > 0) {
      currentTeamId.value = myProjects.value[0].id
      localStorage.setItem('current_team_id', String(currentTeamId.value))
    }
  } catch {
    teamProjectNames.value = []
    myProjects.value = []
    managedProjectCount.value = 0
  }
}

const handleCommand = (command: string) => {
  if (command === 'profile') {
    router.push('/documents/profile')
  } else if (command === 'switch-team') {
    teamSwitchDialogVisible.value = true
  } else if (command === 'shortcuts') {
    ElMessage({
      dangerouslyUseHTMLString: true,
      message: `
        <div style="line-height:2">
          <div><b>Ctrl+K</b> 搜索文档</div>
          <div><b>Ctrl+U</b> 上传文档</div>
          <div><b>Ctrl+D</b> 我的文档</div>
          <div><b>Ctrl+F</b> 我的收藏</div>
          <div><b>Esc</b> 关闭弹窗</div>
        </div>
      `,
      duration: 5000,
      type: 'info'
    })
  } else if (command === 'logout') {
    ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      type: 'warning'
    }).then(async () => {
      try {
        await authApi.logout()
      } catch {
        // Best-effort remote logout; always clear local state.
      }
      authStore.logout()
      router.push('/login')
    })
  }
}

const handleSwitchTeam = (projectId: number) => {
  currentTeamId.value = projectId
  localStorage.setItem('current_team_id', String(projectId))
  teamSwitchDialogVisible.value = false
  const teamName = myProjects.value.find((p) => p.id === projectId)?.name
  ElMessage.success(`已切换到团队: ${teamName}`)
  // Navigate to MyTeam to show the selected project
  router.push('/documents/my-team')
}

const handleSubmitFeedback = async () => {
  if (!feedbackForm.value.content || feedbackForm.value.content.trim().length < 5) {
    ElMessage.warning('反馈内容至少5个字符')
    return
  }
  submittingFeedback.value = true
  try {
    await feedbackApi.submit(feedbackForm.value)
    ElMessage.success('感谢您的反馈！')
    feedbackDialogVisible.value = false
    feedbackForm.value = { type: 'question', content: '', contact: '' }
  } catch {
    ElMessage.error('提交失败，请稍后再试')
  } finally {
    submittingFeedback.value = false
  }
}

onMounted(() => {
  loadSidebarContext()
  loadUnreadCount()
  unreadPollingTimer = window.setInterval(() => {
    loadUnreadCount()
  }, 30000)
})

watch(() => route.fullPath, () => {
  loadSidebarContext()
  loadUnreadCount()
})

onBeforeUnmount(() => {
  if (unreadPollingTimer !== null) {
    window.clearInterval(unreadPollingTimer)
    unreadPollingTimer = null
  }
})
</script>

<style scoped>
.document-layout {
  width: 100%;
  height: 100vh;
}

.sidebar {
  background-color: #304156;
  transition: width 0.3s;
}

.logo {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 60px;
  color: #fff;
  font-size: 18px;
  font-weight: 600;
  gap: 8px;
}

.logo .el-icon {
  font-size: 24px;
}

.menu {
  border-right: none;
  height: calc(100% - 120px);
}

.collapse-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 48px;
  color: #fff;
  cursor: pointer;
  transition: background-color 0.3s;
}

.collapse-btn:hover {
  background-color: #263445;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: #fff;
  border-bottom: 1px solid #e6e6e6;
  padding: 0 20px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.notification-trigger {
  display: inline-flex;
  align-items: center;
  cursor: pointer;
  color: #606266;
}

.notification-trigger .el-icon {
  font-size: 20px;
}

.role-tag {
  margin-right: 8px;
}

.team-tag {
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}

.notification-panel {
  width: 320px;
  max-height: 420px;
  padding: 12px;
  box-sizing: border-box;
}

.notification-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.notification-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 340px;
  overflow-y: auto;
}

.notification-item {
  padding: 10px;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  cursor: pointer;
}

.notification-item:hover {
  background-color: #f5f7fa;
}

.notification-title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.notification-title {
  font-weight: 600;
  color: #303133;
}

.notification-content {
  margin-top: 6px;
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
}

.notification-time {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
}

.username {
  font-size: 14px;
  color: #303133;
}

.main-content {
  background-color: #f5f7fa;
  overflow-y: auto;
}

.feedback-fab {
  position: fixed;
  right: 24px;
  bottom: 24px;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background-color: #409EFF;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.4);
  transition: transform 0.2s, background-color 0.2s;
  z-index: 999;
}

.feedback-fab:hover {
  transform: scale(1.1);
  background-color: #66b1ff;
}

/* 团队切换 */
.team-switch-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.team-switch-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  cursor: pointer;
  transition: all 0.2s;
}

.team-switch-item:hover {
  background-color: #f0f7ff;
  border-color: #409eff;
}

.team-switch-item.active {
  background-color: #ecf5ff;
  border-color: #409eff;
}

.team-switch-name {
  flex: 1;
  font-size: 14px;
  color: #303133;
}

.team-switch-check {
  color: #409eff;
  font-size: 16px;
}

/* 响应式 */
@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    z-index: 1000;
    height: 100vh;
  }

  .header-right .role-tag,
  .header-right .team-tag {
    display: none;
  }

  .feedback-fab {
    right: 16px;
    bottom: 16px;
    width: 40px;
    height: 40px;
  }
}
</style>
