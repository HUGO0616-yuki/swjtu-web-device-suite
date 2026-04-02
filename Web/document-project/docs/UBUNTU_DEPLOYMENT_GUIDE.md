# 文档管理系统 - Ubuntu 服务器部署完整指南

> 本指南提供从零开始在 Ubuntu 服务器上部署文档管理系统的完整步骤，每一步都详细说明了"为什么这么做"，帮助你理解部署的原理和最佳实践。

---

## 目录

- [前置准备](#前置准备)
- [服务器基础配置](#服务器基础配置)
- [项目部署](#项目部署)
- [SSL证书配置](#ssl证书配置)
- [Nginx反向代理配置](#nginx反向代理配置)
- [服务监控与维护](#服务监控与维护)
- [故障排查](#故障排查)
- [安全加固](#安全加固)

---

## 前置准备

### 系统要求

| 资源 | 最低配置 | 推荐配置 | 说明 |
|------|----------|----------|------|
| 操作系统 | Ubuntu 20.04 LTS | Ubuntu 22.04 LTS | 长期支持版本，稳定性更好 |
| CPU | 2核 | 4核+ | Docker 容器运行需要计算资源 |
| 内存 | 4GB | 8GB+ | MySQL 和 Redis 需要内存缓存 |
| 磁盘 | 50GB | 100GB+ SSD | 根据文档存储需求规划 |
| 网络 | 公网IP | 公网IP + 域名 | 域名用于 SSL 证书 |

**为什么这些要求？**
- **Ubuntu LTS**: 长期支持版本提供5年的安全更新，减少系统维护成本
- **CPU资源**: Docker 容器化架构需要额外的 CPU 开销
- **内存**: MySQL InnoDB 缓冲池和 Redis 缓存都需要足够内存
- **SSD磁盘**: 数据库 I/O 性能直接影响系统响应速度
- **公网IP/域名**: HTTPS 证书需要域名验证

### 准备工作清单

在开始部署前，请确保：

- [ ] 拥有 Ubuntu 服务器的 root 或 sudo 权限
- [ ] 服务器可通过 SSH 访问
- [ ] 已购买域名（可选，但强烈推荐用于 HTTPS）
- [ ] 域名 DNS 已解析到服务器 IP

---

## 服务器基础配置

### 第一步：更新系统

```bash
# 更新软件包列表
sudo apt update

# 升级已安装的软件包
sudo apt upgrade -y
```

**为什么这么做？**
- `apt update` 从软件源获取最新的软件包列表，确保安装的是最新版本
- `apt upgrade` 安装安全补丁，修复已知漏洞
- **安全考虑**: 旧版本可能包含已知安全漏洞

### 第二步：设置时区

```bash
# 设置时区为中国上海（UTC+8）
sudo timedatectl set-timezone Asia/Shanghai

# 验证时区设置
timedatectl
```

**为什么这么做？**
- 统一时间戳便于日志分析和故障排查
- 定时任务（如备份）依赖正确的时间
- 用户界面显示的时间需要准确

**预期输出示例：**
```
      Local time: 四 2026-04-02 18:00:00 CST
  Universal time: 四 2026-04-02 10:00:00 UTC
        RTC time: 四 2026-04-02 10:00:00
       Time zone: Asia/Shanghai (CST, +0800)
```

### 第三步：安装基础工具

```bash
sudo apt install -y curl wget git vim htop ufw
```

**为什么安装这些工具？**

| 工具 | 用途 | 为什么需要 |
|------|------|------------|
| `curl` | HTTP 请求工具 | 下载文件、测试 API 端点 |
| `wget` | 文件下载工具 | 下载脚本和软件包 |
| `git` | 版本控制 | 获取项目源代码 |
| `vim` | 文本编辑器 | 编辑配置文件 |
| `htop` | 系统监控 | 实时查看资源使用情况 |
| `ufw` | 防火墙管理 | 控制网络访问权限 |

### 第四步：克隆项目代码

```bash
# 创建项目目录
sudo mkdir -p /opt
cd /opt

# 克隆项目（替换为你的实际仓库地址）
sudo git clone https://github.com/your-org/document-project.git
cd document-project
```

**为什么放在 /opt 目录？**
- `/opt` 是 Linux 标准的第三方软件安装目录
- 与系统软件（`/usr`）分离，便于管理
- 避免权限问题，可以使用独立的目录结构

**替代方案：**
- `/var/www`: 传统 Web 项目目录
- `/home/user`: 个人开发环境
- `/srv`: 服务数据目录

---

## 项目部署

### 第五步：运行自动化部署脚本

```bash
# 赋予执行权限
chmod +x scripts/deploy-ubuntu.sh

# 运行部署脚本
sudo bash scripts/deploy-ubuntu.sh
```

**这个脚本会做什么？**
1. 检查系统信息（CPU、内存、磁盘）
2. 安装 Docker 和 Docker Compose
3. 安装 Nginx
4. 配置防火墙规则
5. 创建备份目录
6. 设置定时任务

**为什么使用自动化脚本？**
- 减少人为错误（手动配置容易遗漏步骤）
- 确保环境一致性（可重复部署）
- 节省时间（一次性完成所有配置）

### 第六步：生成安全密钥

```bash
# 运行密钥生成脚本
python scripts/generate-secrets.py
```

**为什么需要多个密钥？**

| 密钥 | 用途 | 长度要求 | 为什么独立？ |
|------|------|----------|--------------|
| `SECRET_KEY` | JWT 签名 | 64字符 | 用户认证令牌签名 |
| `INTERNAL_API_KEY` | 服务间通信 | 48字符 | document-service 调用 shared-service |
| `MYSQL_ROOT_PASSWORD` | 数据库管理员 | 24字符 | 数据库最高权限 |
| `MYSQL_PASSWORD` | 应用数据库连接 | 24字符 | 应用访问数据库 |
| `DOCUMENT_DB_PASSWORD` | 文档库专用 | 24字符 | 隔离不同数据库的访问 |
| `REDIS_PASSWORD` | 缓存认证 | 24字符 | 防止未授权访问缓存 |

**为什么不能使用默认密码？**
- 默认密码是公开的，任何人都可以使用
- 破产规则：一旦密码泄露，必须立即更换
- 强密码策略：长度 + 随机性 = 安全性

**脚本执行后会创建 `.env` 文件：**
```bash
# 验证 .env 文件已创建
ls -la .env
cat .env  # 查看生成的密钥（不要分享给他人！）
```

### 第七步：验证环境变量

```bash
# 运行环境检查脚本
bash scripts/check-env.sh
```

**为什么需要验证？**
- 确保所有必需的变量都已设置
- 检查密码长度是否符合安全要求
- 在启动服务前发现问题，避免启动失败

**预期输出（全部绿色 ✅）：**
```
✅ SECRET_KEY (长度: 86) - JWT 签名密钥
✅ INTERNAL_API_KEY (长度: 64) - 服务间通信密钥
✅ MYSQL_ROOT_PASSWORD (长度: 32) - MySQL root 密码
...
```

**如果出现红色 ❌：**
- 检查 `.env` 文件是否存在
- 重新运行 `generate-secrets.py`
- 手动添加缺失的变量

### 第八步：构建前端

```bash
# 进入前端目录
cd frontend/document-ui

# 安装依赖
npm install

# 构建生产版本
npm run build

# 返回项目根目录
cd ../..
```

**为什么需要构建前端？**
- Vue3 源代码需要编译成浏览器可执行的 JavaScript
- Vite 打包工具会：
  - 压缩代码（减小文件大小）
  - 合并文件（减少 HTTP 请求）
  - 生成哈希文件名（缓存优化）
  - 优化资源加载（Tree Shaking）

**构建产物：**
```
frontend/document-ui/dist/
├── index.html           # 主 HTML 文件
├── assets/
│   ├── index-abc123.js  # 打包后的 JavaScript
│   └── index-def456.css # 打包后的 CSS
```

### 第九步：启动 Docker 服务

```bash
# 启动所有服务
docker compose up -d
```

**这个命令会做什么？**
1. 读取 `docker-compose.yml` 配置
2. 拉取 Docker 镜像（MySQL、Redis、Python 基础镜像）
3. 构建自定义镜像（document-service、shared-service、document-ui）
4. 创建 Docker 网络（document-network）
5. 创建 Docker 卷（持久化数据）
6. 启动所有容器

**为什么使用 -d 参数？**
- `-d` = detached mode（后台运行）
- 不占用终端会话
- 服务持续运行，即使 SSH 断开

**验证服务状态：**
```bash
# 查看所有容器状态
docker compose ps
```

**预期输出（所有服务状态为 Up）：**
```
NAME                  STATUS    PORTS
document-mysql        Up        0.0.0.0:3308->3306/tcp
document-redis        Up        0.0.0.0:6381->6379/tcp
document-shared-service   Up    0.0.0.0:8011->8001/tcp
document-service      Up        0.0.0.0:8003->8003/tcp
document-ui           Up        0.0.0.0:3002->80/tcp
```

**如果某个服务显示 Exit 或 Restarting：**
```bash
# 查看该服务的日志
docker compose logs <service-name>

# 示例：查看 document-service 日志
docker compose logs document-service
```

### 第十步：初始化数据库数据

```bash
# 初始化共享服务数据（角色和管理员）
docker compose exec shared-service python -m app.init_data

# 初始化文档服务数据（硬盘和默认项目）
docker compose exec document-service python -m app.init_data
```

**为什么需要初始化？**

| 初始化 | 创建的数据 | 为什么需要 |
|--------|------------|------------|
| shared-service | 4个角色（root_super_admin, super_admin, projects_admin, user） | RBAC 权限系统基础 |
| shared-service | 超级管理员账号 | 首次登录需要 |
| document-service | 默认存储硬盘 | 文件存储位置 |
| document-service | 默认项目 | 新用户加入的目标 |

**默认管理员账号（在 init_data 中创建）：**
- 用户名：`admin`
- 密码：`admin123`（首次登录后请立即修改！）
- 角色：`root_super_admin`

**为什么默认密码不安全？**
- 默认密码在代码仓库中是公开的
- 任何人都可以使用 admin/admin123 登录
- **生产环境必须立即修改！**

---

## SSL证书配置

### 第十一步：配置域名 DNS

在开始之前，确保域名已正确解析：

```bash
# 检查域名解析
nslookup your-domain.com
# 或
dig your-domain.com
```

**预期输出：**
```
Server:  8.8.8.8
Address: 8.8.8.8#53

Non-authoritative answer:
Name:    your-domain.com
Address: YOUR_SERVER_IP
```

**为什么需要 DNS 解析？**
- Let's Encrypt 验证域名所有权
- SSL 证书绑定到特定域名
- 用户通过域名访问（而不是 IP）

### 第十二步：安装 Certbot

```bash
# 安装 Certbot 和 Nginx 插件
sudo apt install -y certbot python3-certbot-nginx
```

**什么是 Certbot？**
- Let's Encrypt 官方推荐的证书申请工具
- 自动验证域名所有权
- 自动配置 Nginx SSL
- 自动续期证书（通过 cron）

### 第十三步：申请 SSL 证书

```bash
# 申请证书（替换为你的域名和邮箱）
sudo certbot --nginx -d your-domain.com \
    --email admin@your-domain.com \
    --agree-tos \
    --redirect
```

**参数说明：**

| 参数 | 作用 | 为什么需要 |
|------|------|------------|
| `--nginx` | 使用 Nginx 插件 | 自动配置 Nginx SSL |
| `-d` | 指定域名 | 证书绑定到该域名 |
| `--email` | 联系邮箱 | 证书过期提醒 |
| `--agree-tos` | 同意服务条款 | 必须同意才能申请 |
| `--redirect` | HTTP 重定向到 HTTPS | 强制使用 HTTPS |

**为什么必须使用 HTTPS？**
- **数据加密**: 防止密码和文档内容被窃听
- **身份验证**: 确保用户连接到真实服务器
- **SEO 优化**: 搜索引擎优先收录 HTTPS 网站
- **浏览器信任**: 否则浏览器会显示"不安全"警告

**Certbot 会做什么？**
1. 连接到 Let's Encrypt 服务器
2. 在 `/var/www/html` 创建临时验证文件
3. Let's Encrypt 访问 `http://your-domain.com/.well-known/...` 验证域名
4. 生成 SSL 证书（有效期 90 天）
5. 修改 Nginx 配置，启用 443 端口
6. 配置 HTTP 到 HTTPS 重定向

**预期输出：**
```
Successfully received certificate.
Certificate is saved at: /etc/letsencrypt/live/your-domain.com/fullchain.pem
Key is saved at:         /etc/letsencrypt/live/your-domain.com/privkey.pem
```

### 第十四步：配置证书自动续期

```bash
# 添加自动续期定时任务
echo "0 0 */3 * * certbot renew --quiet" | sudo crontab -
```

**为什么需要自动续期？**
- Let's Encrypt 证书有效期只有 90 天
- 手动续期容易忘记
- 每 3 天尝试续期，确保不会过期

**验证续期任务：**
```bash
sudo crontab -l
```

**预期输出：**
```
0 0 */3 * * certbot renew --quiet
```

**手动测试续期（不实际续期）：**
```bash
sudo certbot renew --dry-run
```

---

## Nginx反向代理配置

### 第十五步：部署 Nginx 配置

```bash
# 复制 Nginx 配置文件
sudo cp scripts/nginx.conf /etc/nginx/sites-available/document

# 创建符号链接启用站点
sudo ln -s /etc/nginx/sites-available/document /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重载 Nginx
sudo systemctl reload nginx
```

**为什么需要反向代理？**

```
用户 → Nginx (80/443) → Backend Services (8003/8011)
                          ↓
                      防火墙保护
```

**好处：**
1. **统一入口**: 用户只需访问域名，不需要记住多个端口
2. **SSL 终止**: Nginx 处理 HTTPS，后端使用 HTTP（减轻负担）
3. **负载均衡**: 未来可以部署多个后端实例
4. **静态文件缓存**: Nginx 缓存静态资源，减轻后端压力
5. **安全防护**: 隐藏后端端口，减少攻击面

**Nginx 配置文件结构：**
```nginx
# 上游服务器定义
upstream document_backend {
    server 127.0.0.1:8003;  # 后端服务地址
}

# HTTP 服务器（重定向到 HTTPS）
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

# HTTPS 服务器
server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL 证书配置
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # 前端代理
    location / {
        proxy_pass http://127.0.0.1:3002;
    }

    # API 代理
    location /api/ {
        proxy_pass http://127.0.0.1:8003;
    }
}
```

**为什么这样配置？**

| 配置项 | 作用 | 原因 |
|--------|------|------|
| `http2` | 启用 HTTP/2 | 多路复用，提升性能 |
| `ssl_certificate` | 证书路径 | Let's Encrypt 自动生成 |
| `proxy_pass` | 后端地址 | 转发请求到 Docker 容器 |
| `return 301` | HTTP 重定向 | 强制使用 HTTPS |

---

## 服务监控与维护

### 第十六步：配置自动备份

```bash
# 备份脚本已通过部署脚本添加到 crontab
# 查看备份任务
sudo crontab -l | grep backup
```

**默认备份策略：**
- 每天凌晨 2:00 自动执行
- 备份文件保存在 `/var/backups/document-system/`
- 保留最近 30 天的备份
- 使用 gzip 压缩，节省空间

**为什么需要自动备份？**
- 数据丢失风险：硬件故障、人为错误、恶意攻击
- 业务连续性：快速恢复服务
- 合规要求：某些行业要求数据保留

**手动执行备份：**
```bash
# 运行备份脚本
bash scripts/backup.sh

# 查看备份文件
ls -lh /var/backups/document-system/
```

**预期输出：**
```
-rw-r--r-- 1 root root 1.2M  4月  2 02:00 mysql_backup_20260402_020000.sql.gz
```

### 第十七步：配置服务健康监控

```bash
# 监控脚本已通过部署脚本创建
# 位置：/usr/local/bin/check-services.sh

# 查看监控任务
sudo crontab -l | grep check-services
```

**监控机制：**
- 每 5 分钟检查一次服务状态
- 如果服务未运行，记录到 `/var/log/service-check.log`
- 日志格式：`[2026-04-02 18:00:00] 警告: document-service 未运行`

**为什么需要健康检查？**
- 及时发现服务异常
- 自动化运维，减少人工巡检
- 便于故障定位

**手动检查服务健康：**
```bash
# 检查共享服务健康
curl http://localhost:8011/health

# 检查文档服务健康
curl http://localhost:8003/health

# 查看系统指标
curl http://localhost:8003/metrics
```

**健康检查响应示例：**
```json
{
  "status": "healthy",
  "timestamp": "2026-04-02T10:00:00Z",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "shared_service": "ok"
  }
}
```

### 第十八步：查看日志

```bash
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f document-service

# 查看最近 100 行日志
docker compose logs --tail 100 document-service

# 查看实时日志并过滤关键字
docker compose logs -f document-service | grep ERROR
```

**为什么需要查看日志？**
- 故障排查：错误信息、堆栈跟踪
- 性能分析：慢查询、响应时间
- 安全审计：访问记录、异常登录

**日志文件位置：**
| 服务 | 容器内路径 | 宿主机映射 |
|------|------------|------------|
| document-service | `/app/logs/` | Docker 卷 `document_logs` |
| shared-service | `/app/logs/` | Docker 卷 `document_shared_logs` |
| Nginx | `/var/log/nginx/` | 宿主机直接访问 |
| 备份 | - | `/var/log/document-backup.log` |
| 监控 | - | `/var/log/service-check.log` |

**进入容器查看日志：**
```bash
# 进入 document-service 容器
docker compose exec document-service bash

# 查看应用日志
ls -la /app/logs/
cat /app/logs/app.log
```

---

## 故障排查

### 问题 1：服务无法启动

**症状：**
```bash
docker compose ps
# 显示 Status: Exit 1 或 Restarting
```

**排查步骤：**

1. **检查环境变量**
   ```bash
   bash scripts/check-env.sh
   ```
   - 确保所有必需的变量都已设置
   - 检查变量值是否正确（无多余空格、特殊字符）

2. **查看详细日志**
   ```bash
   docker compose logs document-service
   docker compose logs shared-service
   ```
   - 查找错误信息（`ERROR`、`Traceback`）
   - 常见错误：数据库连接失败、端口被占用

3. **检查端口占用**
   ```bash
   sudo netstat -tlnp | grep -E '8003|8011|3002|3308|6381'
   ```
   - 如果端口被占用，修改 `docker-compose.yml` 中的端口映射
   - 或停止占用端口的进程

4. **检查 Docker 资源**
   ```bash
   docker system df
   ```
   - 如果磁盘空间不足，清理未使用的镜像和卷
   - `docker system prune -a`

**常见原因和解决方案：**

| 错误信息 | 原因 | 解决方案 |
|---------|------|---------|
| `Connection refused` | 数据库未启动 | `docker compose up -d mysql` |
| `Port already in use` | 端口冲突 | 修改 `docker-compose.yml` 端口 |
| `Permission denied` | 文件权限问题 | `chmod +x scripts/*.sh` |
| `Out of memory` | 内存不足 | 增加 swap 或升级服务器 |

### 问题 2：数据库连接失败

**症状：**
- 应用日志显示 `Can't connect to MySQL server`
- 健康检查返回 `database: failed`

**排查步骤：**

1. **检查 MySQL 容器状态**
   ```bash
   docker compose ps mysql
   ```
   - 确保容器状态为 `Up`
   - 如果是 `Exit`，查看日志：`docker compose logs mysql`

2. **测试数据库连接**
   ```bash
   docker compose exec mysql mysql -u root -p
   ```
   - 输入 `.env` 中的 `MYSQL_ROOT_PASSWORD`
   - 如果连接失败，密码可能错误

3. **检查数据库初始化**
   ```bash
   docker compose exec mysql mysql -u root -p -e "SHOW DATABASES;"
   ```
   - 确保存在 `document_db` 和 `document_shared_db`
   - 如果不存在，检查 `sql/init.sql` 是否正确挂载

4. **检查网络连接**
   ```bash
   docker network ls
   docker network inspect document-project_document-network
   ```
   - 确保所有服务都在同一网络
   - 容器间使用服务名称（`mysql`、`redis`）通信

### 问题 3：前端无法访问 API

**症状：**
- 浏览器控制台显示 `CORS error`
- 网络请求返回 `404` 或 `502`

**排查步骤：**

1. **检查 CORS 配置**
   ```bash
   # 查看 .env 中的 CORS_ORIGINS
   grep CORS_ORIGINS .env
   ```
   - 确保包含前端域名
   - 格式：`https://your-domain.com,http://localhost:3002`

2. **检查 Nginx 配置**
   ```bash
   sudo nginx -t
   sudo cat /etc/nginx/sites-enabled/document
   ```
   - 确保 `location /api/` 正确配置
   - `proxy_pass` 应指向后端服务

3. **测试后端直连**
   ```bash
   curl http://localhost:8003/health
   curl http://localhost:8011/health
   ```
   - 如果直连成功，问题在 Nginx 配置
   - 如果直连失败，问题在后端服务

4. **查看浏览器控制台**
   - Network 标签：查看请求 URL、状态码、响应头
   - Console 标签：查看 JavaScript 错误

### 问题 4：SSL 证书错误

**症状：**
- 浏览器显示"连接不安全"
- `ERR_SSL_PROTOCOL_ERROR`

**排查步骤：**

1. **检查证书状态**
   ```bash
   sudo certbot certificates
   ```
   - 查看证书有效期
   - 确保证书路径正确

2. **检查 Nginx SSL 配置**
   ```bash
   sudo cat /etc/nginx/sites-enabled/document | grep ssl_certificate
   ```
   - 路径应指向：`/etc/letsencrypt/live/your-domain.com/`

3. **测试续期**
   ```bash
   sudo certbot renew --dry-run
   ```
   - 如果失败，检查 DNS 解析和防火墙规则

4. **重新申请证书**
   ```bash
   sudo certbot --nginx -d your-domain.com --force-renewal
   ```

### 问题 5：磁盘空间不足

**症状：**
- `df -h` 显示磁盘使用率 90%+
- Docker 报错 `no space left on device`

**排查步骤：**

1. **查看磁盘使用**
   ```bash
   df -h
   du -sh /var/lib/docker
   ```
   - Docker 镜像和卷占用大量空间

2. **清理未使用的 Docker 资源**
   ```bash
   # 清理未使用的镜像
   docker image prune -a

   # 清理未使用的卷
   docker volume prune

   # 清理未使用的网络
   docker network prune

   # 清理所有未使用的资源
   docker system prune -a --volumes
   ```
   - **警告**: 删除卷会丢失数据，确保已备份

3. **清理日志文件**
   ```bash
   # 清理 Docker 日志
   truncate -s 0 /var/lib/docker/containers/*/*-json.log

   # 清理应用日志
   docker compose exec document-service truncate -s 0 /app/logs/*.log
   ```

4. **迁移数据到更大的磁盘**
   ```bash
   # 停止服务
   docker compose down

   # 移动 Docker 数据目录
   sudo mv /var/lib/docker /new/path/docker

   # 创建符号链接
   sudo ln -s /new/path/docker /var/lib/docker

   # 重启服务
   docker compose up -d
   ```

---

## 安全加固

### 防火墙配置

```bash
# 启用防火墙
sudo ufw enable

# 查看状态
sudo ufw status
```

**推荐规则（已通过 deploy-ubuntu.sh 配置）：**
```bash
# 允许 SSH（管理端口）
sudo ufw allow 22/tcp

# 允许 HTTP
sudo ufw allow 80/tcp

# 允许 HTTPS
sudo ufw allow 443/tcp

# 拒绝其他所有入站连接
sudo ufw default deny incoming
```

**为什么只开放 80/443？**
- **最小权限原则**: 只开放必要的端口
- **减少攻击面**: 攻击者无法直接访问后端服务
- **Nginx 反向代理**: 公网流量只经过 Nginx

### 安全检查清单

部署完成后，请执行以下检查：

- [ ] 修改默认管理员密码（admin/admin123）
- [ ] 确认所有服务使用强密码（`.env` 文件）
- [ ] 验证防火墙只开放 80、443、22 端口
- [ ] 确认 SSL 证书有效且自动续期已配置
- [ ] 检查备份定时任务正常运行
- [ ] 验证健康检查监控已启用
- [ ] 确认 CORS 配置只允许信任的域名
- [ ] 检查日志文件无异常错误
- [ ] 测试用户登录和文档上传功能

### 生产环境额外建议

1. **启用失败登录锁定**
   - 已在代码中实现：`LOGIN_MAX_FAILURES=5`
   - 15分钟内失败 5 次将锁定账户

2. **定期更新系统**
   ```bash
   # 每月执行一次
   sudo apt update && sudo apt upgrade -y
   ```

3. **监控日志异常**
   ```bash
   # 查看失败登录
   sudo grep "Failed password" /var/log/auth.log

   # 查看 Nginx 异常访问
   sudo grep "error" /var/log/nginx/error.log
   ```

4. **数据备份验证**
   ```bash
   # 每月测试一次恢复流程
   bash scripts/restore.sh /var/backups/document-system/latest_backup.sql.gz
   ```

---

## 附录：常用命令

### Docker 服务管理

```bash
# 启动所有服务
docker compose up -d

# 停止所有服务
docker compose down

# 重启特定服务
docker compose restart document-service

# 查看服务状态
docker compose ps

# 查看资源使用
docker stats
```

### 日志查看

```bash
# 实时日志
docker compose logs -f

# 最近 100 行
docker compose logs --tail 100

# 过滤 ERROR
docker compose logs | grep ERROR
```

### 数据库操作

```bash
# 进入 MySQL
docker compose exec mysql mysql -u root -p

# 查看数据库
SHOW DATABASES;

# 备份数据库
docker compose exec mysql mysqldump -u root -p document_db > backup.sql

# 恢复数据库
docker compose exec -T mysql mysql -u root -p document_db < backup.sql
```

### 系统监控

```bash
# CPU 和内存
htop

# 磁盘使用
df -h

# Docker 资源
docker system df

# 网络连接
sudo netstat -tlnp
```

---

## 支持与反馈

如遇到部署问题，请：

1. 查看本文档的[故障排查](#故障排查)章节
2. 检查服务日志：`docker compose logs -f`
3. 查看系统日志：`sudo journalctl -xe`
4. 提交 Issue 到项目仓库（包含错误日志和环境信息）

---

**文档版本**: 1.0
**更新日期**: 2026-04-02
**维护者**: DevOps Team
