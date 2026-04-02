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
        <!-- 加入项目放在首位 -->
        <el-menu-item index="/documents/join-project">
          <el-icon><Plus /></el-icon>
          <template #title>
            加入项目
          </template>
        </el-menu-item>

        <el-menu-item index="/documents/list">
          <el-icon><Document /></el-icon>
          <template #title>
            文档列表
          </template>
        </el-menu-item>

        <el-menu-item index="/documents/favorites">
          <el-icon><Star /></el-icon>
          <template #title>
            我的收藏
          </template>
        </el-menu-item>

        <el-menu-item index="/documents/upload">
          <el-icon><Upload /></el-icon>
          <template #title>
            上传文档
          </template>
        </el-menu-item>

        <el-menu-item index="/documents/my">
          <el-icon><User /></el-icon>
          <template #title>
            我的文档
          </template>
        </el-menu-item>

        <el-menu-item index="/documents/applications">
          <el-icon><EditPen /></el-icon>
          <template #title>
            我的申请
          </template>
        </el-menu-item>

        <!-- 团队管理入口 - 项目管理员和超级管理员可见 -->
        <el-menu-item
          v-if="canAccessTeamManage"
          index="/documents/team-manage"
        >
          <el-icon><UserFilled /></el-icon>
          <template #title>
            团队管理
          </template>
        </el-menu-item>

        <!-- 超级管理员入口 -->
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
            :content="teamDisplayText"
            placement="bottom"
            effect="light"
          >
            <el-tag
              type="info"
              size="small"
              class="team-tag"
            >
              团队: {{ teamPreviewText }}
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
                <el-dropdown-item command="logout">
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
  </el-container>
</template>

<script setup lang="ts">
import { ref, computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import {
  Folder,
  Document,
  Upload,
  User,
  EditPen,
  Star,
  Bell,
  Fold,
  Expand,
  ArrowDown,
  Plus,
  Setting,
  UserFilled
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import projectsApi from '@/api/projects'
import teamApi from '@/api/team'
import authApi from '@/api/auth'
import notificationsApi, { type NotificationItem } from '@/api/notifications'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const isCollapse = ref(false)
const teamProjectNames = ref<string[]>([])
const managedProjectCount = ref(0)
const notifications = ref<NotificationItem[]>([])
const unreadCount = ref(0)
let unreadPollingTimer: number | null = null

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
    managedProjectCount.value = 0
    return
  }

  try {
    const [projectsData, managedProjectsData] = await Promise.all([
      projectsApi.list({ page: 1, page_size: 100 }),
      teamApi.getMyManagedProjects()
    ])

    teamProjectNames.value = (projectsData.items || [])
      .filter((project: any) => project.is_member)
      .map((project: any) => project.name)
    managedProjectCount.value = managedProjectsData.items?.length || 0
  } catch {
    teamProjectNames.value = []
    managedProjectCount.value = 0
  }
}

const handleCommand = (command: string) => {
  if (command === 'logout') {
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
</style>
