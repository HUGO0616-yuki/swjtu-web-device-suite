# 团队管理模块设计文档

## 术语说明

- 全局角色代码：`projects_admin`
- 项目内成员角色：`project_members.role = admin`
- 申请“项目管理员”时，`requested_role` 使用 `project_admin`

## 1. 页面结构

### 1.1 路由设计

```
/documents/team-manage  →  团队管理工作台主页
```

### 1.2 菜单显示条件

在 `DocumentLayout.vue` 中新增菜单项，显示条件：`当前用户存在可管理项目 || isSuperAdmin`

```typescript
// 判断逻辑（简化示意）
const isProjectAdmin = computed(() => {
  return managedProjectCount.value > 0 || authStore.isSuperAdmin
})
```

### 1.3 页面布局

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 团队管理 - [项目名称 ▼]                                              │
├─────────────────────────────────────────────────────────────────────────┤
│ [待审批申请] [团队成员] [文件夹管理] [文档审批]                       │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  (Tab 内容区域)                                                        │
│                                                                        │
└─────────────────────────────────────────────────────────────────────────┘
```

## 2. 项目切换器设计

### 2.1 顶部项目选择器

```vue
<el-select v-model="currentProjectId" placeholder="选择要管理的项目">
  <el-option
    v-for="project in myManagedProjects"
    :key="project.id"
    :label="project.name"
    :value="project.id"
  />
</el-select>
```

### 2.2 获取管理项目列表 API

```
GET /api/v1/projects?role=admin&page_size=100

Response: {
  items: [
    { id: 1, name: "项目A", member_count: 10, ... },
    { id: 2, name: "项目B", member_count: 5, ... }
  ],
  total: 2
}
```

## 3. Tab 页设计

### 3.1 待审批申请 Tab

**功能**: 审批普通成员加入申请

**API**:
```
GET /api/v1/members/member-requests?project_id={id}&status=pending&requested_role=member

POST /api/v1/members/member-requests/{id}/approve
POST /api/v1/members/member-requests/{id}/reject
  Body: { reason: "拒绝原因" }
```

**表格字段**:
| 申请人 | 申请角色 | 申请时间 | 操作 |
|--------|----------|----------|------|
| 张三 | 团队成员 | 03-20 10:00 | [通过] [拒绝] |

**注意**: 只显示 `requested_role=member` 的申请，`admin` 角色申请由超级管理员审批

### 3.2 团队成员 Tab

**功能**: 查看成员列表，移除普通成员

**API**:
```
GET /api/v1/members/projects/{project_id}/members

DELETE /api/v1/members/projects/{project_id}/members/{user_id}
```

**表格字段**:
| 成员 | 角色 | 加入时间 | 操作 |
|------|------|----------|------|
| 王五 | 团队成员 | 03-01 | [移除] |
| 赵六 | 项目管理员 | 02-15 | - (不可操作) |

**权限控制**:
- 只有 `role=member` 的成员显示移除按钮
- `role=admin` 的成员不显示操作按钮

### 3.3 文件夹管理 Tab

**功能**: 创建文件夹，设置容量上限（必填）

**API**:
```
GET /api/v1/projects/{id}/folders/tree

POST /api/v1/projects/{id}/folders
  Body: {
    name: "文件夹名称",
    parent_id: null,  // 可选，顶级文件夹
    target_count: 50,  // 目标数量
    cap_count: 100     // 容量上限 (必填)
  }

PUT /api/v1/folders/{id}
  Body: {
    name: "新名称",
    target_count: 60,
    cap_count: 120
  }
```

**树形结构展示**:
```
项目根目录
├── 设计文档 (50/100)
│   ├── UI设计 (30/50)
│   └── 架构设计 (20/50)
└── 需求文档 (40/80)
```

**表单验证**: `cap_count` 为必填项

### 3.4 文档审批 Tab

**功能**: 审批待发布文档

**API**:
```
GET /api/v1/approvals/pending?project_id={id}

POST /api/v1/approvals/documents/{id}/approve
POST /api/v1/approvals/documents/{id}/reject
  Body: { reason: "驳回原因" }
```

**表格字段**:
| 文档名 | 上传者 | 上传时间 | 文件大小 | 操作 |
|--------|--------|----------|----------|------|
| 需求文档v1 | 张三 | 03-20 | 2.5MB | [通过] [拒绝] |

## 4. 权限控制矩阵

| 操作 | super_admin | projects_admin | project_member |
|------|-------------|----------------|----------------|
| 访问团队管理 | ✓ | ✓ | ✗ |
| 删除文件/文件夹 | ✓ | ✗ | ✗ |
| 创建文件夹 | ✓ | ✓ | ✗ |
| 编辑文件夹容量 | ✓ | ✓ | ✗ |
| 审批文档上传 | ✓ | ✓ | ✗ |
| 审批成员申请(member) | ✓ | ✓ | ✗ |
| 审批管理员申请(admin) | ✓ | ✗ | ✗ |
| 移除普通成员 | ✓ | ✓ | ✗ |
| 移除项目管理员 | ✓ | ✗ | ✗ |
| 添加成员 | ✗ | ✗ | ✗ |

## 5. 前端文件结构

```
src/
├── views/
│   └── TeamManage.vue          # 新增：团队管理工作台主页面
├── api/
│   └── team.ts                  # 新增：团队管理相关API（可选，复用现有）
├── components/
│   └── team/                    # 新增：团队管理相关组件
│       ├── ProjectSelector.vue  # 项目选择器
│       ├── PendingRequests.vue  # 待审批申请列表
│       ├── MemberList.vue       # 成员列表
│       ├── FolderManager.vue    # 文件夹管理
│       └── DocumentApproval.vue # 文档审批
```

## 6. 后端改动

### 6.1 需确认/修改的 API

1. `GET /api/v1/projects` - 添加 `role=admin` 过滤参数
2. `DELETE /api/v1/projects/{id}/members/{user_id}` - 确认权限逻辑（不能删除管理员）
3. `GET /api/v1/members/member-requests` - 确认可按 `requested_role` 过滤

### 6.2 文件夹创建表单验证

修改 `folders.py` 中创建/编辑接口，添加 `cap_count` 必填校验
