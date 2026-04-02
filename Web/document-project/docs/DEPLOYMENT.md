# 部署指南

## 概述

本文档介绍如何部署文档管理系统到生产环境。

配套文档：

- [发布 Runbook](DEPLOY_RUNBOOK.md)
- [部署报告约定](DEPLOY_REPORTS.md)

---

## 1. 系统要求

### 1.1 硬件要求

| 配置 | 最低要求 | 推荐配置 |
|-----|---------|---------|
| CPU | 2核 | 4核+ |
| 内存 | 4GB | 8GB+ |
| 存储 | 50GB | 根据文档量规划 |

### 1.2 软件要求

- Docker 20.10+
- Docker Compose 2.0+
- Git

### 1.3 端口要求

确保以下端口可用：
- 3002: 前端服务
- 8003: 文档服务
- 8011: 认证服务
- 3308: MySQL
- 6381: Redis

---

## 2. 快速部署

### 2.1 获取代码

```bash
git clone <repository_url>
cd document-project
```

### 2.2 配置环境变量

按部署场景复制并编辑环境变量文件：

```bash
# Linux 生产部署
cp scripts/deploy/production.env.example scripts/deploy/production.env
```

```powershell
# Windows 自托管 6 盘部署
Copy-Item scripts\deploy\6disk.env.example scripts\deploy\6disk.env
```

```bash
# 本地开发或联调
cp backend/document-service/.env.example backend/document-service/.env
cp backend/shared-service/.env.example backend/shared-service/.env
```

### 2.3 启动服务

**Windows 自托管（6 盘）:**
```cmd
Start-Deploy.bat deploy
```

**Linux 生产部署:**
```bash
bash scripts/deploy/deploy-linux.sh scripts/deploy/production.env
```

**本地开发或联调:**
```bash
chmod +x start.sh
./start.sh
```

**或手动启动:**

```bash
docker compose up -d --build
```

### 2.4 初始化数据

统一发布脚本和 `start.sh` 都会自动执行 `init_data`。
只有手动启动容器时，才需要额外手工初始化：

```bash
# 初始化角色和管理员账号
docker compose exec shared-service python -m app.init_data

# 初始化硬盘和默认项目
docker compose exec document-service python -m app.init_data
```

---

## 3. 详细配置

### 3.1 MySQL 配置

编辑 `docker-compose.yml`:

```yaml
mysql:
  image: mysql:8.0
  environment:
    MYSQL_ROOT_PASSWORD: your_secure_password
    MYSQL_DATABASE: document_db
  volumes:
    - mysql_data:/var/lib/mysql
    - ./sql/init.sql:/docker-entrypoint-initdb.d/init.sql
  ports:
    - "3308:3306"
```

### 3.2 Redis 配置

```yaml
redis:
  image: redis:7.0-alpine
  volumes:
    - redis_data:/data
  ports:
    - "6381:6379"
```

### 3.3 后端服务配置

**document-service/.env:**
```env
DATABASE_URL=mysql+pymysql://root:password@mysql:3306/document_db
REDIS_URL=redis://redis:6379/0
SHARED_SERVICE_URL=http://shared-service:8011
JWT_SECRET_KEY=your_secret_key
JWT_ALGORITHM=HS256
```

**shared-service/.env:**
```env
DATABASE_URL=mysql+pymysql://root:password@mysql:3306/document_shared_db
REDIS_URL=redis://redis:6379/0
JWT_SECRET_KEY=your_secret_key
JWT_ALGORITHM=HS256
```

### 3.4 前端配置

**frontend/document-ui/.env.production:**
```env
VITE_API_BASE_URL=http://your-server:8003
VITE_SHARED_API_URL=http://your-server:8011
```

---

## 4. 存储硬盘配置

### 4.1 添加新硬盘

1. 物理挂载硬盘到服务器
2. 创建挂载目录：
```bash
sudo mkdir -p /data/disks/disk1
sudo chown 1000:1000 /data/disks/disk1
```

3. 更新 docker-compose.yml 挂载：
```yaml
document-service:
  volumes:
    - /data/disks/disk1:/data/disk1
```

4. 在管理界面添加硬盘配置

### 4.2 硬盘容量规划

