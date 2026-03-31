<template>
  <el-container class="app-layout">
    <el-header class="app-header">
      <div class="header-content">
        <h1 class="app-title">智能体码头</h1>
        <el-tag size="small">AgentHub v0.1</el-tag>
        <div class="header-right">
          <el-tag :type="wsConnected ? 'success' : 'danger'" size="small">
            {{ wsConnected ? '已连接' : '未连接' }}
          </el-tag>
        </div>
      </div>
    </el-header>
    <el-container class="app-body">
      <el-aside class="app-sidebar" width="220px">
        <el-menu :default-active="currentRoute" background="#1a141d27">
          <el-menu-item index="/dashboard">
            <el-icon><Monitor /></el-icon>
            <span>会话看板</span>
          </el-menu-item>
          <el-menu-item index="/sessions">
            <el-icon><Cpu /></el-icon>
            <span>会话管理</span>
          </el-menu-item>
          <el-menu-item index="/tasks">
            <el-icon><List /></el-icon>
            <span>任务编排</span>
          </el-menu-item>
          <el-menu-item index="/mcp">
            <el-icon><Connection /></el-icon>
            <span>MCP 管理</span>
          </el-menu-item>
          <el-menu-item index="/logs">
            <el-icon><Document /></el-icon>
            <span>日志查看</span>
          </el-menu-item>
        </el-menu>
      </el-aside>
      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useWebSocket } from './composables/useWebSocket'

const route = useRoute()
const { connected: wsConnected } = useWebSocket()
const currentRoute = computed(() => route.path)
</script>

<style>
html, body {
  margin: 0;
  padding: 0;
  height: 100%;
}
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
}
.app-layout {
  height: 100vh;
}
.app-header {
  background: #1a1a2a;
}
.header-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  height: 100%;
}
.app-title {
  font-size: 20px;
  font-weight: 600;
  margin: 0;
  color: #fff;
}
.header-right {
  display: flex;
  align-items: center;
}
.app-body {
  height: calc(100vh - 60px);
}
.app-sidebar {
  background: #f5f5f7;
}
.app-sidebar .el-menu {
  border-right: none;
}
.app-main {
  padding: 20px;
  background: #f5f5f7;
  overflow-y: auto;
}
</style>
