# Document_Web - 面向用户的文档管理系统

## 项目简介

Document_Web 是 Monitor-webAPI 项目的用户端文档管理系统，面向普通用户，提供文档浏览、上传、下载等功能。

## 核心特性

- ✅ **基于权限的文档访问** - 用户只能访问有权限的分类和文档
- ✅ **简洁的用户界面** - 专注于文档浏览和操作
- ✅ **分类权限控制** - 支持 view/upload/download 三级权限
- ✅ **分类申请功能** - 用户可申请新建分类，由管理员审批

## 技术栈

- **前端框架**: Vue 3 + TypeScript
- **UI 组件**: Element Plus
- **状态管理**: Pinia
- **路由**: Vue Router
- **构建工具**: Vite
- **HTTP 客户端**: Axios

## 项目结构

```
Document_Web/
├── src/
│   ├── api/              # API 接口
│   │   ├── index.ts      # Axios 配置
│   │   └── document.ts   # 文档相关 API
│   ├── assets/           # 静态资源
│   ├── components/       # 公共组件
│   ├── layouts/          # 布局组件
│   │   └── DocumentLayout.vue  # 文档系统布局
│   ├── router/           # 路由配置
│   │   └── index.ts
│   ├── stores/           # 状态管理
│   │   └── auth.ts       # 认证状态
│   ├── views/            # 页面视图
│   │   ├── Login.vue     # 登录页
│   │   ├── NotFound.vue  # 404 页
│   │   └── Documents/    # 文档相关页面
│   │       ├── List.vue       # 文档列表
│   │       ├── Upload.vue     # 上传文档
│   │       ├── My.vue         # 我的文档
│   │       └── Applications.vue # 我的申请
│   ├── App.vue           # 根组件
│   └── main.ts           # 入口文件
├── .env.development      # 开发环境配置
├── .env.production       # 生产环境配置
├── index.html            # HTML 模板
├── package.json          # 项目依赖
├── tsconfig.json         # TypeScript 配置
└── vite.config.ts        # Vite 配置
```

## 安装和运行

### 1. 安装依赖

```bash
cd Document_Web
npm install
# 或
pnpm install
```

### 2. 开发模式

```bash
npm run dev
```

访问地址: http://localhost:3001

### 3. 生产构建

```bash
npm run build
```

构建产物将输出到 `dist` 目录。

## API 代理配置

开发环境下，Document_Web 通过 Vite 代理与 Monitor-webAPI 后端通信：

- 前端地址: http://localhost:3001
- 后端地址: http://localhost:8000

代理配置在 `vite.config.ts` 中：

```typescript
server: {
  port: 3001,
  proxy: {
    '/v1': {
      target: 'http://localhost:8000',
      changeOrigin: true
    }
  }
}
```

## 核心功能说明

### 1. 权限系统

用户对分类的权限分为三种：
- **view（查看）**: 可查看分类下的文档列表和文档详情
- **upload（上传）**: 可上传文档到此分类
- **download（下载）**: 可下载分类下的文档

### 2. 页面说明

- **文档列表**: 显示用户有权限访问的所有文档
- **上传文档**: 上传文档到有上传权限的分类
- **我的文档**: 显示当前用户上传的文档
- **我的申请**: 查看和管理分类创建申请

### 3. 认证流程

1. 用户使用 Monitor-webAPI 的账号登录
2. 登录成功后获取 JWT token
3. 所有 API 请求携带 token 进行身份验证
4. 后端根据 token 识别用户并检查权限

## 与 Monitor-后端 的关系

Document_Web 与 Monitor-前端 共享同一个后端系统（Monitor-后端）：

- **Monitor-前端**: 管理员使用，负责系统管理、权限配置、审批等
- **Document_Web**: 普通用户使用，专注于文档浏览和操作

两个前端系统通过不同的端口运行：
- Monitor-前端: http://localhost:5173
- Document_Web: http://localhost:3001

## 开发进度

当前阶段为基础框架搭建，核心页面为占位状态。待开发功能：

- [ ] 文档列表页面（按分类展示）
- [ ] 文档详情页面
- [ ] 文档上传功能
- [ ] 我的文档管理
- [ ] 分类申请表单
- [ ] 权限提示和错误处理

## 后续开发计划

1. **完善文档列表功能** - 实现分类树展示和文档过滤
2. **实现文档上传** - 支持本地文件上传和权限检查
3. **优化用户体验** - 添加加载状态、错误提示等
4. **移动端适配** - 响应式布局支持