| 文档量级 | 推荐容量 |
|---------|---------|
| 小型（<1000） | 100GB |
| 中型（1000-10000） | 500GB |
| 大型（>10000） | 1TB+ |

---

## 5. SSL/HTTPS 配置

### 5.1 使用 Nginx 反向代理

```nginx
server {
    listen 443 ssl;
    server_name your-domain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://localhost:3002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/ {
        proxy_pass http://localhost:8003;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;

        # 大文件上传配置
        client_max_body_size 100M;
    }
}
```

### 5.2 使用 Let's Encrypt

```bash
sudo certbot --nginx -d your-domain.com
```

---

## 6. 备份策略

### 6.1 数据库备份

创建定时任务：

```bash
# /etc/cron.daily/backup-mysql
#!/bin/bash
BACKUP_DIR=/backup/mysql
DATE=$(date +%Y%m%d)
mysqldump -u root -ppassword document_db > $BACKUP_DIR/document_db_$DATE.sql
mysqldump -u root -ppassword document_shared_db > $BACKUP_DIR/shared_db_$DATE.sql
# 保留最近7天
find $BACKUP_DIR -name "*.sql" -mtime +7 -delete
```

### 6.2 文件备份

```bash
# /etc/cron.daily/backup-files
#!/bin/bash
BACKUP_DIR=/backup/files
DATE=$(date +%Y%m%d)
rsync -av /data/disks/ $BACKUP_DIR/files_$DATE/
# 保留最近7天
find $BACKUP_DIR -type d -name "files_*" -mtime +7 -exec rm -rf {} +
```

---

## 7. 监控与日志

### 7.1 查看服务状态

```bash
docker compose ps
```

### 7.2 查看日志

```bash
# 所有服务日志
docker compose logs -f

# 特定服务日志
docker compose logs -f document-service
docker compose logs -f shared-service
```

### 7.3 日志文件位置

容器内日志：
- `/app/logs/` - 应用日志
- `/app/uvicorn.out.log` - 标准输出
- `/app/uvicorn.err.log` - 错误输出

### 7.4 健康检查

```bash
# 检查服务健康
curl http://localhost:8003/health
curl http://localhost:8011/health
```

### 7.5 发布报告

发布脚本会生成：

- `preflight.json`
- `smoke.json`
- `deploy_summary.json`

默认目录：

```bash
.deploy-reports/YYYYMMDD_HHMMSS/
```

可通过 `DEPLOY_REPORT_DIR` 覆盖。

---

## 8. 更新部署

### 8.1 拉取最新代码

```bash
git pull origin main
```

### 8.2 重新构建并部署

```bash
docker compose down
docker compose up -d --build
```

### 8.3 数据库迁移

如有数据库变更：
```bash
cd sql/migrations
# 执行迁移脚本
```

---

## 9. 故障排除

### 9.1 服务无法启动

```bash
# 查看详细日志
docker compose logs document-service

# 检查配置
docker compose config
```

### 9.2 数据库连接失败

```bash
# 检查 MySQL 状态
docker compose ps mysql

# 检查连接
docker compose exec document-service python -c "from app.database import engine; engine.connect()"
```

### 9.3 前端无法访问 API

1. 检查 CORS 配置
2. 检查 Nginx 代理配置
3. 检查防火墙规则

### 9.4 上传失败

1. 检查硬盘空间
2. 检查文件权限
3. 检查文件大小限制

---

## 10. 安全建议

1. **修改默认密码**：部署后立即修改所有默认密码
2. **启用防火墙**：只开放必要端口
3. **定期备份**：配置自动备份任务
4. **更新依赖**：定期更新系统和依赖包
5. **监控日志**：设置日志告警

---

## 11. 性能优化

### 11.1 数据库优化

```sql
-- 添加索引
CREATE INDEX idx_documents_project ON documents(project_id);
CREATE INDEX idx_documents_status ON documents(status);
```

### 11.2 Redis 缓存

确保 Redis 配置正确，统计等数据会自动缓存。

### 11.3 Nginx 优化

```nginx
# 启用 gzip
gzip on;
gzip_types text/plain application/json application/javascript text/css;

# 静态文件缓存
location ~* \.(js|css|png|jpg|jpeg|gif|ico)$ {
    expires 30d;
}
```

---

## 12. 联系支持

部署问题请联系技术支持团队。
