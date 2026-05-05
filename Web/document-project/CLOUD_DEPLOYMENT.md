# 云服务器部署指南

本文档详细说明如何将文档管理系统部署到云服务器上，实现公网访问。

## 📋 前置要求

### 服务器配置建议

| 配置项 | 最低配置 | 推荐配置 | 说明 |
|--------|----------|----------|------|
| CPU | 2核 | 4核 | 50+ 用户建议 4 核 |
| 内存 | 4GB | 8GB | MySQL 占用较高 |
| 硬盘 | 40GB SSD | 100GB SSD | 根据文档存储需求 |
| 带宽 | 5Mbps | 10Mbps+ | 影响文件上传速度 |
| 操作系统 | Ubuntu 20.04+ | Ubuntu 22.04 LTS | 本指南基于 Ubuntu |

### 本地环境准备

- Git 客户端
- SSH 客户端（推荐 PuTTY 或 OpenSSH）
- 文本编辑器

## 🚀 快速部署

### 1. 服务器初始化

连接到您的云服务器：

```bash
# 替换为您的服务器 IP
ssh root@YOUR_SERVER_IP
```

运行自动部署脚本（项目已包含）：

```bash
# 下载项目到本地后，上传脚本到服务器
scp deploy-cloud.sh root@YOUR_SERVER_IP:/tmp/

# 在服务器上执行
ssh root@YOUR_SERVER_IP
cd /tmp
bash deploy-cloud.sh
```

脚本会自动完成：
- ✅ Docker 和 Docker Compose 安装
- ✅ 防火墙配置（开放 80/443 端口）
- ✅ Fail2Ban 入侵防护
- ✅ 项目目录创建
- ✅ 安全密钥生成

### 2. 上传项目文件

在本地执行：

```bash
# 压缩项目文件（排除 node_modules 等）
tar -czf document-system.tar.gz \
  --exclude=node_modules \
  --exclude=.git \
  --exclude=dist \
  --exclude=__pycache__ \
  .

# 上传到服务器
scp document-system.tar.gz root@YOUR_SERVER_IP:/tmp/

# 在服务器上解压
ssh root@YOUR_SERVER_IP
cd /opt
tar -xzf /tmp/document-system.tar.gz
cd document-system
```

### 3. 配置环境变量

```bash
# 复制环境变量模板
cp .env.cloud.example .env

# 编辑配置文件
nano .env
```

**必填项：**

```bash
# 数据库密码（使用脚本生成的密码）
MYSQL_ROOT_PASSWORD=<脚本生成的密码>
MYSQL_PASSWORD=<脚本生成的密码>
DOCUMENT_DB_PASSWORD=<脚本生成的密码>
REDIS_PASSWORD=<脚本生成的密码>

# 安全密钥（使用脚本生成的密钥）
SECRET_KEY=<脚本生成的密钥>
INTERNAL_API_KEY=<脚本生成的密钥>

# 管理员账户（首次启动创建）
BOOTSTRAP_ADMIN_USERNAME=admin
BOOTSTRAP_ADMIN_PASSWORD=<设置管理员密码>
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_NICKNAME=超级管理员

# CORS 配置（重要！）
# 如果没有域名，使用服务器公网 IP
CORS_ORIGINS=http://YOUR_SERVER_IP,http://localhost
```

### 4. 构建前端

```bash
cd /opt/document-system/frontend/document-ui

# 安装依赖
npm install

# 构建生产版本
npm run build

# 验证构建产物
ls -la dist/
```

### 5. 启动服务

```bash
cd /opt/document-system

# 使用云服务器优化配置启动
docker compose -f docker-compose-cloud.yml up -d

# 查看服务状态
docker compose -f docker-compose-cloud.yml ps

# 查看启动日志
docker compose -f docker-compose-cloud.yml logs -f
```

等待所有服务启动完成（约 2-3 分钟）。

### 6. 初始化数据库

```bash
# 等待 MySQL 就绪
docker exec document-mysql mysql -uroot -p${MYSQL_ROOT_PASSWORD} -e "SHOW DATABASES;"

# 执行初始化脚本
docker exec document-mysql mysql -uroot -p${MYSQL_ROOT_PASSWORD} document_shared_db < sql/init.sql

# 创建共享服务数据
docker exec document-shared-service python -m app.init_data

# 创建文档服务数据
docker exec document-service python -m app.init_data
```

### 7. 访问系统

在浏览器中打开：

```
http://YOUR_SERVER_IP
```

使用管理员账户登录：
- 用户名：`admin`
- 密码：`.env` 中配置的 `BOOTSTRAP_ADMIN_PASSWORD`

## 🔧 配置优化

### 针对 2核4G 服务器的优化

当前配置已针对 2核4G 服务器优化：

#### 资源分配

| 服务 | CPU 限制 | 内存限制 | Worker 数 |
|------|----------|----------|-----------|
| Nginx | 0.3 核 | 200MB | - |
| Shared Service | 0.5 核 | 350MB | 1 |
| Document Service | 1.5 核 | 900MB | 2 |
| MySQL | 0.8 核 | 800MB | - |
| Redis | 0.3 核 | 250MB | - |

**总计：** ~3.4 核 / ~2.5GB（预留 1.5GB 给系统）

#### 数据库连接池

