# Document System Upgrade - Technical Design

## Terminology

- Global role code: `projects_admin`
- Project-local admin membership: `project_members.role = admin`
- Application field for requesting project admin: `requested_role = project_admin`

## Context

当前文档管理系统已具备项目、成员、角色、文档、审批、磁盘等基础模型，采用以下技术栈：
- **前端**: Vue 3 + TypeScript + Vite + Element Plus + Pinia
- **后端**: Python 3.10+ + FastAPI + SQLAlchemy 2.0
- **数据库**: MySQL 8.0 (document_db + document_shared_db)
- **缓存**: Redis 7.0
- **容器化**: Docker Compose

现有架构采用双服务模式：`shared-service` 负责认证和用户管理，`document-service` 负责文档相关业务。本次升级是在现有骨架上补全业务闭环，不需要推翻重做。

## Goals / Non-Goals

**Goals:**
1. 实现四级角色权限体系，明确删除权限归属
2. 新增项目管理模块，支持文件夹管理和团队管理
3. 实现分层文件夹系统和配额管理
4. 完善文档审批流转和可见性规则
5. 增强上传能力支持批量上传和大文件
6. 新增备份中心和统计可视化
7. 实现密码找回与重置功能

**Non-Goals:**
1. 第一阶段不实现分片上传和断点续传
2. 第一阶段不扩展预览能力（视频播放、Office 预览、CAD 预览）
3. 不实现实时协作编辑功能
4. 不实现外部系统集成（如 SSO）

## Decisions

### 1. 角色权限模型

**决策**: 采用 RBAC (Role-Based Access Control) 模型，保留 `super_admin` 角色并新增 `root_super_admin` 作为唯一最高权限角色，同时保留全局角色代码 `projects_admin`。

**方案对比**:
| 方案 | 优点 | 缺点 |
|------|------|------|
| RBAC (选中) | 简单直观，与现有模型兼容 | 权限粒度有限 |
| ABAC | 更细粒度的权限控制 | 实现复杂度高，当前需求不需要 |

**实现策略**:
- 在 `shared_db.roles` 表中新增 `root_super_admin` 角色
- 新增 `is_root` 字段标识唯一的 root 管理员
- 通过 `RequireRole` 依赖注入实现权限检查
- 删除操作统一通过 `require_root_admin` 依赖保护

### 2. 文件夹存储结构

**决策**: 文件夹作为独立业务对象存储在数据库中，物理路径由系统自动生成。

**物理路径格式**:
```
{disk_mount_path}/projects/{project_id}/{folder_path}/{date}/{filename}
```

**方案对比**:
| 方案 | 优点 | 缺点 |
|------|------|------|
| 数据库存储元数据 (选中) | 灵活，支持配额和进度统计 | 需要同步物理结构 |
| 纯物理目录 | 简单直观 | 无法支持 target_count 等业务字段 |

**folders 表设计**:
```sql
CREATE TABLE folders (
    id INT PRIMARY KEY AUTO_INCREMENT,
    project_id INT NOT NULL,
    parent_id INT NULL,
    name VARCHAR(255) NOT NULL,
    path_key VARCHAR(500) NOT NULL,  -- 物理路径片段
    target_count INT DEFAULT 0,
    cap_count INT NOT NULL,
    status ENUM('active', 'archived') DEFAULT 'active',
    sort_order INT DEFAULT 0,
    created_by INT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id),
    FOREIGN KEY (parent_id) REFERENCES folders(id)
);
```

### 3. 审批状态机

**决策**: 采用简单四状态模型，驳回后通过重新提交回到待审批状态。

**状态流转**:
```
draft → pending_approval → approved
                      ↘ rejected → pending_approval (重新提交)
```

**方案对比**:
| 方案 | 优点 | 缺点 |
|------|------|------|
| 四状态模型 (选中) | 简单清晰，满足当前需求 | 不支持复杂审批流程 |
| 多级审批 | 支持复杂组织架构 | 实现复杂，当前不需要 |

### 4. 大文件上传策略

**决策**: 第一阶段采用流式写盘 + 可配置上限，不实现分片上传。

