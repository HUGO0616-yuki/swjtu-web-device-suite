# 技术设计文档：项目管理体系增强

## Context

### 当前状态

现有系统是一个基础的文档管理系统，具备：
- 用户认证（JWT + Redis）
- 文档CRUD（上传、下载、列表、详情）
- 分类管理（树形结构）
- 分类级权限控制
- 审批流程（文档发布审批）

### 约束条件

- 单服务器 + 6个物理硬盘部署
- 统一前端，通过角色控制界面
- 需要保持现有功能的兼容性
- 部署环境为 Linux 服务器

### 利益相关者

- 超级管理员：全局管理
- 项目成员：上传/访问文档
- 运维人员：硬盘管理

## Goals / Non-Goals

**Goals:**

1. 建立项目级别的组织结构，实现多团队隔离
2. 实现成员申请-审批流程
3. 构建灵活的表单模板系统（文档类型 + 字段模板）
4. 实现多硬盘预分配存储策略
5. 提供完整的统计监控能力

**Non-Goals:**

1. 不实现分布式存储（如 MinIO 集群）
2. 不实现实时协作编辑
3. 不实现文档版本对比功能
4. 不实现移动端适配

## Decisions

### 1. 服务架构

**决策**：在现有 document-service 中扩展，不新建 project-service

**理由**：
- 项目和文档高度耦合，拆分服务会增加通信复杂度
- 当前项目规模不大，单体服务足够
- 减少部署和运维成本

**替代方案**：
- 新建独立 project-service → 拒绝理由：过度设计，增加复杂度
- 合并所有服务 → 拒绝理由：shared-service 职责清晰，保持独立

### 2. 数据模型设计

**决策**：新增以下核心表

```
projects                 - 项目主表
├── id, name, description, storage_disk_id, status
├── created_by, created_at, updated_at
└──

storage_disks           - 硬盘配置表
├── id, name, mount_path, total_space, used_space
├── is_active, created_at
└──

project_members         - 项目成员关联表
├── id, project_id, user_id, role
├── joined_at
└──

member_requests         - 成员申请表
├── id, user_id, project_id, status
├── reason, created_at, reviewed_at, reviewed_by
└──

document_templates      - 文档模板表（文档类型）
├── id, project_id, name, description
├── is_required, sort_order, created_at
└──

template_fields         - 模板字段表
├── id, template_id, field_name, field_type
├── is_required, sort_order, options (JSON)
└──
```

**理由**：
- 清晰的层次结构：项目 → 模板 → 字段
- 支持灵活的字段类型扩展
- 成员申请流程可追溯

### 3. 多硬盘存储策略

**决策**：项目创建时预分配硬盘，文件路径包含硬盘ID

**存储路径格式**：
```
/disk{N}/projects/{project_id}/{year}/{month}/{day}/{timestamp}_{filename}
```

**理由**：
- 同一项目的文档始终在同一硬盘
- 便于统计每个硬盘的使用量
- 便于备份和迁移

**实现方式**：
```python
# 伪代码
def get_storage_path(project_id, filename):
    project = get_project(project_id)
    disk = get_disk(project.storage_disk_id)
    date_path = datetime.now().strftime("%Y/%m/%d")
    return f"{disk.mount_path}/projects/{project_id}/{date_path}/{timestamp}_{filename}"
```

### 4. 权限模型重构

**决策**：从分类权限改为项目权限，保留分类作为文档组织方式

**新的权限检查流程**：
```
用户访问文档 → 检查是否为文档所属项目的成员 → 允许/拒绝
```

**角色权限矩阵**：

| 功能 | super_admin | project_member |
|-----|-------------|----------------|
| 创建项目 | ✓ | ✗ |
| 管理成员 | ✓ | ✗ |
| 定义模板 | ✓ | ✗ |
| 查看统计 | ✓（全局） | ✓（本项项目） |
| 上传文档 | ✓ | ✓（本项项目） |
| 下载文档 | ✓（全部） | ✓（本项项目） |
| 删除文档 | ✓ | ✓（自己上传的） |

### 5. 前端架构

**决策**：统一前端 + 路由守卫 + 组件级权限控制

**实现方式**：
```typescript
// 路由配置
{
  path: '/admin/projects',
  component: ProjectManagement,
  meta: { roles: ['super_admin'] }
}

// 路由守卫
router.beforeEach((to, from, next) => {
  const requiredRoles = to.meta.roles
  if (requiredRoles && !hasAnyRole(requiredRoles)) {
    next('/403')
  } else {
    next()
  }
})

// 组件级权限
<el-button v-if="hasRole('super_admin')">删除</el-button>
```

### 6. 统计监控设计

**决策**：基于现有日志表 + 新增聚合统计

**数据来源**：
- 上传完整度：文档数 / 模板要求数
- 热门文档：document_views + document_downloads 表
- 存储监控：storage_disks.used_space
- 操作日志：operation_logs 表

**缓存策略**：
- 统计数据缓存 5 分钟（Redis）
- 实时数据直接查询

## Risks / Trade-offs

### 风险1：硬盘空间不足

**风险**：项目创建时分配的硬盘后续空间不足

**缓解措施**：
- 硬盘使用超过 80% 时告警
- 提供项目迁移工具（迁移到其他硬盘）
- 管理员可手动调整项目硬盘分配

### 风险2：成员申请积压

**风险**：超级管理员未及时审批，用户等待时间长

**缓解措施**：
- 申请提交时发送通知（邮件/系统通知）
- 待审批数量提醒
- 支持批量审批

### 风险3：历史数据迁移

**风险**：现有文档没有项目关联，需要迁移

**缓解措施**：
- 创建默认项目容纳历史数据
- 提供数据迁移脚本
- 迁移前备份

### 风险4：性能问题

**风险**：统计查询可能较慢

**缓解措施**：
- 使用 Redis 缓存统计结果
- 异步计算统计数据
- 分页加载

## Migration Plan

### 阶段1：数据库迁移（Phase 1）

1. 创建新表（projects, storage_disks, project_members 等）
2. 扩展用户角色（新增 super_admin, project_member）
3. 创建默认项目和超级管理员账号
4. 迁移历史文档到默认项目

### 阶段2：后端开发（Phase 2）

1. 实现项目、成员、模板 API
2. 改造权限系统
3. 实现多硬盘存储逻辑
4. 实现统计 API

### 阶段3：前端开发（Phase 3）

1. 新增超级管理员页面
2. 改造现有页面（关联项目）
3. 实现权限控制
4. 实现统计仪表盘

### 阶段4：部署与测试（Phase 4）

1. 配置硬盘挂载
2. 部署更新
3. 集成测试
4. 用户验收测试

### 回滚策略

- 数据库：保留迁移前备份，可回滚
- 代码：Git 分支管理，可切换版本
- 存储：文件未移动，无需回滚

## Open Questions

1. **硬盘告警通知方式**：邮件还是系统内通知？需要确认甲方偏好
2. **模板字段类型**：除了文本，是否需要支持日期、数字、下拉选择等类型？
3. **项目归档**：项目结束后是否需要归档功能？归档后文档如何处理？
4. **批量操作**：是否需要支持批量上传、批量审批等功能？
