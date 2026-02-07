# Monitor项目 - 设备监控系统

## 项目概述

Monitor项目是一个完全独立的设备监控系统，用于监控设备状态、进程管理和告警处理。

## 技术栈

- **前端**: Vue3 + TypeScript + Element Plus
- **后端**: FastAPI + Python 3.11
- **数据库**: MySQL 8.0
- **缓存**: Redis 7.0
- **部署**: Docker + Docker Compose

## 项目结构

```
monitor-project/
├── frontend/              # Monitor前端
│   └── monitor-ui/
├── backend/              # Monitor后端
│   ├── monitor-service/ # 监控服务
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

- 前端: http://localhost:5173
- 后端API文档: http://localhost:8002/docs
- 认证服务: http://localhost:8001/docs

## 环境变量

主要环境变量在 `docker-compose.yml` 中配置：

- **MySQL**:
  - 端口: 3307
  - Root密码: monitor_root_password
  - 数据库: monitor_db, monitor_shared_db

- **Redis**:
  - 端口: 6380

- **服务端口**:
  - Shared Service: 8001
  - Monitor Service: 8002
  - Frontend: 5173

## 独立性说明

本项目完全独立运行，不依赖Document项目：
- 独立的MySQL实例（端口3307）
- 独立的Redis实例（端口6380）
- 独立的认证服务
- 独立的前端应用

## 功能模块

### 监控功能
- 设备状态监控
- 进程管理
- 告警处理
- 性能指标采集

### 认证功能
- 用户登录/注册
- 角色权限管理
- 操作日志记录

## 开发指南

### 前端开发

```bash
cd frontend/monitor-ui
npm install
npm run dev
```

### 后端开发

```bash
cd backend/monitor-service
pip install -r requirements.txt
python run.py
```

## 维护

### 查看日志

```bash
# 查看所有服务日志
docker-compose logs -f

# 查看特定服务日志
docker-compose logs -f monitor-service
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

## 更新历史

- 2026-02-07: 项目从Monitor-webAPI分离，成为独立项目