**实现要点**:
- 使用 FastAPI 的 `UploadFile` 进行流式读取
- 配置项 `MAX_UPLOAD_SIZE_MB` 替代硬编码 50MB
- 分块写入磁盘，避免一次性加载到内存

**配置示例**:
```python
# app/config.py
MAX_UPLOAD_SIZE_MB: int = 500  # 可配置为 500MB、2GB、10GB
CHUNK_SIZE: int = 1024 * 1024  # 1MB 分块
```

**方案对比**:
| 方案 | 优点 | 缺点 |
|------|------|------|
| 流式 + 可配置上限 (选中) | 实现简单，风险可控 | 单点故障无法续传 |
| 分片上传 | 支持断点续传 | 实现复杂，需要文件合并逻辑 |

### 5. 前端架构

**决策**: 采用模块化路由 + 组件复用策略，项目管理模块作为独立路由分支。

**路由结构**:
```
/documents
  /join-project        # 加入项目（所有用户可见）
  /list                # 文档列表
  /project-management  # 项目管理（项目管理员+ 可见）
    /docs              # 项目文档管理
    /folders           # 文件夹管理
    /team              # 团队管理
  /backup-center       # 备份中心（super_admin+ 可见）
  /statistics          # 统计监管（super_admin+ 可见）
```

**状态管理**:
- 扩展 `auth.ts` store 增加角色判断方法
- 新增 `project.ts` store 管理项目状态
- 新增 `folder.ts` store 管理文件夹树状态

### 6. 密码找回策略

**决策**: 采用邮箱验证码 + 重置链接双通道，管理员账号增加手机号验证。

**实现要点**:
- 邮箱验证码有效期：普通用户 15 分钟，管理员 5 分钟
- 管理员账号操作日志更严格（记录 IP、设备信息）
- 使用 Redis 存储验证码，设置过期时间

## Risks / Trade-offs

### Risk 1: 数据迁移风险
**风险**: 现有文档数据需要关联到新的文件夹结构
**缓解**:
- 创建"默认文件夹"接收迁移文档
- 迁移脚本在事务中执行，支持回滚
- 迁移前备份现有数据

### Risk 2: 权限绕过风险
**风险**: 新增的 API 端点可能遗漏权限检查
**缓解**:
- 所有新增 API 必须使用权限依赖注入
- 编写权限测试用例覆盖所有角色场景
- 代码审查重点检查权限逻辑

### Risk 3: 大文件上传性能
**风险**: 流式上传在弱网环境下可能超时
**缓解**:
- 前端显示上传进度条
- 配置合理的 Nginx/UVicorn 超时时间
- 第二阶段考虑分片上传

### Risk 4: 唯一 root_super_admin 单点故障
**风险**: 如果 root 账号被锁定或密码丢失，系统无法恢复
**缓解**:
- 提供 root 账号恢复脚本（需要数据库访问权限）
- 记录 root 账号操作日志
- 支持多因素认证（第二阶段）

## Migration Plan

### Phase 1: 权限重构
1. 数据库迁移：新增 `root_super_admin` 角色
2. 将现有首个 `super_admin` 升级为 `root_super_admin`
3. 更新权限依赖注入逻辑
4. 部署并验证

### Phase 2: 文件夹系统
1. 创建 `folders` 表
2. 为每个项目创建默认根文件夹
3. 迁移现有文档关联到默认文件夹
4. 更新上传 API

### Phase 3: 审批流转
1. 创建 `approval_records` 表
2. 更新 `documents` 表添加 `status` 和 `folder_id` 字段
3. 迁移现有文档状态
4. 部署新审批 API

### Rollback Strategy
- 每个阶段独立可回滚
- 数据库迁移使用 Alembic 版本控制
- 保留旧 API 兼容性，逐步废弃

## Open Questions

1. **手机号验证服务选型**: 使用第三方短信服务还是自建？需要评估成本和可靠性。
2. **备份存储策略**: 备份文件是完整复制还是增量备份？需要评估存储成本。
3. **CAD 预览方案**: 是否需要集成专业 CAD 预览服务？第二阶段需进一步评估。
4. **并发审批冲突**: 多个项目管理员同时审批同一文档时的冲突处理策略。
