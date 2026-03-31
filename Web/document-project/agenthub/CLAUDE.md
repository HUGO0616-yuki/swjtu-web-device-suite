# AgentHub CLAUDE.md

## 项目概述

**智能体码头 (AgentHub)** - 个性化 AI Agent 管理工具，支持跨项目会话管理和单项目多 Agent 任务编排。

## 技术栈

- **Python 3.11+** + Textual (TUI) + FastAPI (Web API)
- **SQLite** (SQLAlchemy 2.0 async)
- **Vue 3** Web UI (Phase 4)
- **企业微信机器人**通知

## 开发命令

```bash
# 安装
pip install -e ".[dev]"

# 运行 TUI
agenthub tui

# 运行 Web API
agenthub serve --port 8888

# 运行测试
pytest --cov=src/agenthub --cov-report=term-missing

# 代码检查
ruff check src/
mypy src/
```

## 项目结构

- `src/agenthub/core/` - 核心业务逻辑 (会话管理, 任务分解, 状态监控)
- `src/agenthub/adapters/` - AI 工具适配器 (Claude Code, Gemini CLI, Codex)
- `src/agenthub/services/` - 业务服务 (会话, 任务, Git, 通知)
- `src/agenthub/models/` - SQLAlchemy 数据模型
- `src/agenthub/tui/` - Textual TUI 界面
- `src/agenthub/api/` - FastAPI REST + WebSocket
- `src/agenthub/utils/` - 工具函数
- `tests/` - 测试用例

## 关键模式

1. **适配器模式**: `AgentAdapter` 抽象基类，通过 `create_adapter()` 工厂创建具体实例
2. **不可变数据类**: 所有配置和数据传输使用 `frozen=True` 的 dataclass
3. **异步优先**: 所有 I/O 操作使用 async/await
4. **全中文 UI**: 所有用户可见文本通过 `utils/i18n.py` 管理

## 代码风格

- 行宽 100 字符
- 使用 type hints
- frozen dataclass 优先
- 函数 < 50 行
- 文件 < 800 行
