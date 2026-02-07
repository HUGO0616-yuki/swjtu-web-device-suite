# Document项目 - 文档管理系统

## 项目概述

Document项目是一个完全独立的文档管理系统，用于文档的上传、下载、权限管理和审批流程。

## 技术栈

- **前端**: Vue3 + TypeScript + Element Plus
- **后端**: FastAPI + Python 3.11
- **数据库**: MySQL 8.0
- **缓存**: Redis 7.0
- **部署**: Docker + Docker Compose

## 项目结构

```
document-project/
├── frontend/              # Document前端
│   └── document-ui/
├── backend/              # Document后端
│   ├── document-service/ # 文档服务
│   └── shared-service/  # 认证服务
├── sql/                  # 数据库初始化脚本
├── docker-compose.yml    # Docker编排
└── start.sh             # 启动脚本
```

## 快速启动

### Windows用户

```cmd
start-windows.bat
```

### Linux/Mac用户

```bash
chmod +x start.sh
./start.sh
```

### 手动启动

```bash
docker-compose up -d --build
```

## 访问地址

- 前端: http://localhost:3002
- 后端API文档: http://localhost:8003/docs
- 认证服务: http://localhost:8011/docs

## 环境变量

主要环境变量在 `docker-compose.yml` 中配置：

- **MySQL**:
  - 端口: 3308
  - Root密码: document_root_password
  - 数据库: document_db, document_shared_db

- **Redis**:
  - 端口: 6381

- **服务端口**:
  - Shared Service: 8011
  - Document Service: 8003
  - Frontend: 3002

## 独立性说明

本项目完全独立运行，不依赖Monitor项目：
- 独立的MySQL实例（端口3308）
- 独立的Redis实例（端口6381）
- 独立的认证服务
- 独立的前端应用

## 功能模块

### 文档管理
- 文档上传/下载
- 文档分类
- 文档搜索
- 版本控制

### 权限管理
- 用户权限配置
- 分类权限管理
- 角色权限分配

### 审批流程
- 文档审批
- 审批历史记录
- 审批状态跟踪

### 认证功能
- 用户登录/注册
- 角色权限管理
- 操作日志记录

## 开发指南

### 前端开发

```bash
cd frontend/document-ui
npm install
npm run dev
```

### 后端开发

```bash
cd backend/document-service
pip install -r requirements.txt
python run.py
```

## 维护

### 查看日志

```bash
# 查看所有服务日志
docker-compose logs -f

# 查看特定服务日志
docker-compose logs -f document-service
docker-compose logs -f shared-service
```

### 停止服务

```bash
docker-compose down
```

### 重启服务

```bash
docker-compose restart
```

## 故障排除

### 端口冲突

如果端口被占用，请修改 `docker-compose.yml` 中的端口映射。

### 数据库连接失败

检查MySQL容器是否正常运行：

```bash
docker ps | grep mysql
```

### 服务无法启动

查看详细日志：

```bash
docker-compose logs
```

## 用户手册

详细使用说明请参考：
- [用户手册](frontend/document-ui/USER_MANUAL.md)
- [常见问题](frontend/document-ui/FAQ.md)

## 更新历史

- 2026-02-07: 项目从Monitor-webAPI分离，成为独立项目