```bash
# .env 中配置
DB_POOL_SIZE=5          # 每个服务 5 个连接
DB_MAX_OVERFLOW=5       # 最多额外 5 个连接
# 总计：(5+5) * 3 个服务 = 30 个连接
```

#### MySQL 缓存配置

`config/mysql.cnf` 已优化：

```ini
innodb_buffer_pool_size=400M      # 50% MySQL 内存
innodb_buffer_pool_instances=2    # 匹配 CPU 核心数
innodb_flush_log_at_trx_commit=2  # 性能优先
```

### 并发性能调优

**如果并发用户超过 50 人，建议：**

1. **升级服务器配置** 到 4核8G
2. **增加 Worker 数量**：

```bash
# .env 中修改
SHARED_WORKERS=2          # 共享服务 worker 数
DOCUMENT_WORKERS=4        # 文档服务 worker 数

# 重启服务
docker compose -f docker-compose-cloud.yml up -d
```

3. **优化 MySQL 连接数**：

```ini
# config/mysql.cnf
max_connections=200
```

## 🔐 安全配置

### 防火墙规则

默认已配置：

```bash
# 查看防火墙状态
ufw status

# 只开放必要端口
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
```

### Fail2Ban 入侵防护

已配置自动封禁：
- SSH：3 次失败后封禁 1 小时
- HTTP 认证：5 次失败后封禁 1 小时

```bash
# 查看被封禁 IP
fail2ban-client status sshd

# 解封 IP
fail2ban-client set sshd unbanip IP_ADDRESS
```

### SSL/HTTPS 配置（推荐）

**如果有域名，启用 HTTPS：**

1. 安装 Certbot：

```bash
apt-get install certbot python3-certbot-nginx
```

2. 申请证书：

```bash
certbot --nginx -d your-domain.com
```

3. 更新 Nginx 配置：

```bash
nano config/nginx-cloud.conf
# 取消 HTTPS server 块的注释
# 替换 your-domain.com 为实际域名
```

4. 重启 Nginx：

```bash
docker restart document-nginx
```

5. 配置自动续期：

```bash
certbot renew --dry-run
echo "0 0 * * * certbot renew --quiet" | crontab -
```

## 📊 监控和维护

### 查看服务状态

```bash
# 所有容器状态
docker compose -f docker-compose-cloud.yml ps

# 实时日志
docker compose -f docker-compose-cloud.yml logs -f

# 特定服务日志
docker compose -f docker-compose-cloud.yml logs -f document-service
docker compose -f docker-compose-cloud.yml logs -f mysql
```

### 资源监控

```bash
# 容器资源使用
docker stats

# 系统资源
htop
df -h
free -h
```

### Nginx 状态监控

```bash
# 访问状态页面（仅本地）
curl http://localhost/nginx_status

# 访问日志
tail -f /var/lib/docker/volumes/document-project_document_nginx_logs/_data/access.log
```

### 数据库备份

```bash
# 手动备份
docker exec document-mysql mysqldump -uroot -p${MYSQL_ROOT_PASSWORD} \
  --all-databases > backup_$(date +%Y%m%d).sql

# 自动备份（每天凌晨 2 点）
echo "0 2 * * * docker exec document-mysql mysqldump -uroot -p\${MYSQL_ROOT_PASSWORD} --all-databases > /backup/\$(date +\%Y\%m\%d).sql" | crontab -
```

## 🔧 故障排查

### 服务无法启动

```bash
# 查看详细错误
docker compose -f docker-compose-cloud.yml logs SERVICE_NAME

# 检查配置
docker compose -f docker-compose-cloud.yml config

# 重新构建
docker compose -f docker-compose-cloud.yml up -d --build
```

### 数据库连接失败

```bash
# 检查 MySQL 是否就绪
docker exec document-mysql mysql -uroot -p${MYSQL_ROOT_PASSWORD} -e "SELECT 1"

# 检查网络
docker network inspect document-project_document-network
```

### 502 Bad Gateway

```bash
# 检查后端服务状态
docker compose -f docker-compose-cloud.yml ps
docker compose -f docker-compose-cloud.yml logs document-service
docker compose -f docker-compose-cloud.yml logs shared-service
```

### 内存不足

```bash
# 查看内存使用
free -h
docker stats --no-stream

# 调整服务资源限制（编辑 docker-compose-cloud.yml）
deploy:
  resources:
    limits:
      memory: 500M  # 降低内存限制
```

## 📦 更新升级

### 更新代码

```bash
# 1. 备份数据
docker exec document-mysql mysqldump -uroot -p${MYSQL_ROOT_PASSWORD} --all-databases > backup.sql

# 2. 拉取新代码
git pull

# 3. 重新构建前端
cd frontend/document-ui && npm run build

# 4. 更新服务
cd /opt/document-system
docker compose -f docker-compose-cloud.yml up -d --build

# 5. 清理旧镜像
docker image prune -a
```

## 📞 支持

如遇问题，请检查：

1. ✅ 防火墙是否开放 80/443 端口
2. ✅ Docker 服务是否运行：`systemctl status docker`
3. ✅ 容器是否正常：`docker ps`
4. ✅ 日志是否有错误：`docker logs CONTAINER_ID`
5. ✅ 端口是否被占用：`netstat -tulpn | grep -E ':(80|443|8003|8011)'`

---

**部署完成后，请立即修改默认管理员密码！**
