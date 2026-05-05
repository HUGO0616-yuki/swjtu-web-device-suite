<template>
  <div class="login-container">
    <!-- 背景图层 -->
    <div class="bg-layer"></div>

    <!-- 顶部品牌栏 -->
    <div class="top-bar">
      <div class="logo-section">
        <div class="cscec-logo">
          <svg viewBox="0 0 200 60" class="logo-svg">
            <!-- 中建三局Logo -->
            <text x="10" y="40" font-size="24" font-weight="bold" fill="#0066CC">CSCEC</text>
            <text x="10" y="55" font-size="12" fill="#0066CC">中建三局</text>
            <rect x="80" y="15" width="2" height="40" fill="#0066CC"/>
            <text x="90" y="35" font-size="18" font-weight="bold" fill="#333">文档管理系统</text>
            <text x="90" y="52" font-size="11" fill="#666">Document Management System</text>
          </svg>
        </div>
      </div>
    </div>

    <!-- 登录卡片 -->
    <div class="login-card">
      <!-- 卡片顶部Logo -->
      <div class="card-header">
        <div class="card-logo">
          <svg viewBox="0 0 80 80" class="logo-icon">
            <circle cx="40" cy="40" r="38" fill="#0066CC" opacity="0.1"/>
            <circle cx="40" cy="40" r="32" fill="#0066CC"/>
            <text x="40" y="48" font-size="28" font-weight="bold" fill="white" text-anchor="middle">文</text>
          </svg>
        </div>
        <h1 class="card-title">文档管理系统</h1>
        <p class="card-subtitle">中建三局建设工程股份有限公司</p>
      </div>

      <!-- 用户类型选择 -->
      <div class="user-type-tabs">
        <div
          v-for="tab in userTypes"
          :key="tab.value"
          :class="['tab-item', { active: userType === tab.value }]"
          @click="userType = tab.value"
        >
          <span>{{ tab.label }}</span>
        </div>
      </div>

      <!-- 登录表单 -->
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        @submit.prevent="handleLogin"
        class="login-form"
      >
        <el-form-item prop="username">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名"
            size="large"
            :prefix-icon="User"
            class="custom-input"
          />
        </el-form-item>

        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            size="large"
            :prefix-icon="Lock"
            show-password
            @keyup.enter="handleLogin"
            class="custom-input"
          />
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            native-type="submit"
            class="login-btn"
          >
            {{ loading ? '登录中...' : '登录' }}
          </el-button>
        </el-form-item>
      </el-form>

      <!-- 底部链接 -->
      <div class="card-footer">
        <router-link to="/forgot-password" class="footer-link">
          忘记密码？
        </router-link>
        <span class="divider">|</span>
        <router-link to="/register" class="footer-link">
          立即注册
        </router-link>
      </div>
    </div>

    <!-- 底部版权信息 -->
    <div class="footer">
      <p>© 2026 中建三局建设工程股份有限公司 版权所有</p>
      <p>技术支持：中建三局信息化部</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const userType = ref('staff')

const userTypes = [
  { label: '职工登录', value: 'staff' },
  { label: '项目协作', value: 'project' }
]

const form = reactive({
  username: '',
  password: ''
})

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' }
  ]
}

