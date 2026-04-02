# 团队管理模块实现任务清单

## Phase 1: 前端基础设施 (预计 2h)

### 1.1 新增路由配置
- [x] router/index.ts 添加 `/documents/team-manage` 路由

### 1.2 新增菜单项
- [x] DocumentLayout.vue 添加"团队管理"菜单项
- [x] 条件显示逻辑

### 1.3 新增 API 文
**src/api/team.ts**
- [x] getMyManagedProjects() - 获取当前用户管理的项目列表
- [x] getPendingMemberRequests(projectId) - 获取待审批成员申请
- [x] removeMember(projectId, userId) - 移除普通成员
- [x] checkCanRemove(userId) - 检查是否可移除（不能是管理员）

**预计: 1h**

---

## 前端组件 (预计 4h)
### 2.1 新增页面 TeamManage.vue
- [x] `src/views/Documents/Team/` 目录
- [x] 创建以下组件:
  - `TeamManage.vue` - 主页面（包含项目选择器）
  - `PendingRequests.vue` - 待审批申请列表
  - `MemberList.vue` - 成员列表
  - `FolderManager.vue` - 文件夹管理
  - `DocumentApproval.vue` - 文档审批

- [x] 补充样式

- [x] 添加权限判断逻辑

**预计: 3h**

---

## 后端接口 (预计 1h)
### 3.1 成员申请审批 API
- [x] `POST /api/v1/members/member-requests/{project_id}/batch-approve` 批量处理
- 请求体： 项目ID, 项目成员申请（非管理员由项目管理员审批)

**预计: 2h**

### 3.2 移除成员 API
- [x] `DELETE /api/v1/members/projects/{project_id}/members/{user_id}`
- 请求体: user ID
- 声明: 不能移除项目管理员
- 请求体: 操作类型 (remove/移除自己)
    - 仅能移除项目成员

**预计: 1h**

### 3.3 修改文件夹容量必填
- [x] `put /api/v1/folders/{id}`, data: FolderCreateRequest)
- 请求体: 文件夹数据
- 修改 cap_count 字段为必填
- 添加 required 验证规则
  - 响应: 400 如果文件夹不存在
  - 响应: 403 无权限

**预计: 1h**

### 3.4 文档审批列表 API
- [x] `GET /api/v1/approvals/pending?project_id={project_id}` (待审批)
- [x] `POST /api/v1/members/member-requests/{project_id}/batch-approve` - 批量审批成员申请
- 响应: 200 成功，  - 响应: 400 无权限或批量审批

**预计: 2h**

---
## 测试 (预计 1h)
### 4.1 单元测试
- [x] `test_team_api.py` - 测试团队API
- [x] `test_folder_api.py` - 测试文件夹API

### 4.2 集成测试
- [x] `test_team_integration.py` - 集成测试

**预计: 2h**

---
## 遗留任务
- 文档预览增强功能（需求不明确，暂不实现)
- 手机号密码找回 (需外部配置阿里云SMS)
