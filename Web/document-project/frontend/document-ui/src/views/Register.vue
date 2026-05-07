<template>
  <div class="register-container">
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

    <!-- 注册卡片 -->
    <div class="register-card">
      <!-- 卡片顶部 -->
      <div class="card-header">
        <div class="card-logo">
          <svg viewBox="0 0 80 80" class="logo-icon">
            <circle cx="40" cy="40" r="38" fill="#0066CC" opacity="0.1"/>
            <circle cx="40" cy="40" r="32" fill="#0066CC"/>
            <text x="40" y="48" font-size="28" font-weight="bold" fill="white" text-anchor="middle">注</text>
          </svg>
        </div>
        <h1 class="card-title">创建账户</h1>
        <p class="card-subtitle">中建三局文档管理系统</p>
      </div>

      <!-- 注册表单 -->
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        @submit.prevent="handleRegister"
        class="register-form"
      >
        <el-form-item prop="username">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名（3-20个字符）"
            size="large"
            :prefix-icon="User"
            class="custom-input"
          />
        </el-form-item>

        <el-form-item prop="email">
          <el-input
            v-model="form.email"
            placeholder="请输入邮箱地址"
            size="large"
            :prefix-icon="Message"
            class="custom-input"
          />
        </el-form-item>

        <el-form-item prop="phone">
          <el-input
            v-model="form.phone"
            placeholder="请输入手机号（可选）"
            size="large"
            :prefix-icon="Phone"
            class="custom-input"
          />
        </el-form-item>

        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="至少8位，需含大写、小写字母和数字"
            size="large"
            :prefix-icon="Lock"
            show-password
            class="custom-input"
          />
        </el-form-item>

        <el-form-item prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            placeholder="请确认密码"
            size="large"
            :prefix-icon="Lock"
            show-password
            class="custom-input"
          />
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            native-type="submit"
            class="register-btn"
          >
            {{ loading ? '注册中...' : '立即注册' }}
          </el-button>
        </el-form-item>
      </el-form>

      <!-- 底部链接 -->
      <div class="card-footer">
        <span class="footer-text">已有账户？</span>
        <router-link to="/login" class="footer-link">
          立即登录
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
import { User, Lock, Message, Phone } from '@element-plus/icons-vue'
import { authApi } from '@/api/auth'

const router = useRouter()

const formRef = ref<FormInstance>()
const loading = ref(false)

const form = reactive({
  username: '',
  email: '',
  phone: '',
  password: '',
  confirmPassword: ''
})

const validateConfirmPassword = (rule: any, value: string, callback: any) => {
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const validatePasswordComplexity = (rule: any, value: string, callback: any) => {
  if (!/[A-Z]/.test(value)) {
    callback(new Error('密码必须包含至少一个大写字母'))
  } else if (!/[a-z]/.test(value)) {
    callback(new Error('密码必须包含至少一个小写字母'))
  } else if (!/\d/.test(value)) {
    callback(new Error('密码必须包含至少一个数字'))
  } else {
    callback()
  }
}

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 20, message: '用户名长度为3-20个字符', trigger: 'blur' },
    { pattern: /^[a-zA-Z0-9_]+$/, message: '用户名只能包含字母、数字和下划线', trigger: 'blur' }
  ],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '请输入有效的邮箱地址', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, max: 50, message: '密码长度为8-50个字符', trigger: 'blur' },
    { validator: validatePasswordComplexity, trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

const handleRegister = async () => {
  if (!formRef.value) return

  await formRef.value.validate(async (valid) => {
    if (!valid) return

    loading.value = true
    try {
      await authApi.register({
        username: form.username,
        email: form.email || undefined,
        phone: form.phone || undefined,
        password: form.password
      })
      ElMessage.success('注册成功，请登录')
      router.push('/login')
    } catch (error: any) {
      let message = '注册失败'
      const detail = error.response?.data?.detail
      if (typeof detail === 'string') {
        message = detail
      } else if (Array.isArray(detail)) {
        // FastAPI 422 validation errors: extract first error message
        message = detail.map((e: any) => e.msg).filter(Boolean).join('；') || '注册信息格式有误'
      }
      ElMessage.error(message)
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.register-container {
  position: relative;
  width: 100%;
  min-height: 100vh;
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

/* 注册卡片 */
.register-card {
  position: relative;
  z-index: 5;
  width: 420px;
  background: white;
  border-radius: 16px;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.15);
  padding: 40px 40px 30px;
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
  margin-bottom: 30px;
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

/* 注册表单 */
.register-form {
  margin-top: 25px;
}

.register-form :deep(.el-form-item) {
  margin-bottom: 18px;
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

.register-btn {
  width: 100%;
  height: 44px;
  font-size: 16px;
  border-radius: 8px;
  background: linear-gradient(135deg, #0066CC 0%, #004C99 100%);
  border: none;
  box-shadow: 0 4px 12px rgba(0, 102, 204, 0.3);
  transition: all 0.3s;
  margin-top: 10px;
}

.register-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(0, 102, 204, 0.4);
}

.register-btn:active {
  transform: translateY(0);
}

/* 底部 */
.card-footer {
  text-align: center;
  margin-top: 20px;
  font-size: 14px;
  color: #666;
}

.footer-text {
  margin-right: 8px;
}

.footer-link {
  color: #0066CC;
  text-decoration: none;
  font-weight: 500;
  transition: all 0.3s;
}

.footer-link:hover {
  color: #004C99;
  text-decoration: underline;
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
  .register-card {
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
