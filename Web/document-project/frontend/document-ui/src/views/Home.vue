<template>
  <div class="home-page">
    <el-card class="welcome-card">
      <div class="welcome-content">
        <h1>欢迎使用文档中心</h1>
        <p>浏览、上传和管理您的文档</p>
      </div>
    </el-card>

    <el-row
      :gutter="20"
      class="shortcuts-row"
    >
      <el-col :span="6">
        <el-card
          shadow="hover"
          @click="goTo('/documents/list')"
        >
          <div class="shortcut-content">
            <h3>浏览文档</h3>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          @click="goTo('/documents/upload')"
        >
          <div class="shortcut-content">
            <h3>上传文档</h3>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          @click="goTo('/documents/my')"
        >
          <div class="shortcut-content">
            <h3>我的文档</h3>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          @click="goTo('/documents/favorites')"
        >
          <div class="shortcut-content">
            <h3>我的收藏</h3>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 首次登录引导弹窗 -->
    <el-dialog
      v-model="showGuideDialog"
      title="欢迎使用文档中心"
      width="500px"
      :close-on-click-modal="false"
      :close-on-press-escape="false"
      :show-close="false"
    >
      <div class="guide-content">
        <el-icon
          :size="64"
          color="#409EFF"
          class="guide-icon"
        >
          <InfoFilled />
        </el-icon>
        <p class="guide-text">
          初次用户请进入<span class="highlight">「加入项目」</span>板块，选择所属团队，静候管理员审批。
        </p>
        <p class="guide-subtext">
          加入项目后，您将能够浏览、上传和管理项目文档。
        </p>
      </div>
      <template #footer>
        <el-button
          type="primary"
          @click="goToJoinProject"
        >
          前往加入项目
        </el-button>
        <el-button @click="closeGuideDialog">
          稍后再说
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { membersApi } from '@/api/members'

const router = useRouter()
const authStore = useAuthStore()

const goTo = (path: string) => router.push(path)

// 首次登录引导相关
const showGuideDialog = ref(false)
const GUIDE_DISMISSED_KEY = 'document_guide_dismissed'

const checkFirstTimeUser = async () => {
  // 超级管理员不显示引导
  if (authStore.isSuperAdmin || authStore.isRootAdmin) {
    return
  }

  // 检查是否已经关闭过引导
  const dismissed = localStorage.getItem(GUIDE_DISMISSED_KEY)
  if (dismissed === 'true') {
    return
  }

  try {
    const status = await membersApi.getFirstTimeStatus()
    if (status.should_show_guide) {
      showGuideDialog.value = true
    }
  } catch (error) {
    console.error('检查首次登录状态失败:', error)
  }
}

const goToJoinProject = () => {
  showGuideDialog.value = false
  router.push('/documents/join-project')
}

const closeGuideDialog = () => {
  showGuideDialog.value = false
  localStorage.setItem(GUIDE_DISMISSED_KEY, 'true')
  ElMessage.info('您可以随时从左侧导航进入「加入项目」')
}

onMounted(() => {
  checkFirstTimeUser()
})
</script>

<style scoped>
.home-page { padding: 20px; }
.welcome-card { margin-bottom: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
.welcome-content { color: white; padding: 30px; }
.shortcuts-row { margin-bottom: 20px; }
.shortcut-card { cursor: pointer; text-align: center; padding: 20px; }

/* 引导弹窗样式 */
.guide-content {
  text-align: center;
  padding: 20px 0;
}

.guide-icon {
  margin-bottom: 20px;
}

.guide-text {
  font-size: 16px;
  line-height: 1.8;
  color: #303133;
  margin-bottom: 12px;
}

.guide-text .highlight {
  color: #409EFF;
  font-weight: 600;
}

.guide-subtext {
  font-size: 14px;
  color: #909399;
}

.shortcut-content {
  cursor: pointer;
  text-align: center;
  padding: 20px;
}

.shortcut-content h3 {
  margin: 0;
  color: #303133;
}
</style>
