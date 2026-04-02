<template>
  <div class="forgot-password-page">
    <div class="forgot-password-container">
      <div class="logo-section">
        <h1>文档管理系统</h1>
        <p>找回密码</p>
      </div>

      <el-card
        v-if="!emailSent"
        shadow="never"
      >
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
        >
          <el-form-item
            prop="email"
            label="邮箱地址"
          >
            <el-input
              v-model="form.email"
              type="email"
              placeholder="请输入注册时的邮箱"
              prefix-icon="Message"
              :disabled="sending"
            />
          </el-form-item>
          <el-form-item>
            <el-button
              type="primary"
              :loading="sending"
              style="width: 100%"
              @click="sendVerificationCode"
            >
              发送验证码
            </el-button>
          </el-form-item>
        </el-form>
        <div class="back-to-login">
          <span>想起密码了？</span>
          <router-link to="/login">
            返回登录
          </router-link>
        </div>
      </el-card>

      <!-- 发送成功后的验证码输入 -->
      <el-card
        v-else
        shadow="never"
      >
        <el-alert
          type="success"
          :closable="false"
          show-icon
          style="margin-bottom: 20px"
        >
          <template #title>
            验证码已发送
          </template>
          验证码已发送到 {{ form.email }}，
        </el-alert>

        <el-form
          ref="verifyFormRef"
          :model="verifyForm"
          :rules="verifyRules"
          label-position="top"
        >
          <el-form-item
            prop="code"
            label="验证码"
          >
            <el-input
              v-model="verifyForm.code"
              placeholder="请输入6位验证码"
              maxlength="6"
              :disabled="verifying"
            />
          </el-form-item>
          <el-form-item>
            <el-button
              type="primary"
              :loading="verifying"
              style="width: 100%"
              @click="verifyCode"
            >
              验证码验证
            </el-button>
          </el-form-item>
        </el-form>
        <div class="back-to-login">
          <span>还没收到验证码？</span>
          <el-button
            type="primary"
            link
            :disabled="sending"
            @click="sendVerificationCode"
          >
            重新发送
          </el-button>
          <router-link to="/login">
            返回登录
          </router-link>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Message } from '@element-plus/icons-vue'
import { authApi } from '@/api/auth'
import type { FormInstance } from 'element-plus'

const router = useRouter()

const emailSent = ref(false)
const sending = ref(false)
const verifying = ref(false)

const devCode = ref<string | null>(null)

const formRef = ref<FormInstance>()
const form = reactive({
  email: ''
})

const verifyFormRef = ref<FormInstance>()
const verifyForm = reactive({
  code: ''
})

const rules = {
  email: [
    { required: true, type: 'email', message: '请输入有效的邮箱地址', trigger: 'blur' }
  ]
}

const verifyRules = {
  code: [
    { required: true, min: 6, max: 6, message: '请输入6位验证码', trigger: 'blur' }
  ]
}

// 发送验证码
const sendVerificationCode = async () => {
  if (!formRef.value) return

  const valid = await formRef.value.validate()
  if (!valid) return

  sending.value = true
  try {
    const response = await authApi.forgotPassword({ email: form.email })
    emailSent.value = true
    devCode.value = response._dev_code || null // 开发环境返回验证码
    ElMessage.success('验证码已发送到您的邮箱')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '发送验证码失败')
  } finally {
    sending.value = false
  }
}

// 风险验证码
const verifyCode = async () => {
  if (!verifyFormRef.value) return

  const valid = await verifyFormRef.value.validate()
  if (!valid) return

  verifying.value = true
  try {
    await authApi.verifyCode({
      email: form.email,
      code: verifyForm.code
    })
    ElMessage.success('验证码验证成功')
    // 跳转到重置密码页面
    router.push({
      path: '/reset-password',
      query: { email: form.email, code: verifyForm.code }
    })
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '验证码验证失败')
  } finally {
    verifying.value = false
  }
}
</script>

<style scoped>
.forgot-password-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.forgot-password-container {
  width: 400px;
}

.logo-section {
  text-align: center;
  margin-bottom: 30px;
  color: #fff;
}

.logo-section h1 {
  margin: 0 0 8px 0;
  font-size: 28px;
}

.logo-section p {
  margin: 0;
  font-size: 16px;
  opacity: 0.9;
}

.back-to-login {
  margin-top: 16px;
  text-align: center;
  font-size: 14px;
  color: #909399;
}

.back-to-login a {
  color: #409eff;
  text-decoration: none;
}

.back-to-login a:hover {
  text-decoration: underline;
}
</style>
