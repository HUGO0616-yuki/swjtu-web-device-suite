# Document_Web 部署指南

**版本**: v1.0
**更新日期**: 2026-01-27

---

## 📋 目录

1. [系统要求](#系统要求)
2. [快速开始](#快速开始)
3. [Docker部署](#docker部署)
4. [手动部署](#手动部署)
5. [环境配置](#环境配置)
6. [常见问题](#常见问题)

---

## 系统要求

### 硬件要求
- CPU: 2核心及以上
- 内存: 4GB及以上
- 磁盘: 20GB可用空间

### 软件要求
- Docker: 20.10+
- Docker Compose: 2.0+
- Node.js: 18+ (仅开发环境)
- Python: 3.10+ (仅后端开发)

---

## 快速开始

### 使用Docker Compose一键部署（推荐）

```bash
# 1. 克隆项目
git clone <repository-url>
cd Monitor-webAPI

# 2. 启动所有服务
docker-compose up -d

# 3. 查看服务状态
docker-compose ps

# 4. 查看日志
docker-compose logs -f document-web
```

**访问地址**:
- Document_Web（用户端）: http://localhost:3002
- Monitor前端（管理端）: http://localhost:5173
- 后端API: http://localhost:8001
- API文档: http://localhost:8001/docs

**默认账号**:
- 用户名: `admin`
- 密码: `admin123`

---

## Docker部署

### 方式一：使用Docker Compose（推荐）

```bash
# 构建并启动
docker-compose up -d document-web

# 重新构建
docker-compose up -d --build document-web

# 停止服务
docker-compose stop document-web

# 启动服务
docker-compose start document-web

# 查看日志
docker-compose logs -f document-web
```

### 方式二：单独构建Document_Web

```bash
# 1. 进入Document_Web目录
cd Document_Web

# 2. 构建镜像
docker build -t document-web:latest .

# 3. 运行容器
docker run -d \
  --name document-web \
  -p 3002:80 \
  --network monitor-network \
  document-web:latest

# 4. 查看日志
docker logs -f document-web
```

### 环境变量配置

可以通过环境变量自定义配置：

```bash
docker run -d \
  --name document-web \
  -p 3002:80 \
  -e VITE_API_BASE_URL=/api \
  -e VITE_APP_TITLE=文档中心 \
  --network monitor-network \
  document-web:latest
```

---

## 手动部署

### 前提条件

1. **安装Node.js依赖**
```bash
cd Document_Web
npm install
```

2. **配置环境变量**

编辑 `.env.production`:
```bash
VITE_API_BASE_URL=/api
VITE_APP_TITLE=文档中心
```

### 构建生产版本

```bash
# 构建静态文件
npm run build

# 构建产物在 dist/ 目录
```

### 部署到Nginx

1. **安装Nginx**
```bash
# Ubuntu/Debian
sudo apt install nginx

# CentOS/RHEL
sudo yum install nginx
```

2. **配置Nginx**

创建配置文件 `/etc/nginx/sites-available/document-web`:
```nginx
server {
    listen 80;
    server_name your-domain.com;

    root /var/www/document-web/dist;
    index index.html;

    # Gzip压缩
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css application/json application/javascript;

    # 静态资源缓存
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # API代理
    location /api/ {
        proxy_pass http://backend:8001/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        client_max_body_size 50M;
    }

    # SPA路由支持
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

3. **启用站点**
```bash
# 创建符号链接
sudo ln -s /etc/nginx/sites-available/document-web /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重启Nginx
sudo systemctl restart nginx
```

4. **部署文件**
```bash
# 复制构建产物
sudo cp -r dist/* /var/www/document-web/

# 设置权限
sudo chown -R www-data:www-data /var/www/document-web
```

---

## 环境配置

### 开发环境配置

文件: `.env.development`
```bash
# 开发环境API地址（本地后端）
VITE_API_BASE_URL=http://localhost:8001/api
VITE_APP_TITLE=文档中心
```

### 生产环境配置

文件: `.env.production`
```bash
# 生产环境API地址（nginx代理）
VITE_API_BASE_URL=/api
VITE_APP_TITLE=文档中心
```

### 可用环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `VITE_API_BASE_URL` | API基础URL | `/api` |
| `VITE_APP_TITLE` | 应用标题 | `文档中心` |

---

## 常见问题

### 1. 端口冲突

**问题**: 端口3002已被占用

**解决方案**:
```bash
# 方式一：修改docker-compose.yml中的端口映射
ports:
  - "3003:80"  # 使用3003端口

# 方式二：停止占用端口的进程
# Windows
netstat -ano | findstr :3002
taskkill /PID <PID> /F

# Linux/Mac
lsof -ti:3002 | xargs kill -9
```

### 2. API请求404

**问题**: 前端可以访问，但API请求返回404

**原因**: nginx配置中的API代理地址不正确

**解决方案**:
检查 `nginx.conf` 中的 `proxy_pass` 配置：
```nginx
location /api/ {
    proxy_pass http://backend:8001/api/;  # 确保后端服务名正确
}
```

### 3. 登录后页面空白

**问题**: 登录成功但页面显示空白

**原因**: Token保存失败或路由配置错误

**解决方案**:
1. 打开浏览器控制台（F12）查看错误信息
2. 检查localStorage中是否有access_token
3. 确认API地址配置正确

### 4. 文件上传失败

**问题**: 上传文件时提示错误

**原因**: nginx默认限制了文件上传大小

**解决方案**:
在nginx配置中添加：
```nginx
client_max_body_size 50M;
```

### 5. Docker构建失败

**问题**: docker build时出现错误

**解决方案**:
```bash
# 清理Docker缓存
docker system prune -a

# 使用no-cache重新构建
docker build --no-cache -t document-web:latest .
```

### 6. 容器无法启动

**问题**: docker-compose up后容器立即退出

**解决方案**:
```bash
# 查看容器日志
docker-compose logs document-web

# 检查容器状态
docker-compose ps

# 进入容器调试
docker-compose run document-web sh
```

---

## 性能优化建议

### 1. 启用Gzip压缩

已在nginx配置中启用，可以显著减少传输大小。

### 2. 静态资源CDN

对于生产环境，建议将静态资源部署到CDN：
```nginx
location ~* \.(js|css|png|jpg|jpeg|gif|ico)$ {
    expires 1y;
    add_header Cache-Control "public, immutable";
}
```

### 3. 开启HTTP/2

在nginx配置中启用：
```nginx
listen 443 ssl http2;
```

### 4. 数据库优化

- 为常用查询字段添加索引
- 使用连接池
- 启用查询缓存

---

## 安全建议

### 1. 修改默认密码

部署后立即修改admin默认密码。

### 2. 配置HTTPS

使用Let's Encrypt免费证书：
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### 3. 设置防火墙

```bash
# 只允许必要端口
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 4. 定期更新

定期更新系统和依赖包：
```bash
# 更新Docker镜像
docker-compose pull
docker-compose up -d --build

# 更新系统
sudo apt update && sudo apt upgrade
```

---

## 监控和日志

### 查看日志

```bash
# Docker日志
docker-compose logs -f document-web

# Nginx访问日志
tail -f /var/log/nginx/document_web_access.log

# Nginx错误日志
tail -f /var/log/nginx/document_web_error.log
```

### 健康检查

```bash
# 检查服务状态
curl http://localhost:3002/health

# 检查后端API
curl http://localhost:8001/health
```

---

## 备份和恢复

### 备份

```bash
# 备份MySQL数据库
docker-compose exec mysql mysqldump -u monitor -pmonitor123 monitor_db > backup.sql

# 备份上传文件
tar -czf uploads-backup.tar.gz Backend-后端/uploads/
```

### 恢复

```bash
# 恢复数据库
docker-compose exec -T mysql mysql -u monitor -pmonitor123 monitor_db < backup.sql

# 恢复上传文件
tar -xzf uploads-backup.tar.gz
```

---

## 升级指南

### 升级Document_Web

```bash
# 1. 备份当前版本
docker-compose exec backend mysqldump -u monitor -pmonitor123 monitor_db > backup.sql

# 2. 拉取最新代码
git pull origin main

# 3. 重新构建并启动
docker-compose up -d --build document-web

# 4. 检查服务状态
docker-compose ps
docker-compose logs -f document-web
```

---

## 技术支持

如遇到问题，请联系：
- **GitHub Issues**: [项目地址]
- **Email**: support@example.com
- **文档**: [在线文档地址]

---

**文档版本**: v1.0
**最后更新**: 2026-01-27
