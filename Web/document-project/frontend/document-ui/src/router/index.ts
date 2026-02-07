/**
 * Vue Router 配置
 */
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/',
    redirect: '/home'
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/home',
    name: 'Home',
    component: () => import('@/layouts/DocumentLayout.vue'),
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
      }
    ]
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
router.beforeEach((to, from, next) => {
  const title = to.meta.title as string
  document.title = title ? `${title} - 文档中心` : '文档中心'

  const authStore = useAuthStore()
  if (to.meta.requiresAuth && !authStore.isLoggedIn) {
    next('/login')
  } else if (to.path === '/login' && authStore.isLoggedIn) {
    next('/documents')
  } else {
    next()
  }
})

export default router
