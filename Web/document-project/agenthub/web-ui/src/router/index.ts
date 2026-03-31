import { createRouter, createWebHashHistory } from 'vue-router'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/dashboard', name: 'Dashboard', component: () => import('../views/Dashboard.vue') },
    { path: '/sessions', name: 'Sessions', component: () => import('../views/Sessions.vue') },
    { path: '/tasks', name: 'Tasks', component: () => import('../views/Tasks.vue') },
    { path: '/mcp', name: 'MCP', component: () => import('../views/MCP.vue') },
    { path: '/logs', name: 'Logs', component: () => import('../views/Logs.vue') },
  ],
})

export default router
