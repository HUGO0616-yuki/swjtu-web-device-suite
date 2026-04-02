# 环境变量配置文档

本文档描述了文档管理系统所有可配置的环境变量。

## 配置文件位置

- 后端服务: `backend/*/app/config.py`
- Docker Compose: `docker-compose.yml`
- 环境变量文件: `.env` (需要创建，参考 `.env.example`)

## 环境变量分类

### 1. 基础服务配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `APP_ENV` | `development` | 运行环境: `development`, `production`, `testing` |
| `DEBUG` | `true` | 调试模式，生产环境应设为 `false` |
| `SERVICE_NAME` | - | 服务名称 (shared/document) |
| `SERVICE_PORT` | - | 服务端口 |

### 2. 数据库配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `DATABASE_URL` | - | 数据库连接字符串 |
| `DATABASE_POOL_SIZE` | `5` | 连接池大小 |
| `DATABASE_MAX_OVERFLOW` | `10` | 最大溢出连接数 |
| `MYSQL_ROOT_PASSWORD` | `document_root_password` | MySQL root密码 |
| `MYSQL_USER` | `document_shared_user` | MySQL用户名 |
| `MYSQL_PASSWORD` | `document_shared_password` | MySQL密码 |
| `DB_HOST` | `localhost` | 数据库主机 |
| `DB_PORT` | `3308` | 数据库端口 |

### 3. Redis配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `REDIS_URL` | `redis://localhost:6381/0` | Redis连接字符串 |
| `REDIS_PREFIX` | `shared:` | Redis键前缀 |
| `REDIS_CACHE_TTL` | `3600` | 缓存过期时间(秒) |

### 4. JWT认证配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `SECRET_KEY` | `your-secret-key...` | JWT签名密钥 (生产环境必须修改!) |
| `ALGORITHM` | `HS256` | JWT算法 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | 访问令牌过期时间(分钟) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | 刷新令牌过期时间(天) |

### 5. CORS配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `CORS_ORIGINS` | `http://localhost:5173,...` | 允许的跨域来源，多个用逗号分隔 |

### 6. 短信服务配置 (阿里云SMS)

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `SMS_ENABLED` | `false` | 是否启用短信服务 |
| `SMS_ACCESS_KEY_ID` | - | 阿里云AccessKey ID |
| `SMS_ACCESS_KEY_SECRET` | - | 阿里云AccessKey Secret |
| `SMS_SIGN_NAME` | - | 短信签名名称 |
| `SMS_TEMPLATE_CODE` | - | 短信模板CODE |
| `SMS_REGION_ID` | `cn-hangzhou` | 阿里云区域 |
| `SMS_CODE_TTL` | `300` | 短信验证码有效期(秒) |

### 7. 文件上传配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `MAX_UPLOAD_SIZE_MB` | `500` | 最大上传文件大小(MB) |
| `ALLOWED_FILE_TYPES` | `pdf,doc,docx,...` | 允许的文件类型 |

### 8. 服务间通信

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `SHARED_SERVICE_URL` | `http://localhost:8011` | Shared服务地址 |

### 9. 前端配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `VITE_API_BASE_URL` | - | API基础URL (可选) |

## 示例配置文件

### .env.example

```bash
# 运行环境
APP_ENV=production
DEBUG=false

# 数据库
MYSQL_ROOT_PASSWORD=your_secure_root_password
MYSQL_USER=document_user
MYSQL_PASSWORD=your_secure_password
DB_HOST=mysql
DB_PORT=3306

# Redis
REDIS_URL=redis://redis:6379/0

# JWT密钥 (必须修改!)
SECRET_KEY=your-very-secure-secret-key-at-least-32-characters-long

# CORS
CORS_ORIGINS=http://localhost:3002,https://your-domain.com

# 短信服务 (可选)
SMS_ENABLED=false
SMS_ACCESS_KEY_ID=
SMS_ACCESS_KEY_SECRET=
SMS_SIGN_NAME=
SMS_TEMPLATE_CODE=

# 文件上传
MAX_UPLOAD_SIZE_MB=500
ALLOWED_FILE_TYPES=pdf,doc,docx,xls,xlsx,ppt,pptx,jpg,jpeg,png,gif

# 服务间通信
SHARED_SERVICE_URL=http://shared-service:8001
```

## 生产环境注意事项

1. **必须修改的配置**:
   - `SECRET_KEY`: 使用至少32个字符的随机字符串
   - `MYSQL_ROOT_PASSWORD`: 使用强密码
   - `MYSQL_PASSWORD`: 使用强密码
   - `DEBUG`: 设为 `false`

2. **安全建议**:
   - 不要将 `.env` 文件提交到版本控制
   - 定期轮换密钥和密码
   - 使用环境变量或密钥管理服务存储敏感信息

3. **性能调优**:
   - 根据服务器配置调整 `DATABASE_POOL_SIZE`
   - 根据需求调整 `REDIS_CACHE_TTL`
   - 根据上传需求调整 `MAX_UPLOAD_SIZE_MB`

## Docker Compose 使用

```bash
# 使用默认配置启动
docker-compose up -d

# 使用自定义 .env 文件
docker-compose --env-file /path/to/.env up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

## 配置优先级

配置的优先级从高到低:
1. 环境变量
2. `.env` 文件
3. `config.py` 中的默认值
