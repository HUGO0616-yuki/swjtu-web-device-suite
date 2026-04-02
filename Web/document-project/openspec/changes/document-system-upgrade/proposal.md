# Document System Upgrade Proposal

## Terminology

- Global role code: `projects_admin`
- Project-local admin membership: `project_members.role = admin`
- Application field for requesting project admin: `requested_role = project_admin`

## Why

当前文档管理系统仅具备基础的"文档中心 + 超级管理员后台"功能，缺乏分层文件夹管理、完整的审批流转、角色权限细分和统计可视化等核心能力。为满足企业级文档管理需求，需要将系统升级为"文档中心 + 项目管理模块 + 分层文件夹 + 审批流转 + 备份与统计"的完整体系。

## What Changes

### 权限体系重构
- **新增角色**: `root_super_admin` (唯一最高权限)、`super_admin` (多实例全局管理员)、`projects_admin` (全局项目管理员)
- **删除权限集中**: 仅 `root_super_admin` 拥有删除权限（文档、项目、文件夹、成员）
- **项目级权限隔离**: 项目内 `admin` 仅能管理自己负责的项目

### 项目管理模块
- 新增独立的项目管理页面 `/documents/project-management`
- 三个子模块：项目文档管理、文件夹管理、团队管理
- 仅项目管理员、`super_admin`、`root_super_admin` 可见

### 分层文件夹系统
- 每个项目拥有独立的文件夹树结构
- 文件夹配额管理：`target_count` (目标数)、`cap_count` (容量上限)
- 进度追踪：文件夹级、项目级、全局级进度统计

### 审批流转完善
- 文档状态机：`draft` → `pending_approval` → `approved` / `rejected`
- 可见性规则：待审批文档仅作者和项目管理员可见
- 审批记录：每次审批生成独立记录，支持历史追溯

### 加入项目流程更新
- 新增"申请职位"选项：项目管理员（负责人）/ 团队成员
- 分流审批：项目管理员申请需超级管理员审批；成员申请可由项目管理员审批

### 上传能力增强
- 单文件/多文件批量上传
- 文件类型扩展：视频、压缩包、CAD 文件
- 流式上传 + 可配置大小上限（替代 50MB 硬限制）

### 备份中心
- 默认备份策略配置
- 手动备份任意文件
- 仅 `super_admin` / `root_super_admin` 可访问

### 统计可视化
- 全局/项目/文件夹三级进度条
- 容量占用率、待审批数、驳回数、备份数统计
- 仅 `super_admin` / `root_super_admin` 可见

### 密码找回与重置
- 邮箱找回密码
- 手机号找回密码（管理员账号）
- 密码重置功能

## Capabilities

### New Capabilities

| Capability | Description |
|------------|-------------|
| `role-permission-system` | 四级权限体系：root_super_admin、super_admin、projects_admin、member |
| `project-management-module` | 项目管理模块：项目文档管理、文件夹管理、团队管理 |
| `folder-hierarchy` | 分层文件夹系统：树形结构、配额管理、进度追踪 |
| `document-approval-workflow` | 完整文档审批流转：状态机、可见性规则、审批记录 |
| `join-project-flow` | 加入项目流程：职位申请、分流审批 |
| `enhanced-upload` | 增强上传能力：批量上传、类型扩展、流式大文件 |
| `backup-center` | 备份中心：默认策略、手动备份 |
| `statistics-dashboard` | 统计可视化：三级进度、多维度统计 |
| `password-recovery` | 密码找回与重置：邮箱、手机号验证 |

### Modified Capabilities

- `auth-system`: 扩展支持角色授予/撤销、密码找回流程
- `document-crud`: 集成文件夹关联、状态机、审批流程
- `project-member`: 集成职位申请、分流审批逻辑

## Impact

### 前端 (document-ui)
- 新增项目管理模块页面及组件
- 重构上传组件支持批量上传和流式上传
- 新增备份中心页面
- 新增统计可视化仪表板
- 更新权限指令和路由守卫
- 更新加入项目流程 UI

### 后端 (document-service)
- 新增文件夹模型和 API
- 新增审批记录模型和 API
- 扩展文档状态机和可见性规则
- 重构上传 API 支持流式写入
- 新增备份中心 API
- 新增统计 API
- 更新权限依赖注入

### 后端 (shared-service)
- 扩展角色模型（新增 root_super_admin）
- 新增角色授予/撤销 API
- 新增密码找回/重置 API
- 更新权限验证逻辑

### 数据库
- 新增 `folders` 表
- 新增 `approval_records` 表
- 修改 `users` 表（支持 root_super_admin）
- 修改 `member_requests` 表（新增申请职位字段）
- 修改 `documents` 表（新增 folder_id、status 字段）
