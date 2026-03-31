# 智能体码头 (AgentHub)

个性化 AI Agent 管理平台，支持跨项目会话管理和单项目多 Agent 任务编排。

## 功能特性

### Phase 1 - 核心基础

- **会话管理** - 创建、监控、停止 Agent 会话，支持多项目并行
- **适配器模式** - 统一接口适配 Claude Code / Gemini CLI / Codex 等多种 AI 工具
- **Git Worktree** - 每个会话自动创建独立 Worktree 分支，实现代码隔离
- **TUI 仪表盘** - 基于 Textual 的终端界面，实时查看会话、任务和日志

### Phase 2 - 任务编排

- **任务分解** - 将复杂任务自动分解为可执行的子任务树
- **并行编排 (Conductor)** - 多 Agent 并行执行子任务，分阶段调度
- **进度监控** - 实时追踪任务执行状态、成功率和耗时

### Phase 3 - MCP 与通知

- **MCP 服务器管理** - 管理全局 / 项目 / 会话三级 MCP 配置
- **MCP 进程池** - 复用 MCP 服务进程，减少启动开销
- **企业微信通知** - 9 种 Markdown 消息模板，支持级别过滤和冷却防刷

### Phase 4 - Web 仪表盘

- **Vue 3 Web UI** - 基于 Element Plus 的管理界面
- **会话管理页** - 可视化创建、监控和停止会话
- **任务看板** - 查看任务树和执行进度
- **MCP 配置页** - 在线编辑和启停 MCP 服务
- **日志查看** - 实时日志流和 WebSocket 推送

### Phase 5 - 高级功能

- **配置方案 (Profile)** - 为不同项目保存和切换独立配置集
- **Docker 沙箱** - 在容器中隔离执行 Agent 任务
- **Session Fork** - 从已有会话分叉出新会话，继承上下文

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3.10+ / FastAPI / SQLAlchemy 2.0 (async) |
| TUI | Textual / Rich |
| Web API | FastAPI / Uvicorn / WebSocket |
| Web UI | Vue 3 / TypeScript / Element Plus / Vite |
| 数据库 | SQLite (aiosqlite) |
| 通知 | 企业微信机器人 Webhook |

## 快速开始

### 安装

```bash
# 克隆项目
git clone <repository-url>
cd agenthub

# 安装 (含开发依赖)
pip install -e ".[dev]"
```

### 初始化

```bash
agenthub init
```

该命令会在 `~/.agenthub` 创建数据目录和默认配置文件 `agenthub.toml`。

### 启动

```bash
# TUI 模式 (默认)
agenthub tui

# Web API 模式
agenthub serve --port 8888

# Web UI 开发 (另一个终端)
cd web-ui
npm install
npm run dev
```

### 基本使用

```bash
# 直接运行 (无子命令时默认启动 TUI)
agenthub

# 查看运行状态
agenthub status

# 指定端口启动 Web 服务
agenthub serve --port 9000 --host 127.0.0.1
```

## 项目结构

```
agenthub/
├── config/                  # 默认配置文件
│   └── agenthub.toml
├── src/agenthub/
│   ├── adapters/            # Agent 适配器
│   │   ├── base.py          # 适配器抽象基类
│   │   ├── claude_code.py   # Claude Code 适配器
│   │   ├── gemini_cli.py    # Gemini CLI 适配器
│   │   ├── codex.py         # Codex 适配器
│   │   └── factory.py       # 适配器工厂
│   ├── api/                 # REST API
│   │   ├── app.py           # FastAPI 应用
│   │   ├── deps.py          # 依赖注入
│   │   └── routes/          # 路由模块
│   │       ├── sessions.py
│   │       ├── tasks.py
│   │       ├── mcp.py
│   │       └── ws.py
│   ├── core/                # 核心业务逻辑
│   │   ├── session.py       # 会话管理
│   │   ├── task.py          # 任务模型
│   │   ├── conductor.py     # 并行编排器
│   │   ├── progress.py      # 进度追踪
│   │   └── status_monitor.py
│   ├── models/              # SQLAlchemy 数据模型
│   ├── services/            # 业务服务层
│   │   ├── session_service.py
│   │   ├── task_service.py
│   │   ├── git_service.py
│   │   ├── mcp_service.py
│   │   ├── mcp_socket_pool.py
│   │   ├── notification.py
│   │   ├── dispatch.py
│   │   ├── docker_service.py
│   │   ├── profile_service.py
│   │   └── session_fork.py
│   ├── tui/                 # Textual TUI 界面
│   │   ├── app.py
│   │   ├── screens/
│   │   └── widgets/
│   ├── utils/               # 工具函数
│   ├── cli.py               # CLI 入口 (Click)
│   ├── config.py            # 配置管理
│   └── database.py          # 数据库初始化
├── tests/                   # 测试用例
├── web-ui/                  # Vue 3 前端
└── pyproject.toml           # 项目配置
```

