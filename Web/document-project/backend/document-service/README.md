# Document Backend Service

**微服务架构 - 文档管理服务**

## 服务简介

Document Backend提供文档管理的所有功能：
- 文档分类管理
- 文档上传和下载
- 文档审批流程
- 版本管理
- 权限控制
- 分类申请审批

## 技术栈

- Python 3.10
- FastAPI 0.100+
- SQLAlchemy 2.0
- MySQL 8.0
- Redis 7.0
- httpx (调用Shared服务)

## 目录结构

```
backend-document/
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
│   │   │   ├── documents.py    # 文档CRUD API
│   │   │   ├── uploads.py      # 文件上传API
│   │   │   ├── approvals.py    # 审批流程API
│   │   │   ├── versions.py     # 版本管理API
│   │   │   ├── categories.py   # 分类管理API
│   │   │   ├── permissions.py  # 权限管理API
│   │   │   └── applications.py # 分类申请API
│   │   └── internal/           # 内部模块
│   │       ├── __init__.py
│   │       └── auth_client.py  # 认证客户端
│   ├── core/
│   │   ├── __init__.py
│   │   └── deps.py             # 依赖注入
│   ├── models/
│   │   ├── __init__.py
│   │   ├── document.py         # Document模型
│   │   ├── category.py         # Category模型
│   │   └── permission.py       # Permission模型
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── document.py         # Document Schema
│   │   └── category.py         # Category Schema
│   ├── services/
│   │   ├── __init__.py
│   │   ├── category_permission.py  # 权限服务
│   │   └── cache.py            # 缓存服务
│   └── utils/
│       ├── __init__.py
│       └── file_handler.py     # 文件处理
├── tests/                      # 单元测试
│   ├── test_documents.py
│   ├── test_uploads.py
│   ├── test_approvals.py
│   └── test_permissions.py
├── uploads/                    # 文件上传目录
│   └── .gitkeep
├── Dockerfile                  # Docker镜像
├── requirements.txt            # Python依赖
├── .env.example               # 环境变量示例
└── README.md                  # 本文件
```

## 配置

### 环境变量

```bash
# 服务配置
SERVICE_NAME=document
SERVICE_PORT=8003

# 数据库
DATABASE_URL=mysql+pymysql://root:root@mysql:3306/document_db

# Redis
REDIS_URL=redis://redis:6379/0
REDIS_PREFIX=document:

# Shared服务
SHARED_SERVICE_URL=http://backend-shared:8001/internal

# 文件上传
UPLOAD_DIR=/app/uploads
MAX_FILE_SIZE=52428800  # 50MB
ALLOWED_FILE_TYPES=.pdf,.doc,.docx,.xls,.xlsx,.txt,.png,.jpg,.jpeg
```

## API端点

### 文档分类

- `GET /api/v1/documents/categories` - 获取分类列表
- `GET /api/v1/documents/categories/tree` - 获取分类树
- `GET /api/v1/documents/categories/accessible` - 获取可访问分类
- `POST /api/v1/documents/categories` - 创建分类
- `PUT /api/v1/documents/categories/{id}` - 更新分类
- `DELETE /api/v1/documents/categories/{id}` - 删除分类

### 文档管理

- `GET /api/v1/documents` - 获取文档列表（权限过滤）
- `GET /api/v1/documents/{id}` - 获取文档详情
- `POST /api/v1/documents/uploads/local` - 上传文档
- `PUT /api/v1/documents/{id}` - 更新文档信息
- `DELETE /api/v1/documents/{id}` - 删除文档
- `GET /api/v1/documents/{id}/download` - 下载文档
- `POST /api/v1/documents/{id}/favorite` - 收藏/取消收藏

### 审批流程

- `GET /api/v1/documents/approvals/pending` - 获取待审批列表
- `POST /api/v1/documents/approvals/{id}/approve` - 批准文档
- `POST /api/v1/documents/approvals/{id}/reject` - 驳回文档
- `POST /api/v1/documents/approvals/batch-approve` - 批量审批
- `GET /api/v1/documents/approvals/history` - 审批历史

### 版本管理

- `GET /api/v1/documents/{id}/versions` - 获取版本列表
- `POST /api/v1/documents/{id}/versions` - 创建新版本
- `POST /api/v1/documents/{id}/versions/{version_id}/restore` - 恢复历史版本
- `GET /api/v1/documents/{id}/versions/compare` - 版本对比

### 权限管理

- `POST /api/v1/documents/categories/permissions` - 添加权限
- `GET /api/v1/documents/categories/permissions/my` - 获取我的权限
- `GET /api/v1/documents/categories/permissions/check` - 检查权限
- `PUT /api/v1/documents/categories/permissions/{id}` - 更新权限
- `DELETE /api/v1/documents/categories/permissions/{id}` - 删除权限

### 分类申请

- `POST /api/v1/documents/categories/applications` - 提交申请
- `GET /api/v1/documents/categories/applications` - 获取申请列表
- `GET /api/v1/documents/categories/applications/my` - 我的申请
- `PUT /api/v1/documents/categories/applications/{id}` - 审核申请

## 开发

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行服务

```bash
# 开发环境
uvicorn app.main:app --reload --host 0.0.0.0 --port 8003

# 生产环境
uvicorn app.main:app --host 0.0.0.0 --port 8003 --workers 4
```

## Docker

### 构建镜像

```bash
docker build -t backend-document:latest .
```

### 运行容器

```bash
docker run -d \
  --name backend-document \
  -p 8003:8003 \
  -v document_uploads:/app/uploads \
  -e DATABASE_URL=mysql+pymysql://root:root@mysql:3306/document_db \
  -e REDIS_URL=redis://redis:6379/0 \
  -e SHARED_SERVICE_URL=http://backend-shared:8001/internal \
  backend-document:latest
```

## 测试

```bash
# 运行所有测试
pytest tests/

# 运行特定测试
pytest tests/test_documents.py

# 生成覆盖率报告
pytest --cov=app tests/
```

## 监控

- 健康检查: `GET /health`
- API文档: `GET /docs`
- OpenAPI: `GET /openapi.json`

## 依赖的服务

- MySQL 8.0 (document_db)
- Redis 7.0
- Shared Backend (认证和用户信息)

## 特性

- ✅ 文件上传（支持50MB）
- ✅ 权限控制（分类级、用户级、角色级）
- ✅ 审批流程
- ✅ 版本管理
- ✅ 文档搜索
- ✅ 收藏功能
- ✅ 下载统计

---

**版本**: V1.0
**创建日期**: 2026-02-07
**端口**: 8003
