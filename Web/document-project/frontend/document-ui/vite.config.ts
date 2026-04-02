import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src')
    }
  },
  server: {
    port: 3001,
    proxy: {
      // Document Service API 代理
      '/api/v1/documents': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/projects': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/folders': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/member-requests': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/members': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/templates': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/disks': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/statistics': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/uploads': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/categories': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/versions': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/approvals': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/permissions': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/notifications': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/applications': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/favorites': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      // Shared Service API 代理（认证）
      '/api/v1/backups': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/sessions': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/tasks': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/logs': {
        target: 'http://localhost:8003',
        changeOrigin: true
      },
      '/api/v1/auth': {
        target: 'http://localhost:8011',
        changeOrigin: true
      },
      '/api/v1/users': {
        target: 'http://localhost:8011',
        changeOrigin: true
      }
    }
  },
  build: {
    // 生产环境优化
    minify: 'terser',
    terserOptions: {
      compress: {
        drop_console: true, // 删除console
        drop_debugger: true // 删除debugger
      }
    },
    // 代码分割策略
    rollupOptions: {
      output: {
        manualChunks: {
          // Vue核心框架单独打包
          'vue-vendor': ['vue', 'vue-router', 'pinia'],
          // Element Plus核心与图标拆分
          'element-plus-core': ['element-plus'],
          'element-icons': ['@element-plus/icons-vue'],
          // Axios请求库单独打包
          'http': ['axios']
        }
      }
    },
    // chunk大小警告阈值
    chunkSizeWarningLimit: 1000
  }
})
