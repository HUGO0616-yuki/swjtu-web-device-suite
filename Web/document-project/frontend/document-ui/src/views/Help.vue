<template>
  <div class="help-page">
    <el-page-header @back="handleBack">
      <template #content>
        <span class="page-title">帮助中心</span>
      </template>
    </el-page-header>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <!-- 快捷键 -->
        <el-card shadow="never" style="margin-bottom: 20px">
          <template #header><span>键盘快捷键</span></template>
          <el-table :data="shortcuts" :show-header="false" stripe>
            <el-table-column prop="key" width="200">
              <template #default="{ row }">
                <el-tag effect="dark" size="small">{{ row.key }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="desc" />
          </el-table>
        </el-card>

        <!-- 支持的文件格式 -->
        <el-card shadow="never" style="margin-bottom: 20px">
          <template #header><span>支持的文件格式</span></template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="文档">PDF, DOC, DOCX, ODT, RTF, TXT, MD</el-descriptions-item>
            <el-descriptions-item label="表格">XLS, XLSX, CSV</el-descriptions-item>
            <el-descriptions-item label="演示">PPT, PPTX</el-descriptions-item>
            <el-descriptions-item label="图片">JPG, PNG, GIF, BMP, SVG, WEBP, TIFF</el-descriptions-item>
            <el-descriptions-item label="压缩包">ZIP, RAR, 7Z, TAR, GZ</el-descriptions-item>
            <el-descriptions-item label="视频/音频">MP4, MOV, MP3, WAV 等</el-descriptions-item>
            <el-descriptions-item label="CAD">DWG, DXF</el-descriptions-item>
            <el-descriptions-item label="数据">JSON, XML, YAML</el-descriptions-item>
            <el-descriptions-item label="文件大小限制">
              <el-tag type="warning" size="small">50MB</el-tag>
            </el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 常见问题 -->
        <el-card shadow="never" style="margin-bottom: 20px">
          <template #header><span>常见问题</span></template>
          <el-collapse>
            <el-collapse-item title="如何上传文档？" name="1">
              点击左侧菜单"上传文档"，选择项目、文件夹，拖拽或点击选择文件后上传。支持批量上传。
            </el-collapse-item>
            <el-collapse-item title="文档审批需要多久？" name="2">
              一般 1-2 个工作日。可在"我的文档"中查看审批进度。
            </el-collapse-item>
            <el-collapse-item title="如何恢复旧版本？" name="3">
              进入文档详情页，在"版本历史"中找到目标版本，点击"恢复此版本"。
            </el-collapse-item>
            <el-collapse-item title="支持哪些文件预览？" name="4">
              PDF、图片、Markdown、纯文本可直接预览；Word 文档可转换为 PDF 预览（需服务器安装 LibreOffice）。
            </el-collapse-item>
            <el-collapse-item title="如何加入项目？" name="5">
              点击左侧菜单"加入项目"，浏览可加入的项目并发送申请，等待项目管理员审批。
            </el-collapse-item>
            <el-collapse-item title="忘记密码怎么办？" name="6">
              在登录页面点击"忘记密码"，通过注册邮箱验证后重置。也可联系管理员重置。
            </el-collapse-item>
            <el-collapse-item title="如何修改个人信息？" name="7">
              点击右上角头像 → 个人信息，可修改昵称、邮箱、手机号和密码。
            </el-collapse-item>
          </el-collapse>
        </el-card>

        <!-- 系统信息 -->
        <el-card shadow="never">
          <template #header><span>系统信息</span></template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="系统名称">文档管理系统</el-descriptions-item>
            <el-descriptions-item label="版本">v1.0.0</el-descriptions-item>
            <el-descriptions-item label="技术栈">Vue 3 + FastAPI + MySQL + Redis</el-descriptions-item>
            <el-descriptions-item label="运行环境">Docker 容器化部署</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'

const router = useRouter()
const handleBack = () => router.back()

const shortcuts = [
  { key: 'Ctrl + K', desc: '聚焦搜索框' },
  { key: 'Ctrl + U', desc: '上传文档' },
  { key: 'Ctrl + D', desc: '我的文档' },
  { key: 'Ctrl + F', desc: '我的收藏' },
  { key: 'Esc', desc: '关闭弹窗' },
]
</script>

<style scoped>
.help-page { padding: 20px; }
.page-title { font-size: 20px; font-weight: 600; }
</style>
