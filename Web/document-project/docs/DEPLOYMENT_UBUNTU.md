# 文档管理系统 - Ubuntu 服务器部署指南

## 目录

- [系统要求](#系统要求)
- [部署前准备](#部署前准备)
- [自动化部署](#自动化部署)
- [手动部署](#手动部署)
- [SSL 证书配置](#ssl-证书配置)
- [Nginx 配置](#nginx-配置)
- [服务管理](#服务管理)
- [备份与恢复](#备份与恢复)
- [监控与日志](#监控与日志)
- [故障排查](#故障排查)

## 系统要求

### 最低配置

- **操作系统**: Ubuntu 20.04/22.04 LTS
- **CPU**: 2 核
- **内存**: 4GB RAM
- **磁盘**: 50GB 可用空间
- **网络**: 公网 IP 地址

### 推荐配置

- **操作系统**: Ubuntu 22.04 LTS
- **CPU**: 4 核+
- **内存**: 8GB+ RAM
- **磁盘**: 100GB+ SSD
- **网络**: 100Mbps+ 带宽

## 部署前准备

### 1. 服务器基础配置

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 设置时区
sudo timedatectl set-timezone Asia/Shanghai

# 安装基础工具
sudo apt install -y curl wget git vim htop
```

### 2. 克隆项目

```bash
# 克隆项目（替换为您的实际仓库地址）
cd /opt
git clone https://github.com/your-org/document-project.git
cd document-project
```

### 3. 生成安全密钥

```bash
# 运行密钥生成脚本
python scripts/generate-secrets.py
```

此脚本会生成所有必需的安全密钥并保存到 `.env` 文件中。

### 4. 验证环境变量

```bash
# 运行环境检查脚本
bash scripts/check-env.sh
```

确保所有必需的环境变量都已正确配置。

## 自动化部署

### 使用一键部署脚本

```bash
# 赋予执行权限
chmod +x scripts/deploy-ubuntu.sh

# 运行部署脚本
sudo bash scripts/deploy-ubuntu.sh
```

部署脚本会自动完成：
- Docker 和 Docker Compose 安装
- Nginx 安装和基础配置
- 防火墙配置
- 备份目录创建
- 定时任务设置
- 监控脚本配置

## 手动部署

### 1. 安装 Docker

```bash
# 更新包索引
sudo apt-get update

# 安装依赖
sudo apt-get install -y \
    apt-transport-https \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# 添加 Docker 官方 GPG 密钥
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

# 设置 Docker 仓库
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# 安装 Docker
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# 启动 Docker
sudo systemctl start docker
sudo systemctl enable docker

# 验证安装
docker --version
docker compose version
```

### 2. 安装 Nginx

```bash
sudo apt install -y nginx

# 启动 Nginx
sudo systemctl start nginx
sudo systemctl enable nginx
```

### 3. 配置防火墙

```bash
sudo ufw allow 22/tcp   # SSH
sudo ufw allow 80/tcp   # HTTP
sudo ufw allow 443/tcp  # HTTPS
sudo ufw --force enable
```

### 4. 构建前端

```bash
cd frontend/document-ui
npm install
npm run build
cd ../..
```

### 5. 启动服务

```bash
# 启动所有服务
docker compose up -d

# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f
```

## SSL 证书配置

### 使用 Let's Encrypt (免费)

```bash
# 安装 Certbot
sudo apt install -y certbot python3-certbot-nginx

# 申请证书
sudo certbot --nginx -d your-domain.com \
    --email admin@your-domain.com \
    --agree-tos \
    --redirect

# 配置自动续期
echo "0 0 */3 * * certbot renew --quiet" | sudo crontab -
```

### 使用自签名证书 (仅测试)

```bash
# 生成自签名证书
sudo mkdir -p /etc/nginx/ssl
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout /etc/nginx/ssl/selfsigned.key \
    -out /etc/ssl/certs/selfsigned.crt
```

## Nginx 配置

### 配置文件部署

```bash
# 复制 Nginx 配置
sudo cp scripts/nginx.conf /etc/nginx/sites-available/document

# 创建符号链接启用站点
sudo ln -s /etc/nginx/sites-available/document /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重载 Nginx
sudo systemctl reload nginx
```

### 配置 SSL

编辑 `/etc/nginx/sites-available/document`，更新以下配置：

```nginx
# 修改为您的域名
server_name your-domain.com;

# SSL 证书路径
ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
```

## 服务管理

### 启动服务

```bash
docker compose up -d
```

### 停止服务

```bash
docker compose down
```

### 重启服务

```bash
docker compose restart
```

### 重启特定服务

```bash
# 重启文档服务
docker compose restart document-service

# 重启认证服务
docker compose restart shared-service

# 重启前端
docker compose restart document-ui
```

### 查看日志

```bash
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f document-service

# 查看最近 100 行日志
docker compose logs --tail 100 document-service
```

### 更新服务

```bash
# 拉取最新代码
git pull

# 重新构建并启动
docker compose up -d --build

# 仅重建特定服务
docker compose up -d --build document-service
```

## 备份与恢复

### 数据库备份

#### 自动备份

备份脚本已通过定时任务配置：
- 每天凌晨 2:00 自动执行
- 备份保留 30 天
- 备份位置: `/var/backups/document-system`

#### 手动备份

```bash
# 运行备份脚本
bash scripts/backup.sh

# 查看备份文件
ls -lh /var/backups/document-system/
```

### 数据库恢复

```bash
# 列出备份文件
ls -lht /var/backups/document-system/ | head

# 恢复数据库（谨慎操作！）
bash scripts/restore.sh /var/backups/document-system/mysql_backup_YYYYMMDD_HHMMSS.sql.gz
```

## 监控与日志

### 健康检查端点

```bash
# 检查文档服务健康状态
curl http://localhost:8003/health

# 检查认证服务健康状态
curl http://localhost:8011/health
```

### 监控指标

```bash
# 获取系统指标
curl http://localhost:8003/metrics
```

### 日志位置

| 服务 | 日志位置 |
|------|----------|
| Nginx | `/var/log/nginx/` |
| 应用 | `docker compose logs` |
| 备份 | `/var/log/document-backup.log` |
| 监控 | `/var/log/service-check.log` |

### 系统监控

使用以下命令监控系统资源：

```bash
# 实时系统监控
htop

# Docker 容器资源使用
docker stats

# 磁盘使用
df -h

# 内存使用
free -h
```

## 故障排查

### 服务无法启动

```bash
# 检查环境变量
bash scripts/check-env.sh

# 查看详细日志
docker compose logs document-service

# 检查端口占用
sudo netstat -tlnp | grep -E '8003|8011|3002'

# 检查 Docker 容器状态
docker ps -a
```

### 数据库连接失败

```bash
# 检查 MySQL 容器
docker ps | grep mysql

# 进入 MySQL 容器
docker exec -it document-mysql mysql -u root -p

# 检查数据库
SHOW DATABASES;
```

### Redis 连接失败

```bash
# 检查 Redis 容器
docker ps | grep redis

# 测试 Redis 连接
docker exec -it document-redis redis-cli -a YOUR_PASSWORD ping
```

### Nginx 502 错误

```bash
# 检查后端服务状态
docker compose ps

# 测试后端服务直连
curl http://localhost:8003/health

# 重启 Nginx
sudo systemctl restart nginx
```

### 性能优化建议

1. **启用 Gzip 压缩** - Nginx 配置已包含
2. **静态资源缓存** - Nginx 配置已包含
3. **数据库索引优化** - 定期执行 `ANALYZE TABLE`
4. **Redis 持久化** - 已在 docker-compose.yml 中配置
5. **日志轮转** - 配置 logrotate

## 安全加固

### 定期更新

```bash
# 系统更新
sudo apt update && sudo apt upgrade -y

# Docker 镜像更新
docker compose pull
docker compose up -d --build
```

### 安全检查

```bash
# 检查开放的端口
sudo ufw status

# 查看登录日志
sudo lastlog

# 查看失败登录
sudo grep "Failed password" /var/log/auth.log
```

## 端口说明

| 服务 | 端口 | 说明 |
|------|------|------|
| Nginx | 80, 443 | HTTP/HTTPS 入口 |
| Document UI | 3002 | 前端（Nginx 反向代理） |
| Document API | 8003 | 文档服务 API（内部） |
| Shared API | 8011 | 认证服务 API（内部） |
| MySQL | 3308 | 数据库（内部） |
| Redis | 6381 | 缓存（内部） |

## 维护建议

### 日常维护

1. **每日**: 检查服务健康状态
2. **每周**: 检查磁盘空间使用
3. **每月**: 检查备份完整性
4. **每季度**: 审查访问日志

### 容量规划

根据用户量和数据量调整：
- Docker 容器资源限制
- 数据库连接池大小
- Redis 内存配置
- Nginx worker 数量

### 紧急联系

如遇紧急问题：
1. 检查服务状态: `docker compose ps`
2. 查看日志: `docker compose logs -f`
3. 重启服务: `docker compose restart`
4. 回滚: `git revert` + `docker compose up -d --build`

---

**文档版本**: 1.0
**更新日期**: 2024-04-02
**维护者**: DevOps Team
