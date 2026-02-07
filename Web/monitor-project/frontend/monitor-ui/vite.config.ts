import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src')
    }
  },
  build: {
    // 代码分割优化
    rollupOptions: {
      output: {
        // 分包策略
        manualChunks: {
          // Vue核心框架单独打包
          'vue-vendor': ['vue', 'vue-router', 'pinia'],

          // 第三方UI库单独打包
          'ui-vendor': ['element-plus'],

          // 图表库单独打包（按需加载）
          'charts': ['echarts'],

          // 工具库单独打包
          'utils': ['axios', 'dayjs', 'lodash-es']
        },
        // chunk文件命名
        chunkFileNames: 'js/[name]-[hash].js',
        entryFileNames: 'js/[name]-[hash].js',
        assetFileNames: '[ext]/[name]-[hash].[ext]'
      }
    },
    // 启用CSS代码分割
    cssCodeSplit: true,
    // 设置chunk大小警告阈值
    chunkSizeWarningLimit: 500,
    // 压缩输出
    minify: 'terser',
    terserOptions: {
      compress: {
        drop_console: true,
        drop_debugger: true
      }
    }
  },
  // 优化预构建
  optimizeDeps: {
    include: ['vue', 'vue-router', 'pinia', 'axios', 'element-plus', 'echarts'],
    exclude: []
  },
  // 开发服务器配置
  server: {
    port: 5173,
    open: false,
    // 开启HMR
    hmr: true
  }
})
