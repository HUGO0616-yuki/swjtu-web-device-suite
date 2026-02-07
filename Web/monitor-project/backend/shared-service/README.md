# Shared Backend Service

**微服务架构 - 共享服务**

## 服务简介

Shared Backend提供所有服务共享的基础功能：
- 用户认证和授权
- 用户管理
- 角色和权限管理
- 操作日志

## 技术栈

- Python 3.10
- FastAPI 0.100+
- SQLAlchemy 2.0
- MySQL 8.0
- Redis 7.0

## 目录结构

```
backend-shared/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI应用入口
│   ├── config.py               # 配置管理
│   ├── database.py             # 数据库连接
│   ├── redis_client.py         # Redis客户端
│   ├── api/
│   │   ├── __init__.py
│   │   ├── v1/                 # 对外API v1
│   │   │   ├── __init__.py
│   │   │   ├── auth.py         # 认证API
│   │   │   ├── users.py        # 用户管理API
│   │   │   └── operation_logs.py  # 操作日志API
│   │   └── internal/           # 内部API（供其他服务调用）
│   │       ├── __init__.py
│   │       └── auth.py         # 认证验证API
│   ├── core/
│   │   ├── __init__.py
│   │   ├── security.py         # JWT、密码哈希
│   │   └── deps.py             # 依赖注入
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py             # User模型
│   │   └── role.py             # Role模型
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── user.py             # User Schema
│   │   └── auth.py             # Auth Schema
│   └── utils/
│       ├── __init__.py
│       └── helpers.py          # 辅助函数
├── tests/                      # 单元测试
│   ├── test_auth.py
│   ├── test_users.py
│   └── test_internal_api.py
├── alembic/                    # 数据库迁移
│   ├── versions/
│   └── env.py
├── Dockerfile                  # Docker镜像
├── requirements.txt            # Python依赖
├── .env.example               # 环境变量示例
└── README.md                  # 本文件
```

## 配置

### 环境变量

```bash
# 服务配置
SERVICE_NAME=shared
SERVICE_PORT=8001

# 数据库
DATABASE_URL=mysql+pymysql://root:root@mysql:3306/shared_db

# Redis
REDIS_URL=redis://redis:6379/0
REDIS_PREFIX=shared:

# JWT
SECRET_KEY=your-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

## API端点

### 对外API

- `POST /api/v1/shared/auth/login` - 用户登录
- `POST /api/v1/shared/auth/register` - 用户注册
- `POST /api/v1/shared/auth/refresh` - 刷新Token
- `POST /api/v1/shared/auth/logout` - 用户登出
- `GET /api/v1/shared/users/me` - 获取当前用户
- `GET /api/v1/shared/users` - 获取用户列表
- `POST /api/v1/shared/users` - 创建用户
- `PUT /api/v1/shared/users/{user_id}` - 更新用户
- `DELETE /api/v1/shared/users/{user_id}` - 删除用户
- `GET /api/v1/shared/logs` - 获取操作日志

### 内部API

- `POST /internal/auth/verify` - 验证Token
- `GET /internal/users/{user_id}` - 获取用户信息
- `GET /internal/users/{user_id}/roles` - 获取用户角色

## 开发

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行服务

```bash
# 开发环境
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001

# 生产环境
uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 4
```

### 数据库迁移

```bash
# 初始化alembic
alembic init alembic

# 创建迁移脚本
alembic revision --autogenerate -m "Initial migration"

# 执行迁移
alembic upgrade head
```

## Docker

### 构建镜像

```bash
docker build -t backend-shared:latest .
```

### 运行容器

```bash
docker run -d \
  --name backend-shared \
  -p 8001:8001 \
  -e DATABASE_URL=mysql+pymysql://root:root@mysql:3306/shared_db \
  -e REDIS_URL=redis://redis:6379/0 \
  backend-shared:latest
```

## 测试

```bash
# 运行所有测试
pytest tests/

# 运行特定测试
pytest tests/test_auth.py

# 生成覆盖率报告
pytest --cov=app tests/
```

## 监控

- 健康检查: `GET /health`
- API文档: `GET /docs`
- OpenAPI: `GET /openapi.json`

## 依赖的服务

- MySQL 8.0
- Redis 7.0

## 被依赖的服务

- Monitor Backend (调用认证和用户API)
- Document Backend (调用认证和用户API)

---

**版本**: V1.0
**创建日期**: 2026-02-07
**端口**: 8001
