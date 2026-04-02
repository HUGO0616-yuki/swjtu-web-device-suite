# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

文档管理系统 - 全栈文档管理平台，支持基于项目的访问控制、多硬盘存储和模板管理。

## 技术栈

**前端:** Vue 3 + TypeScript + Vite + Element Plus + Pinia
**后端:** Python 3.10+ + FastAPI + SQLAlchemy 2.0
**数据库:** MySQL 8.0 (两个数据库: `document_db`, `document_shared_db`)
**缓存:** Redis 7.0
**容器化:** Docker Compose

## 开发命令

### 前端 (document-ui)
```bash
cd frontend/document-ui
npm install           # 安装依赖
npm run dev           # 启动开发服务器 (http://localhost:5173)
npm run build         # 生产构建
npm run lint          # 运行 ESLint
```

### 后端 (document-service)
```bash
cd backend/document-service
pip install -r requirements.txt
python -m app.main      # 直接运行 (需要 MySQL/Redis)
```

### Docker 全栈部署
```bash
docker-compose up -d --build    # 构建并启动所有服务
docker-compose down            # 停止所有服务
docker-compose logs -f         # 查看日志
```

## 服务架构

```
┌─────────────────┐     ┌─────────────────┐
│   Frontend      │     │  Shared Service │
│  (port 3002)    │────▶│   (port 8011)   │
└────────┬────────┘     │ - 认证          │
         │              │ - 用户管理      │
         ▼              │ - 操作日志      │
┌─────────────────┐     └─────────────────┘
│ Document Service│            │
│   (port 8003)   │◀───────────┘ Token验证
│ - 文档CRUD      │
│ - 文件上传      │
│ - 项目管理      │
│ - 模板管理      │
│ - 统计分析      │
└────────┬────────┘
         │
    ┌────┴────┐
    ▼         ▼
┌───────┐ ┌───────┐
│ MySQL │ │ Redis │
└───────┘ └───────┘
```

## 关键后端文件

**认证流程:**
- `shared-service/app/api/v1/auth.py` - 登录/注册接口
- `document-service/app/core/deps.py` - `get_current_user()` 通过 AuthClient 验证 token
- `document-service/app/api/internal/auth_client.py` - 调用 shared-service 的 HTTP 客户端

**角色权限控制:**
- `RequireRole` 类和预定义依赖: `require_super_admin`, `require_project_member`
- `is_project_member()`, `is_project_admin()` - 项目级权限检查

## 前端架构

**状态管理:** `src/stores/auth.ts` - 用户会话、角色、`isSuperAdmin`、`hasRole()`

**API 模块:** `src/api/*.ts` - 各后端域的 Axios 封装

**路由守卫:** `src/router/index.ts` - 通过 `meta.roles` 实现角色路由保护

**权限指令:** `src/directives/role.ts` - `v-role="['super_admin']"`

## 数据库初始化

运行初始化脚本创建默认数据:
```bash
# Shared service - 角色和超级管理员
cd backend/shared-service && python -m app.init_data

# Document service - 硬盘、默认项目、迁移历史文档
cd backend/document-service && python -m app.init_data
```

## API 端点概览

**Shared Service (port 8011):**
- `/api/v1/auth/login`, `/register` - 认证
- `/api/v1/auth/me` - 获取当前用户信息
- `/api/v1/users/` - 用户管理
- `/internal/auth/verify` - Token验证（内部API，供document-service调用）

**Document Service (port 8003):**
- `/api/v1/documents/` - 文档CRUD、上传、下载
- `/api/v1/projects/` - 项目管理 (super_admin)
- `/api/v1/member-requests/` - 加入申请
- `/api/v1/projects/{id}/members` - 项目成员管理
- `/api/v1/templates/` - 文档模板
- `/api/v1/disks/` - 存储硬盘管理
- `/api/v1/statistics/` - 仪表板统计

## 前端 API 配置

前端使用双 axios 实例架构：
- `sharedRequest` - 用于认证相关API（登录、获取用户信息等），指向 shared-service
- `documentRequest` - 用于文档相关API，指向 document-service

Vite 开发服务器代理配置：
- `/api/v1/auth/*` → http://localhost:8011
- `/api/v1/users/*` → http://localhost:8011
- 其他 `/api/v1/*` → http://localhost:8003

## 重要模式

1. **跨服务认证:** Document service 通过调用 shared-service 的 `/verify` 端点验证 JWT
2. **基于项目的权限:** 文档属于项目；用户必须是项目成员才能访问
3. **模板字段:** 文档可以有模板定义的自定义字段；值存储在 `document_field_values`
4. **多硬盘存储:** 项目分配到存储硬盘；提供迁移 API

## 端口配置

为避免与其他项目冲突:
- MySQL: 3308 (外部) → 3306 (内部)
- Redis: 6381 (外部) → 6379 (内部)
- Shared Service: 8011
- Document Service: 8003
- Frontend: 3002
