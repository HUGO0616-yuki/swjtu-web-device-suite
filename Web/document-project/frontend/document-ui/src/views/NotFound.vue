<template>
  <div class="not-found">
    <h1>404</h1>
    <p>页面未找到</p>
    <el-button
      type="primary"
      @click="$router.push('/documents')"
    >
      返回首页
    </el-button>
  </div>
</template>

<style scoped>
.not-found {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  width: 100%;
  height: 100vh;
  background-color: #f5f7fa;
}

.not-found h1 {
  font-size: 72px;
  font-weight: bold;
  color: #409eff;
  margin-bottom: 20px;
}

.not-found p {
  font-size: 18px;
  color: #606266;
  margin-bottom: 30px;
}
</style>
