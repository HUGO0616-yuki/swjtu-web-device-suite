/**
 * Vue Router 配置
 */
import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    redirect: '/login'
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login/index.vue'),
    meta: { title: '登录', requiresAuth: false }
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/layouts/MainLayout.vue'),
    redirect: '/dashboard/overview',
    meta: { requiresAuth: true },
    children: [
      {
        path: 'overview',
        name: 'Overview',
        component: () => import('@/views/Dashboard/index.vue'),
        meta: { title: '概览', requiresAuth: true }
      },
      {
        path: 'devices',
        name: 'Devices',
        component: () => import('@/views/Devices/index.vue'),
        meta: { title: '设备管理', requiresAuth: true }
      },
      {
        path: 'devices/map',
        name: 'DeviceMap',
        component: () => import('@/views/Devices/Map.vue'),
        meta: { title: '设备地图', requiresAuth: true }
      },
      {
        path: 'processes',
        name: 'Processes',
        component: () => import('@/views/Processes/index.vue'),
        meta: { title: '进程管理', requiresAuth: true }
      },
      {
        path: 'data',
        name: 'Data',
        component: () => import('@/views/Data/index.vue'),
        meta: { title: '数据查看', requiresAuth: true }
      },
      {
        path: 'alerts',
        name: 'Alerts',
        component: () => import('@/views/Alerts/index.vue'),
        meta: { title: '告警管理', requiresAuth: true }
      },
      {
        path: 'alerts/rules',
        name: 'AlertRules',
        component: () => import('@/views/Alerts/Rules.vue'),
        meta: { title: '告警规则', requiresAuth: true }
      },
      {
        path: 'users',
        name: 'Users',
        component: () => import('@/views/Users/index.vue'),
        meta: { title: '用户管理', requiresAuth: true }
      },
      {
        path: 'logs',
        name: 'Logs',
        component: () => import('@/views/Logs/index.vue'),
        meta: { title: '操作日志', requiresAuth: true }
      }
    ]
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound/index.vue'),
    meta: { title: '404' }
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  const title = to.meta.title as string
  document.title = title ? `${title} - Monitor-webAPI` : 'Monitor-webAPI'

  const token = localStorage.getItem('access_token')
  if (to.meta.requiresAuth && !token) {
    next('/login')
  } else if (to.path === '/login' && token) {
    next('/dashboard')
  } else {
    next()
  }
})

export default router
