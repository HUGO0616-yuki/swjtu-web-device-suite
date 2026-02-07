<template>
  <div class="home-page">
    <el-card class="welcome-card">
      <div class="welcome-content">
        <h1>欢迎使用文档中心</h1>
        <p>浏览、上传和管理您的文档</p>
      </div>
    </el-card>

    <el-row :gutter="20" class="shortcuts-row">
      <el-col :span="6">
        <el-card shadow="hover" @click="goTo('/documents/list')">
          <div class="shortcut-content">
            <h3>浏览文档</h3>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" @click="goTo('/documents/upload')">
          <div class="shortcut-content">
            <h3>上传文档</h3>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" @click="goTo('/documents/my')">
          <div class="shortcut-content">
            <h3>我的文档</h3>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" @click="goTo('/documents/favorites')">
          <div class="shortcut-content">
            <h3>我的收藏</h3>
          </div>
        </el-card>
      </el-col>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
const router = useRouter()
const goTo = (path: string) => router.push(path)
</script>

<style scoped>
.home-page { padding: 20px; }
.welcome-card { margin-bottom: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
.welcome-content { color: white; padding: 30px; }
.shortcuts-row { margin-bottom: 20px; }
.shortcut-card { cursor: pointer; text-align: center; padding: 20px; }
</style>
