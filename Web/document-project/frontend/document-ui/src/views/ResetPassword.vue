<template>
  <div class="reset-password-page">
    <div class="reset-password-container">
      <div class="logo-section">
        <h1>文档管理系统</h1>
        <p>重置密码</p>
      </div>

      <el-card shadow="never">
        <el-alert
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 20px"
        >
          请设置您的新密码（至少8位)
        </el-alert>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
        >
          <el-form-item
            prop="newPassword"
            label="新密码"
          >
            <el-input
              v-model="form.newPassword"
              type="password"
              placeholder="请输入新密码(至少8位)"
              show-password
              :disabled="resetting"
            />
          </el-form-item>
          <el-form-item
            prop="confirmPassword"
            label="确认密码"
          >
            <el-input
              v-model="form.confirmPassword"
              type="password"
              placeholder="请再次输入新密码"
              show-password
              :disabled="resetting"
            />
          </el-form-item>
          <el-form-item>
            <el-button
              type="primary"
              :loading="resetting"
              style="width: 100%"
              @click="resetPassword"
            >
              重置密码
            </el-button>
          </el-form-item>
        </el-form>
        <div class="back-to-login">
          <router-link to="/login">
            返回登录
          </router-link>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '@/api/auth'
import type { FormInstance } from 'element-plus'

const router = useRouter()
const route = useRoute()

const email = computed(() => route.query.email as string || '')
const code = computed(() => route.query.code as string || '')

const resetting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  newPassword: '',
  confirmPassword: ''
})

const rules = {
  newPassword: [
    { required: true, min: 8, message: '密码长度至少8位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, validator: (value: string) => value === form.newPassword, message: '两次输入的密码不一致', trigger: 'blur' }
  ]
}

// 重置密码
const resetPassword = async () => {
  if (!formRef.value) return

  const valid = await formRef.value.validate()
  if (!valid) return

  if (form.newPassword !== form.confirmPassword) {
    ElMessage.warning('两次输入的密码不一致')
    return
  }

  resetting.value = true
  try {
    await authApi.resetPassword({
      email: email.value,
      code: code.value,
      new_password: form.newPassword
    })
    ElMessage.success('密码重置成功，请使用新密码登录')
    router.push('/login')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '重置密码失败')
  } finally {
    resetting.value = false
  }
}

// 检查邮箱和验证码参数
onMounted(() => {
  if (!email.value || !code.value) {
    ElMessage.warning('缺少必要参数')
    router.push('/login')
  }
})
</script>

<style scoped>
.reset-password-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.reset-password-container {
  width: 400px;
}

.logo-section {
  text-align: center;
  margin-bottom: 30px;
  color: #fff;
}

.logo-section h1 {
  margin: 0 0 8px 0;
  font-size: 27px;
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
