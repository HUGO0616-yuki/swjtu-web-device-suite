# API 文档

## 概述

文档管理系统提供两个微服务的 RESTful API：
- **Shared Service** (端口 8011) - 认证和用户管理
- **Document Service** (端口 8003) - 文档和项目管理

所有 API 使用标准 JSON 响应格式。

## 认证

除公开接口外，所有 API 请求需要在 Header 中携带 JWT Token：

```
Authorization: Bearer <access_token>
```

## 标准响应格式

### 成功响应

```json
{
  "success": true,
  "data": { ... },
  "error": null
}
```

### 分页响应

```json
{
  "success": true,
  "data": {
    "items": [],
    "total": 100,
    "page": 1,
    "page_size": 20
  },
  "error": null,
  "meta": {
    "total": 100,
    "page": 1,
    "pageSize": 20
  }
}
```

### 错误响应

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ERROR_CODE",
    "message": "错误描述"
  }
}
```

---

## Shared Service API (端口 8011)

### 认证接口

#### 登录
```
POST /api/v1/auth/login
```

请求体：
```json
{
  "username": "string",
  "password": "string"
}
```

响应：
```json
{
  "success": true,
  "data": {
    "access_token": "string",
    "refresh_token": "string",
    "token_type": "bearer",
    "user": {
      "id": 1,
      "username": "string",
      "email": "string",
      "roles": ["user"]
    }
  }
}
```

#### 注册
```
POST /api/v1/auth/register
```

请求体：
```json
{
  "username": "string",
  "password": "string",
  "email": "string"
}
```

#### 获取当前用户
```
GET /api/v1/auth/me
```

#### 刷新 Token
```
POST /api/v1/auth/refresh
```

请求体：
```json
{
  "refresh_token": "string"
}
```

#### 退出登录
```
POST /api/v1/auth/logout
```

### 密码恢复

#### 忘记密码
```
POST /api/v1/auth/forgot-password
```

请求体：
```json
{
  "email": "string"
}
```

#### 验证验证码
```
POST /api/v1/auth/verify-code
```

请求体：
```json
{
  "email": "string",
  "code": "string"
}
```

#### 重置密码
```
POST /api/v1/auth/reset-password
```

请求体：
```json
{
  "email": "string",
  "code": "string",
  "new_password": "string"
}
```

### 用户管理 (super_admin)

#### 获取用户列表
```
GET /api/v1/users/
```

查询参数：
- `page`: 页码
- `page_size`: 每页数量
- `keyword`: 搜索关键词
- `role`: 角色筛选

#### 分配角色
```
POST /api/v1/users/grant-role
```

请求体：
```json
{
  "user_id": 1,
  "role": "super_admin"
}
```

#### 撤销角色
```
POST /api/v1/users/revoke-role
```

---

## Document Service API (端口 8003)

### 项目管理

#### 获取项目列表
```
GET /api/v1/projects
```

查询参数：
- `page`: 页码
- `page_size`: 每页数量
- `status`: 状态筛选

#### 创建项目 (super_admin)
```
POST /api/v1/projects
```

请求体：
```json
{
  "name": "string",
  "description": "string",
  "storage_disk_id": 1
}
```

#### 获取项目详情
```
GET /api/v1/projects/{id}
```

#### 更新项目 (super_admin)
```
PUT /api/v1/projects/{id}
```

#### 删除项目 (root_super_admin)
```
DELETE /api/v1/projects/{id}
```

#### 项目迁移 (super_admin)
```
POST /api/v1/projects/{id}/migrate
```

请求体：
```json
{
  "target_disk_id": 2
}
```

### 成员管理

#### 获取项目成员
```
GET /api/v1/members/projects/{id}/members
```

#### 添加成员 (super_admin)
```
POST /api/v1/members/projects/{id}/members
```

请求体：
```json
{
  "user_id": 1,
  "role": "member"
}
```

#### 移除成员 (super_admin)
```
DELETE /api/v1/members/projects/{id}/members/{user_id}
```

#### 更新成员角色 (super_admin)
```
PATCH /api/v1/members/projects/{id}/members/{user_id}/role
```

查询参数：
- `role`: admin | member

### 加入申请

#### 提交加入申请
```
POST /api/v1/members/member-requests
```

请求体：
```json
{
  "project_id": 1,
  "reason": "string",
  "requested_role": "member"
}
```

#### 获取待审批列表 (super_admin)
```
GET /api/v1/members/member-requests/pending
```

#### 批准申请 (super_admin)
```
POST /api/v1/members/member-requests/{id}/approve
```

#### 拒绝申请 (super_admin)
```
POST /api/v1/members/member-requests/{id}/reject
```

#### 批量审批 (super_admin)
```
POST /api/v1/members/member-requests/batch-approve
```

请求体：
```json
{
  "request_ids": [1, 2, 3],
  "approve": true
}
```

### 文档管理

#### 获取文档列表
```
GET /api/v1/documents
```

查询参数：
- `project_id`: 项目ID
- `folder_id`: 文件夹ID
- `status`: 状态筛选
- `keyword`: 搜索关键词
- `page`: 页码
- `page_size`: 每页数量

#### 上传文档
```
POST /api/v1/uploads/local
```

请求体 (multipart/form-data):
- `file`: 文件
- `project_id`: 项目ID
- `folder_id`: 文件夹ID (可选)
- `title`: 文档标题
- `description`: 描述 (可选)
- `template_id`: 模板ID (可选)

#### 获取文档详情
```
GET /api/v1/documents/{id}
```

#### 下载文档
```
GET /api/v1/documents/{id}/download
```

#### 删除文档
```
DELETE /api/v1/documents/{id}
```

权限：
- `super_admin` / `root_super_admin` 可删除任意文档
- 项目管理员可删除自己管理项目中的文档
- 上传者仅可删除自己的草稿文档

#### 提交审批
```
POST /api/v1/documents/{id}/submit
```

#### 批准文档 (super_admin/projects_admin)
```
POST /api/v1/approvals/documents/{id}/approve
```

#### 拒绝文档 (super_admin/projects_admin)
```
POST /api/v1/approvals/documents/{id}/reject
```

请求体：
```json
{
  "reason": "string"
}
```

### 文件夹管理

#### 获取项目文件夹树
```
GET /api/v1/projects/{id}/folders/tree
```

#### 创建文件夹
```
POST /api/v1/projects/{id}/folders
```

请求体：
```json
{
  "name": "string",
  "parent_id": null,
  "target_count": 0,
  "cap_count": 100
}
```

#### 更新文件夹
```
PUT /api/v1/folders/{id}
```

#### 删除文件夹 (root_super_admin)
```
DELETE /api/v1/folders/{id}
```

### 模板管理

#### 获取模板列表
```
GET /api/v1/templates
```

查询参数：
- `project_id`: 项目ID

#### 创建模板
```
POST /api/v1/templates
```

请求体：
```json
{
  "name": "string",
  "project_id": 1,
  "description": "string",
  "fields": [
    {
      "field_name": "字段名",
      "field_type": "text",
      "is_required": true
    }
  ]
}
```

字段类型：`text`, `number`, `date`, `select`, `textarea`

### 存储硬盘管理 (super_admin)

#### 获取硬盘列表
```
GET /api/v1/disks
```

#### 添加硬盘
```
POST /api/v1/disks
```

请求体：
```json
{
  "name": "string",
  "mount_path": "/data/disk1",
  "total_space": 107374182400
}
```

#### 更新硬盘信息
```
PUT /api/v1/disks/{id}
```

#### 禁用硬盘
```
DELETE /api/v1/disks/{id}
```

### 统计分析

#### 总览统计 (super_admin)
```
GET /api/v1/statistics/overview
```

#### 项目统计
```
GET /api/v1/statistics/projects/{id}
```

#### 存储统计 (super_admin)
```
GET /api/v1/statistics/storage
```

#### 操作日志 (super_admin)
```
GET /api/v1/statistics/logs
```

---

## 错误码

| 错误码 | 描述 |
|-------|------|
| UNAUTHORIZED | 未认证 |
| FORBIDDEN | 无权限 |
| NOT_FOUND | 资源不存在 |
| VALIDATION_ERROR | 参数验证失败 |
| DUPLICATE_ERROR | 重复数据 |
| BUSINESS_ERROR | 业务逻辑错误 |
| INTERNAL_ERROR | 服务器内部错误 |

## 速率限制

- 认证接口：10 次/分钟
- 普通接口：100 次/分钟
- 上传接口：20 次/分钟

## 版本

当前 API 版本：v1