const handleLogin = async () => {
  if (!formRef.value) return

  await formRef.value.validate(async (valid) => {
    if (!valid) return

    loading.value = true
    try {
      const success = await authStore.login(form.username, form.password)
      if (success) {
        ElMessage.success('登录成功')
        router.push('/documents')
      } else {
        ElMessage.error('登录失败，请检查用户名和密码')
      }
    } catch (error: any) {
      ElMessage.error(error.message || '登录失败')
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.login-container {
  position: relative;
  width: 100%;
  height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

/* 背景图层 */
.bg-layer {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image: url('/images/login-bg.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  z-index: 0;
}

.bg-layer::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    135deg,
    rgba(0, 102, 204, 0.85) 0%,
    rgba(0, 51, 102, 0.75) 100%
  );
}

/* 顶部品牌栏 */
.top-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 80px;
  background: rgba(255, 255, 255, 0.95);
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
  z-index: 10;
  display: flex;
  align-items: center;
  padding: 0 60px;
}

.logo-section {
  display: flex;
  align-items: center;
}

.cscec-logo {
  display: flex;
  align-items: center;
}

.logo-svg {
  height: 50px;
  width: auto;
}

/* 登录卡片 */
.login-card {
  position: relative;
  z-index: 5;
  width: 420px;
  background: white;
  border-radius: 16px;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.15);
  padding: 45px 40px 35px;
  animation: slideUp 0.5s ease-out;
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 卡片头部 */
.card-header {
  text-align: center;
  margin-bottom: 35px;
}

.card-logo {
  margin-bottom: 20px;
  display: flex;
  justify-content: center;
}

.logo-icon {
  width: 80px;
  height: 80px;
}

.card-title {
  font-size: 26px;
  font-weight: 600;
  color: #1a1a1a;
  margin-bottom: 8px;
  letter-spacing: 1px;
}

.card-subtitle {
  font-size: 13px;
  color: #666;
  margin: 0;
}

/* 用户类型选项卡 */
.user-type-tabs {
  display: flex;
  margin-bottom: 25px;
  border-bottom: 2px solid #e8e8e8;
}

.tab-item {
  flex: 1;
  text-align: center;
  padding: 12px 0;
  font-size: 15px;
  color: #666;
  cursor: pointer;
  position: relative;
  transition: all 0.3s;
}

.tab-item:hover {
  color: #0066CC;
}

.tab-item.active {
  color: #0066CC;
  font-weight: 500;
}

.tab-item.active::after {
  content: '';
  position: absolute;
  bottom: -2px;
  left: 0;
  right: 0;
  height: 2px;
  background: #0066CC;
}

/* 登录表单 */
.login-form {
  margin-top: 25px;
}

.login-form :deep(.el-form-item) {
  margin-bottom: 22px;
}

.custom-input :deep(.el-input__wrapper) {
  border-radius: 8px;
  box-shadow: 0 0 0 1px #d9d9d9 inset;
  transition: all 0.3s;
}

.custom-input :deep(.el-input__wrapper:hover) {
  box-shadow: 0 0 0 1px #0066CC inset;
}

.custom-input :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px #0066CC inset;
}

.custom-input :deep(.el-input__inner) {
  font-size: 14px;
}

.login-btn {
  width: 100%;
  height: 44px;
  font-size: 16px;
  border-radius: 8px;
  background: linear-gradient(135deg, #0066CC 0%, #004C99 100%);
  border: none;
  box-shadow: 0 4px 12px rgba(0, 102, 204, 0.3);
  transition: all 0.3s;
}

.login-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(0, 102, 204, 0.4);
}

.login-btn:active {
  transform: translateY(0);
}

/* 底部链接 */
.card-footer {
  text-align: center;
  margin-top: 20px;
  font-size: 14px;
  color: #666;
}

.footer-link {
  color: #0066CC;
  text-decoration: none;
  transition: all 0.3s;
}

.footer-link:hover {
  color: #004C99;
  text-decoration: underline;
}

.divider {
  margin: 0 12px;
  color: #d9d9d9;
}

/* 底部版权 */
.footer {
  position: absolute;
  bottom: 20px;
  z-index: 10;
  text-align: center;
  color: rgba(255, 255, 255, 0.9);
  font-size: 13px;
  line-height: 1.8;
}

.footer p {
  margin: 0;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .login-card {
    width: 90%;
    padding: 30px 25px;
  }

  .top-bar {
    padding: 0 20px;
    height: 60px;
  }

  .logo-svg {
    height: 40px;
  }

  .card-title {
    font-size: 22px;
  }
}
</style>
