/**
 * Vue Router 配置
 */
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'

// 路由元信息类型
declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    requiresAuth?: boolean
    roles?: string[]  // 需要的角色列表
  }
}

const routes = [
  {
    path: '/',
    redirect: '/documents/list'
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/Register.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/forgot-password',
    name: 'ForgotPassword',
    component: () => import('@/views/ForgotPassword.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/reset-password',
    name: 'ResetPassword',
    component: () => import('@/views/ResetPassword.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/home',
    name: 'Home',
    component: () => import('@/views/Home.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/documents',
    name: 'Documents',
    component: () => import('@/layouts/DocumentLayout.vue'),
    redirect: '/documents/list',
    meta: { requiresAuth: true },
    children: [
      {
        path: 'list',
        name: 'DocumentList',
        component: () => import('@/views/Documents/List.vue'),
        meta: { title: '文档列表', requiresAuth: true }
      },
      {
        path: ':id',
        name: 'DocumentDetail',
        component: () => import('@/views/Documents/Detail.vue'),
        meta: { title: '文档详情', requiresAuth: true }
      },
      {
        path: 'upload',
        name: 'DocumentUpload',
        component: () => import('@/views/Documents/Upload.vue'),
        meta: { title: '上传文档', requiresAuth: true }
      },
      {
        path: 'my',
        name: 'MyDocuments',
        component: () => import('@/views/Documents/My.vue'),
        meta: { title: '我的文档', requiresAuth: true }
      },
      {
        path: 'applications',
        name: 'MyApplications',
        component: () => import('@/views/Documents/Applications.vue'),
        meta: { title: '我的申请', requiresAuth: true }
      },
      {
        path: 'favorites',
        name: 'MyFavorites',
        component: () => import('@/views/Documents/Favorites.vue'),
        meta: { title: '我的收藏', requiresAuth: true }
      },
      {
        path: 'join-project',
        name: 'JoinProject',
        component: () => import('@/views/Documents/JoinProject.vue'),
        meta: { title: '加入项目', requiresAuth: true }
      },
      {
        path: 'team-manage',
        name: 'TeamManage',
        component: () => import('@/views/Documents/TeamManage.vue'),
        meta: {
          title: '团队管理',
          requiresAuth: true
        }
      }
    ]
  },
  // 超级管理员路由
  {
    path: '/admin',
    name: 'Admin',
    component: () => import('@/layouts/AdminLayout.vue'),
    redirect: '/admin/statistics',
    meta: { requiresAuth: true, roles: ['super_admin', 'root_super_admin'] },
    children: [
      {
        path: 'statistics',
        name: 'StatisticsDashboard',
        component: () => import('@/views/Admin/StatisticsDashboard.vue'),
        meta: { title: '统计监控', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'projects',
        name: 'ProjectManagement',
        component: () => import('@/views/Admin/ProjectManagement.vue'),
        meta: { title: '项目管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'projects/:id',
        name: 'ProjectDetail',
        component: () => import('@/views/Admin/ProjectDetail.vue'),
        meta: { title: '项目详情', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'members',
        name: 'MemberManagement',
        component: () => import('@/views/Admin/MemberManagement.vue'),
        meta: { title: '成员管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'templates',
        name: 'TemplateManagement',
        component: () => import('@/views/Admin/TemplateManagement.vue'),
        meta: { title: '模板管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'disks',
        name: 'DiskManagement',
        component: () => import('@/views/Admin/DiskManagement.vue'),
        meta: { title: '硬盘管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'backups',
        name: 'BackupCenter',
        component: () => import('@/views/Admin/BackupCenter.vue'),
        meta: { title: '备份中心', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'folders',
        name: 'FolderManagement',
        component: () => import('@/views/Admin/FolderManagement.vue'),
        meta: { title: '文件夹管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'sessions',
        name: 'SessionList',
        component: () => import('@/views/Admin/Monitor/SessionList.vue'),
        meta: { title: 'Session管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'sessions/:id',
        name: 'SessionDetail',
        component: () => import('@/views/Admin/Monitor/SessionDetail.vue'),
        meta: { title: 'Session详情', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'tasks',
        name: 'TaskList',
        component: () => import('@/views/Admin/Monitor/TaskList.vue'),
        meta: { title: '任务管理', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'tasks/:id',
        name: 'TaskDetail',
        component: () => import('@/views/Admin/Monitor/TaskDetail.vue'),
        meta: { title: '任务详情', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'logs',
        name: 'LogList',
        component: () => import('@/views/Admin/Monitor/LogList.vue'),
        meta: { title: '操作日志', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'logs/:id',
        name: 'LogDetail',
        component: () => import('@/views/Admin/Monitor/LogDetail.vue'),
        meta: { title: '日志详情', requiresAuth: true, roles: ['super_admin', 'root_super_admin'] }
      },
      {
        path: 'roles',
        name: 'RoleManagement',
        component: () => import('@/views/Admin/RoleManagement.vue'),
        meta: { title: '角色管理', requiresAuth: true, roles: ['root_super_admin'] }
      }
    ]
  },
  {
    path: '/403',
    name: 'Forbidden',
    component: () => import('@/views/Forbidden.vue'),
    meta: { title: '无权限' }
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound.vue'),
    meta: { title: '404' }
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

// 路由守卫
router.beforeEach(async (to, from, next) => {
  // 设置页面标题
  const title = to.meta.title as string
  document.title = title ? `${title} - 文档中心` : '文档中心'

  const authStore = useAuthStore()

  // 不需要认证的页面直接放行
  if (to.meta.requiresAuth === false) {
    // 已登录用户访问登录页，重定向到文档列表
    if (to.path === '/login' && authStore.isLoggedIn) {
      next('/documents')
      return
    }
    next()
    return
  }

  // 需要认证的页面
  if (!authStore.isLoggedIn) {
    next('/login')
    return
  }

  // 如果用户信息不存在，尝试获取
  if (!authStore.user) {
    try {
      await authStore.fetchUserInfo()
    } catch (error) {
      next('/login')
      return
    }
    if (!authStore.isLoggedIn || !authStore.user) {
      next('/login')
      return
    }
  }

  // 角色权限检查
  const requiredRoles = to.meta.roles
  if (requiredRoles && requiredRoles.length > 0) {
    if (!authStore.hasAnyRole(requiredRoles)) {
      ElMessage.error('您没有权限访问此页面')
      next('/403')
      return
    }
  }

  next()
})

export default router
