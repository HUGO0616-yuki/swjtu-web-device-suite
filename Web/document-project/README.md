# Document项目 - 文档管理系统

## 项目概述

Document项目是一个完全独立的文档管理系统，用于文档的上传、下载、权限管理和审批流程。支持基于项目的访问控制、多硬盘存储和模板管理。

## 技术栈

- **前端**: Vue3 + TypeScript + Vite + Element Plus + Pinia
- **后端**: FastAPI + Python 3.10+ + SQLAlchemy 2.0
- **数据库**: MySQL 8.0 (两个数据库: `document_db`, `document_shared_db`)
- **缓存**: Redis 7.0
- **部署**: Docker + Docker Compose

## 项目结构

```
document-project/
├── frontend/              # 前端应用
│   └── document-ui/       # Vue3 + TypeScript + Element Plus
├── backend/               # 后端服务
│   ├── document-service/  # 文档服务 (端口 8003)
│   └── shared-service/    # 认证服务 (端口 8011)
├── sql/                   # 数据库初始化和迁移脚本
├── scripts/               # 部署和测试脚本
├── docs/                  # 项目文档
├── docker-compose.yml     # Docker编排
└── Start-Deploy.bat       # Windows启动脚本
```

## 快速启动

### Ubuntu 服务器部署（推荐）

```bash
# 1. 运行自动化部署脚本
sudo bash scripts/deploy-ubuntu.sh

# 2. 生成安全密钥
python scripts/generate-secrets.py

# 3. 验证环境变量
bash scripts/check-env.sh

# 4. 构建并启动服务
cd frontend/document-ui && npm install && npm run build
docker compose up -d
```

详细步骤请参考：[Ubuntu 部署指南](docs/DEPLOYMENT_UBUNTU.md)

### Windows 自托管部署（本地开发）

```cmd
Start-Deploy.bat deploy
```

### 本地开发或联调

```bash
chmod +x start.sh
./start.sh
```

### 手动启动

```bash
docker compose up -d --build
```

## 访问地址

- 前端: http://localhost:3002
- 文档服务API: http://localhost:8003/docs
- 认证服务API: http://localhost:8011/docs

## 环境变量

常用配置文件：

- 本地开发：根目录 [`.env.example`](.env.example) 以及各服务下的 `.env.example`
- Linux 生产部署：[`scripts/deploy/production.env.example`](scripts/deploy/production.env.example)
- Windows 自托管 6 盘部署：[`scripts/deploy/6disk.env.example`](scripts/deploy/6disk.env.example)

### MySQL
- 端口: 3308 (外部) → 3306 (内部)
- Root密码: document_root_password
- 数据库: document_db, document_shared_db

### Redis
- 端口: 6381 (外部) → 6379 (内部)

### 服务端口
- Shared Service: 8011
- Document Service: 8003
- Frontend: 3002

## 功能模块

### 文档管理
- 文档上传/下载（支持大文件分片上传）
- 文档分类和项目归属
- 文档搜索（支持模板字段搜索）
- 版本控制
- 文档审批流程

### 项目管理
- 项目创建和管理
- 项目成员管理
- 项目级别权限控制
- 项目迁移（跨硬盘）

### 文件夹管理
- 树形文件夹结构
- 文件夹容量控制
- 文件夹进度跟踪

### 权限管理
- 多级权限体系（root_super_admin, super_admin, projects_admin, user）
- 项目级权限控制
- 资源操作权限分配

### 审批流程
- 文档提交审批
- 审批历史记录
- 审批状态跟踪
- 批量审批支持

### 存储管理
- 多硬盘存储支持
- 硬盘空间监控
- 存储迁移
- 备份管理

### 模板系统
- 自定义文档模板
- 动态表单字段
- 模板复制

### 统计分析
- 项目完成度统计
- 存储空间统计
- 操作日志查询
- 数据导出

### 密码恢复
- 邮箱验证码恢复
- 密码重置

## 角色权限说明

| 角色 | 权限范围 |
|------|---------|
| root_super_admin | 系统最高权限，可删除项目 |
| super_admin | 项目管理、成员审批、统计查看 |
| projects_admin | 全局项目管理权限 |
| user | 基础登录用户，通过项目成员身份获得具体项目访问权限 |

## 开发指南

### 前端开发

```bash
cd frontend/document-ui
npm install
npm run dev      # 开发服务器
npm run build    # 生产构建
npm run lint     # 代码检查
```

