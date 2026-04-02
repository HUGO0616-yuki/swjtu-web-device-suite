# Document_Web 前端 Dockerfile
# 多阶段构建：构建阶段 + 运行阶段

# ============================================
# 阶段1：构建
# ============================================
FROM node:24-alpine AS builder

# 设置工作目录
WORKDIR /app

# 复制package文件
COPY package*.json ./

# 构建阶段需要 devDependencies（如 vite / vue-tsc）
RUN npm ci

# 复制源代码
COPY . .

# 构建生产版本
RUN npm run build

# ============================================
# 阶段2：运行（nginx）
# ============================================
FROM nginx:alpine

# 从构建阶段复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html

# 复制nginx配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 暴露端口
EXPOSE 80

# 启动nginx
CMD ["nginx", "-g", "daemon off;"]
