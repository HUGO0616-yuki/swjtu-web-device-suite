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
      '/v1': {
        target: 'http://localhost:8001',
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
          // Element Plus UI库单独打包
          'element-plus': ['element-plus', '@element-plus/icons-vue'],
          // Axios请求库单独打包
          'http': ['axios']
        }
      }
    },
    // chunk大小警告阈值
    chunkSizeWarningLimit: 1000
  }
})
