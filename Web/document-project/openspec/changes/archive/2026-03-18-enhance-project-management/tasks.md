# Implementation Tasks: 项目管理体系增强

## 1. 数据库迁移

- [x] 1.1 创建 projects 表（id, name, description, storage_disk_id, status, created_by, created_at, updated_at）
- [x] 1.2 创建 storage_disks 表（id, name, mount_path, total_space, used_space, is_active, created_at）
- [x] 1.3 创建 project_members 表（id, project_id, user_id, role, joined_at）
- [x] 1.4 创建 member_requests 表（id, user_id, project_id, status, reason, created_at, reviewed_at, reviewed_by）
- [x] 1.5 创建 document_templates 表（id, project_id, name, description, is_required, sort_order, created_at）
- [x] 1.6 创建 template_fields 表（id, template_id, field_name, field_type, is_required, sort_order, options）
- [x] 1.7 创建 document_field_values 表（id, document_id, field_id, value）
- [x] 1.8 修改 documents 表，添加 project_id 字段
- [x] 1.9 修改 users 表，添加默认角色字段
- [x] 1.10 创建 Alembic 迁移脚本

## 2. 后端 - 角色系统扩展

- [x] 2.1 在 shared-service 中添加 super_admin 和 project_member 角色
- [x] 2.2 实现角色检查装饰器 require_super_admin
- [x] 2.3 修改 JWT token 包含角色信息
- [x] 2.4 实现项目成员角色检查函数 is_project_member(user_id, project_id)
- [x] 2.5 实现项目管理员角色检查函数 is_project_admin(user_id, project_id)

## 3. 后端 - 项目管理 API

- [x] 3.1 创建 Project SQLAlchemy 模型
- [x] 3.2 实现 POST /api/v1/projects 创建项目（super_admin only）
- [x] 3.3 实现 GET /api/v1/projects 获取项目列表
- [x] 3.4 实现 GET /api/v1/projects/{id} 获取项目详情
- [x] 3.5 实现 PUT /api/v1/projects/{id} 更新项目信息
- [x] 3.6 实现 DELETE /api/v1/projects/{id} 删除项目
- [x] 3.7 实现 PATCH /api/v1/projects/{id}/status 更新项目状态
- [x] 3.8 添加项目 Pydantic schemas（ProjectCreate, ProjectResponse, ProjectUpdate）

## 4. 后端 - 成员管理 API

- [x] 4.1 创建 MemberRequest 和 ProjectMember SQLAlchemy 模型
- [x] 4.2 实现 POST /api/v1/member-requests 提交加入申请
- [x] 4.3 实现 GET /api/v1/member-requests/pending 获取待审批列表（super_admin）
- [x] 4.4 实现 POST /api/v1/member-requests/{id}/approve 批准申请
- [x] 4.5 实现 POST /api/v1/member-requests/{id}/reject 拒绝申请
- [x] 4.6 实现 DELETE /api/v1/projects/{id}/members/{user_id} 移除成员
- [x] 4.7 实现 POST /api/v1/projects/{id}/members/move 移动成员到其他项目
- [x] 4.8 实现 GET /api/v1/projects/{id}/members 获取项目成员列表
- [x] 4.9 实现 POST /api/v1/member-requests/batch-approve 批量审批

## 5. 后端 - 模板系统 API

- [x] 5.1 创建 DocumentTemplate 和 TemplateField SQLAlchemy 模型
- [x] 5.2 实现 POST /api/v1/templates 创建文档模板
- [x] 5.3 实现 GET /api/v1/templates 获取模板列表
- [x] 5.4 实现 GET /api/v1/templates/{id} 获取模板详情（含字段列表）
- [x] 5.5 实现 PUT /api/v1/templates/{id} 更新模板信息
- [x] 5.6 实现 DELETE /api/v1/templates/{id} 删除模板
- [x] 5.7 实现 POST /api/v1/templates/{id}/fields 添加模板字段
- [x] 5.8 实现 PUT /api/v1/templates/{id}/fields/{field_id} 更新字段
- [x] 5.9 实现 DELETE /api/v1/templates/{id}/fields/{field_id} 删除字段
- [x] 5.10 实现 POST /api/v1/templates/{id}/copy 复制模板到其他项目

## 6. 后端 - 多硬盘存储

- [x] 6.1 创建 StorageDisk SQLAlchemy 模型
- [x] 6.2 实现 POST /api/v1/disks 添加硬盘配置（super_admin）
- [x] 6.3 实现 GET /api/v1/disks 获取硬盘列表
- [x] 6.4 实现 PUT /api/v1/disks/{id} 更新硬盘信息
- [x] 6.5 实现 DELETE /api/v1/disks/{id} 删除/停用硬盘
- [x] 6.6 实现硬盘空间使用量更新函数 update_disk_usage(disk_id, delta_bytes)
- [x] 6.7 实现文件存储路径生成函数 get_storage_path(project_id, filename)
- [x] 6.8 修改文档上传接口，使用新的存储路径逻辑
- [x] 6.9 实现项目迁移 API POST /api/v1/projects/{id}/migrate

