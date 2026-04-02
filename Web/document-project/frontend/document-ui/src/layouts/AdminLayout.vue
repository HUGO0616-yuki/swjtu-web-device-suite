<template>
  <el-container class="admin-layout">
    <!-- 侧边栏 -->
    <el-aside
      :width="isCollapse ? '64px' : '240px'"
      class="sidebar"
    >
      <div class="logo">
        <el-icon><Setting /></el-icon>
        <span v-if="!isCollapse">管理后台</span>
      </div>

      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapse"
        :collapse-transition="false"
        router
        class="menu"
      >
        <el-menu-item index="/admin/statistics">
          <el-icon><DataAnalysis /></el-icon>
          <template #title>
            统计监控
          </template>
        </el-menu-item>

        <el-menu-item index="/admin/projects">
          <el-icon><Folder /></el-icon>
          <template #title>
            项目管理
          </template>
        </el-menu-item>

        <el-menu-item index="/admin/members">
          <el-icon><UserFilled /></el-icon>
          <template #title>
            成员管理
          </template>
        </el-menu-item>

        <el-menu-item index="/admin/templates">
          <el-icon><Files /></el-icon>
          <template #title>
            模板管理
          </template>
        </el-menu-item>

        <el-menu-item index="/admin/disks">
          <el-icon><Coin /></el-icon>
          <template #title>
            硬盘管理
          </template>
        </el-menu-item>

        <el-menu-item index="/admin/backups">
          <el-icon><FolderOpened /></el-icon>
          <template #title>
            备份中心
          </template>
        </el-menu-item>

        <el-menu-item index="/admin/folders">
          <el-icon><FolderOpened /></el-icon>
          <template #title>
            文件夹管理
          </template>
        </el-menu-item>

        <el-menu-item
          v-role="['root_super_admin']"
          index="/admin/roles"
        >
          <el-icon><UserFilled /></el-icon>
          <template #title>
            角色管理
          </template>
        </el-menu-item>

        <el-divider />

        <el-sub-menu index="monitor-group">
          <template #title>
            <el-icon><Monitor /></el-icon>
            <span>系统监控</span>
          </template>
          <el-menu-item index="/admin/sessions">
            <el-icon><Connection /></el-icon>
            <template #title>
              Session管理
            </template>
          </el-menu-item>
          <el-menu-item index="/admin/tasks">
            <el-icon><List /></el-icon>
            <template #title>
              任务管理
            </template>
          </el-menu-item>
          <el-menu-item index="/admin/logs">
            <el-icon><Document /></el-icon>
            <template #title>
              操作日志
            </template>
          </el-menu-item>
        </el-sub-menu>

        <el-divider />

        <el-menu-item index="/documents/list">
          <el-icon><Back /></el-icon>
          <template #title>
            返回文档中心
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
            <el-breadcrumb-item :to="{ path: '/admin/statistics' }">
              管理后台
            </el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>

        <div class="header-right">
          <el-tag
            type="danger"
            size="small"
          >
            超级管理员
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
  Setting,
  DataAnalysis,
  Folder,
  Bell,
  UserFilled,
  Files,
  Coin,
  Back,
  Fold,
  Expand,
  ArrowDown,
  FolderOpened,
  Monitor,
  Connection,
  List,
  Document
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import authApi from '@/api/auth'
import notificationsApi, { type NotificationItem } from '@/api/notifications'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const isCollapse = ref(false)
const notifications = ref<NotificationItem[]>([])
const unreadCount = ref(0)
let unreadPollingTimer: number | null = null

const activeMenu = computed(() => route.path)
const currentTitle = computed(() => route.meta.title as string || '管理后台')

const toggleCollapse = () => {
  isCollapse.value = !isCollapse.value
}

const loadNotifications = async () => {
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
    // Ignore notification sync failures in layout.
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
    // Ignore notification sync failures before navigation.
  }

  if (notification.document_id) {
    router.push(`/documents/${notification.document_id}`)
  }
}

const formatNotificationTime = (value: string) => {
  return new Date(value).toLocaleString()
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
  loadUnreadCount()
  unreadPollingTimer = window.setInterval(() => {
    loadUnreadCount()
  }, 30000)
})

watch(() => route.fullPath, () => {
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
.admin-layout {
  width: 100%;
  height: 100vh;
}

.sidebar {
  background-color: #1f2937;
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
  background-color: transparent;
}

.menu :deep(.el-menu-item) {
  color: #9ca3af;
}

.menu :deep(.el-menu-item:hover),
.menu :deep(.el-menu-item.is-active) {
  background-color: #374151;
  color: #fff;
}

.el-divider {
  margin: 16px 0;
  border-color: #374151;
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
  background-color: #374151;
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
  background-color: #f3f4f6;
  overflow-y: auto;
}
</style>