### 后端开发

```bash
# 文档服务
cd backend/document-service
pip install -r requirements.txt
python -m app.main

# 认证服务
cd backend/shared-service
pip install -r requirements.txt
python -m app.main
```

### 运行测试

```bash
cd backend/document-service
python -m pytest tests/ -v

cd backend/shared-service
python -m pytest tests/ -v
```

## 数据库初始化

```bash
# 初始化角色和超级管理员
cd backend/shared-service && python -m app.init_data

# 初始化硬盘、默认项目
cd backend/document-service && python -m app.init_data
```

## API端点概览

### Shared Service (端口 8011)
- `/api/v1/auth/login`, `/register` - 认证
- `/api/v1/auth/me` - 获取当前用户信息
- `/api/v1/users/` - 用户管理

### Document Service (端口 8003)
- `/api/v1/documents/` - 文档CRUD、下载
- `/api/v1/uploads/` - 上传接口
- `/api/v1/projects/` - 项目管理
- `/api/v1/folders/` - 文件夹管理
- `/api/v1/members/` - 成员与加入申请
- `/api/v1/approvals/` - 审批流程
- `/api/v1/templates/` - 文档模板
- `/api/v1/disks/` - 存储硬盘管理
- `/api/v1/statistics/` - 统计分析
- `/api/v1/backups/` - 备份管理

## 维护

### 查看日志

```bash
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f document-service
docker compose logs -f shared-service
docker compose logs -f document-ui
```

### 停止服务

```bash
docker compose down
```

### 重启服务

```bash
docker compose restart
```

## 故障排除

### 端口冲突

如果端口被占用，请修改 `docker-compose.yml` 中的端口映射。

### 数据库连接失败

检查MySQL容器是否正常运行：

```bash
docker ps | grep mysql
docker compose logs mysql
```

### 服务无法启动

查看详细日志：

```bash
docker compose logs document-service
docker compose logs shared-service
```

### 前端构建失败

```bash
cd frontend/document-ui
rm -rf node_modules
npm install
npm run build
```

## 文档

### 部署文档
- [📘 Ubuntu 部署完整指南](docs/UBUNTU_DEPLOYMENT_GUIDE.md) - **推荐：详细的分步部署指南，包含每一步的原理说明**
- [Ubuntu 部署快速参考](docs/DEPLOYMENT_UBUNTU.md) - 快速部署参考手册
- [发布 Runbook](docs/DEPLOY_RUNBOOK.md) - 发布流程和检查清单
- [部署报告约定](docs/DEPLOY_REPORTS.md) - 部署报告格式规范
- [CI/CD 示例](docs/CI_CD_EXAMPLE.md) - 持续集成示例配置

### 其他文档
- [技术规格说明书](技术规格说明书.md)
- [API文档](http://localhost:8003/docs)
- [工作总结](WORK_SUMMARY.md)

## 部署脚本说明

| 脚本 | 用途 |
|------|------|
| `scripts/generate-secrets.py` | 生成所有安全密钥并保存到 .env |
| `scripts/check-env.sh` | 验证环境变量配置是否完整 |
| `scripts/deploy-ubuntu.sh` | Ubuntu 服务器自动化部署脚本 |
| `scripts/backup.sh` | 数据库自动备份脚本（每日 02:00） |
| `scripts/restore.sh` | 数据库恢复脚本 |
| `scripts/nginx.conf` | Nginx 生产配置模板 |

## 安全与优化

项目已通过全面的安全加固，安全评分：**88/100**

### 安全特性

- ✅ JWT 认证 + Redis 会话管理
- ✅ 多级权限控制 (RBAC)
- ✅ API 速率限制
- ✅ 文件上传内容验证 (magic bytes)
- ✅ SQL 注入防护 (ORM)
- ✅ XSS 防护 (DOMPurify)
- ✅ CORS 配置
- ✅ 安全响应头
- ✅ 密码复杂度验证

### 性能优化

- ✅ Docker 资源限制
- ✅ Redis 缓存优化
- ✅ 数据库连接池
- ✅ Nginx 反向代理
- ✅ 静态资源 CDN 就绪
- ✅ Gzip 压缩

## 更新历史

- 2026-04-02: 全面安全加固 (P0/P1/P2) + 技术债务修复 + 部署优化 + 文档整理
- 2026-03-17: 完成项目管理增强、API响应格式标准化
- 2026-02-07: 项目从Monitor-webAPI分离，成为独立项目
