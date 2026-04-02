<template>
  <div class="forbidden-page">
    <div class="forbidden-content">
      <el-icon class="forbidden-icon">
        <Lock />
      </el-icon>
      <h1>403</h1>
      <h2>无权限访问</h2>
      <p>抱歉，您没有权限访问此页面</p>
      <el-button
        type="primary"
        @click="goBack"
      >
        <el-icon><Back /></el-icon>
        返回上一页
      </el-button>
      <el-button @click="goHome">
        <el-icon><HomeFilled /></el-icon>
        返回首页
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { Lock, Back, HomeFilled } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const goBack = () => {
  router.back()
}

const goHome = () => {
  if (authStore.isSuperAdmin) {
    router.push('/admin/statistics')
  } else {
    router.push('/documents/list')
  }
}
</script>

<style scoped>
.forbidden-page {
  width: 100%;
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.forbidden-content {
  text-align: center;
  color: #fff;
}

.forbidden-icon {
  font-size: 80px;
  margin-bottom: 20px;
}

.forbidden-content h1 {
  font-size: 100px;
  font-weight: 700;
  margin: 0;
  line-height: 1;
}

.forbidden-content h2 {
  font-size: 28px;
  margin: 10px 0;
}

.forbidden-content p {
  font-size: 16px;
  opacity: 0.8;
  margin-bottom: 30px;
}

.forbidden-content .el-button {
  margin: 0 10px;
}
</style>