## 7. 后端 - 权限系统改造

- [x] 7.1 创建项目权限检查中间件
- [x] 7.2 修改文档列表 API，按项目过滤
- [x] 7.3 修改文档详情 API，添加项目成员检查
- [x] 7.4 修改文档下载 API，添加项目成员检查
- [x] 7.5 修改文档删除 API，添加权限检查（super_admin / project_admin / uploader）
- [x] 7.6 移除旧的分类权限相关代码（保留数据兼容）

## 8. 后端 - 统计 API

- [x] 8.1 实现 GET /api/v1/statistics/overview 总览统计（super_admin）
- [x] 8.2 实现 GET /api/v1/statistics/projects/{id}/completion 项目上传完整度
- [x] 8.3 实现 GET /api/v1/statistics/documents/popular 热门文档排行
- [x] 8.4 实现 GET /api/v1/statistics/storage 存储空间监控
- [x] 8.5 实现 GET /api/v1/statistics/logs 操作日志查询
- [x] 8.6 实现 GET /api/v1/statistics/export 导出统计数据
- [x] 8.7 添加统计数据 Redis 缓存（5分钟TTL）

## 9. 后端 - 文档上传改造

- [x] 9.1 修改文档上传 API，添加 project_id 和 template_id 参数
- [x] 9.2 实现模板字段值验证和存储
- [x] 9.3 修改文档响应 schema，包含模板字段值
- [x] 9.4 实现文档搜索支持模板字段值搜索

## 10. 前端 - 角色权限控制

- [x] 10.1 添加角色信息到 auth store
- [x] 10.2 创建 hasRole 和 hasAnyRole 辅助函数
- [x] 10.3 实现路由守卫中的角色检查
- [x] 10.4 创建 v-role 指令用于组件级权限控制
- [x] 10.5 修改侧边栏菜单，根据角色显示不同菜单项

## 11. 前端 - 超级管理员页面

- [x] 11.1 创建统计监控页面 StatisticsDashboard.vue
- [x] 11.2 创建项目管理页面 ProjectManagement.vue
- [x] 11.3 创建项目详情/编辑页面 ProjectDetail.vue
- [x] 11.4 创建成员管理页面 MemberManagement.vue
- [x] 11.5 创建成员申请审批组件 MemberRequestApproval.vue
- [x] 11.6 创建模板管理页面 TemplateManagement.vue
- [x] 11.7 创建模板编辑器组件 TemplateEditor.vue
- [x] 11.8 创建硬盘管理页面 DiskManagement.vue

## 12. 前端 - 项目成员页面改造

- [x] 12.1 创建项目选择页面 JoinProject.vue（用户选择想加入的项目）
- [x] 12.2 修改文档列表页面，添加项目过滤
- [x] 12.3 修改文档上传页面，添加项目和模板选择
- [x] 12.4 实现动态表单组件 DynamicFormFields.vue
- [x] 12.5 修改文档详情页面，显示模板字段值
- [x] 12.6 修改我的文档页面，按项目分组显示

## 13. 前端 - API 集成

- [x] 13.1 创建 projects.ts API 模块
- [x] 13.2 创建 members.ts API 模块
- [x] 13.3 创建 templates.ts API 模块
- [x] 13.4 创建 disks.ts API 模块
- [x] 13.5 创建 statistics.ts API 模块
- [x] 13.6 修改 document.ts API，添加项目相关参数

## 14. 数据迁移

- [x] 14.1 创建默认超级管理员账号
- [x] 14.2 创建默认硬盘配置
- [x] 14.3 创建默认项目（容纳历史数据）
- [x] 14.4 编写历史文档迁移脚本
- [x] 14.5 迁移历史文档到默认项目
- [x] 14.6 验证迁移数据完整性

## 15. 测试与部署

- [x] 15.1 编写项目管理 API 单元测试
- [x] 15.2 编写成员管理 API 单元测试
- [x] 15.3 编写权限检查单元测试
- [x] 15.4 编写多硬盘存储集成测试
- [x] 15.5 更新 Docker Compose 配置
- [x] 15.6 配置硬盘挂载点
- [x] 15.7 执行部署和冒烟测试
- [x] 15.8 用户验收测试

## 16. 文档更新

- [x] 16.1 更新 README.md
- [x] 16.2 更新 API 文档
- [x] 16.3 编写用户手册（超级管理员）
- [x] 16.4 编写用户手册（项目成员）
- [x] 16.5 编写部署指南

## 进度统计

- 已完成: 112/112 (100%)
- 剩余: 0 项

**所有任务已完成！** 🎉