## API 端点

### 会话管理 `/api/v1/sessions`

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/` | 创建会话 |
| `GET` | `/` | 列出所有会话 (支持 `?status=` 过滤) |
| `GET` | `/{session_id}` | 获取会话详情 |
| `POST` | `/{session_id}/stop` | 停止会话 |
| `DELETE` | `/{session_id}` | 删除会话 |

### 任务管理 `/api/v1/tasks`

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/` | 创建任务 |
| `GET` | `/session/{session_id}` | 获取会话的所有任务 |
| `POST` | `/decompose` | 分解主任务为子任务 |
| `POST` | `/{task_id}/status` | 更新任务状态 |

### MCP 管理 `/api/v1/mcp`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/` | 列出所有 MCP 配置 (支持 `?scope=` 和 `?enabled_only=`) |
| `POST` | `/` | 创建 MCP 配置 |
| `GET` | `/{config_id}` | 获取单个 MCP 配置 |
| `PUT` | `/{config_id}` | 更新 MCP 配置 |
| `PATCH` | `/{config_id}/toggle` | 启用/禁用 MCP 配置 |
| `DELETE` | `/{config_id}` | 删除 MCP 配置 |
| `GET` | `/resolve/{session_id}` | 解析会话的有效 MCP 配置 |

### WebSocket `/api/v1/ws`

| 端点 | 说明 |
|------|------|
| `/live` | 实时事件推送 |

推送事件类型: `session_created` / `session_status_changed` / `session_output` / `task_status_changed` / `health_update`

### 健康检查

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/v1/health` | 服务健康状态 |

## 配置说明

配置文件位于 `~/.agenthub/agenthub.toml`，首次运行 `agenthub init` 自动生成。

```toml
[app]
name = "智能体码头"
language = "zh-CN"
data_dir = "~/.agenthub"

[database]
type = "sqlite"
path = "{data_dir}/agenthub.db"

[agents]
default = "claude_code"              # 默认 Agent: claude_code / gemini_cli / codex

[agents.claude_code]
cli_path = ""                         # CLI 路径 (留空自动检测)
timeout = 600                         # 超时时间 (秒)
max_sessions = 5                      # 最大并发会话数

[git]
worktree_base_dir = ""                # Worktree 基础目录
branch_prefix = "agenthub/"           # 分支命名前缀
auto_cleanup = true                   # 自动清理已完成的 worktree

[notification]
enabled = false                       # 启用企业微信通知
webhook_url = ""                      # 企业微信机器人 Webhook URL
level = "important"                   # 通知级别: all / important / error_only

[tui]
theme = "dark"                        # TUI 主题
refresh_interval = 2                  # 刷新间隔 (秒)

[api]
port = 8888                           # Web API 端口
websocket_enabled = true              # 启用 WebSocket

[logging]
level = "INFO"                        # 日志级别: DEBUG / INFO / WARNING / ERROR
file = "{data_dir}/logs/agenthub.log"
retention_days = 30                   # 日志保留天数
```

## 开发指南

### 运行测试

```bash
# 运行全部测试
pytest tests/ -v

# 运行并查看覆盖率
pytest --cov=src/agenthub --cov-report=term-missing

# 仅运行单元测试
pytest tests/ -v -m unit

# 仅运行集成测试
pytest tests/ -v -m integration
```

### 代码检查

```bash
# Ruff 代码检查
ruff check src/

# MyPy 类型检查
mypy src/
```

### Web UI 开发

```bash
cd web-ui
npm install
npm run dev          # 启动开发服务器
npm run build        # 生产构建
npm run lint         # ESLint 检查
```

## 部署

### Docker 部署

```bash
# 构建镜像
docker build -t agenthub .

# 运行容器
docker run -d \
  --name agenthub \
  -p 8888:8888 \
  -v ~/.agenthub:/root/.agenthub \
  agenthub serve --host 0.0.0.0 --port 8888
```

### 直接部署

```bash
pip install -e .
agenthub init
agenthub serve --host 0.0.0.0 --port 8888
```

## 许可证

[MIT](LICENSE)
