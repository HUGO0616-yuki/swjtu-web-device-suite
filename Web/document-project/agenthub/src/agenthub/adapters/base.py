"""Agent 适配器抽象基类。

定义所有 AI 工具适配器必须实现的接口。
"""

from __future__ import annotations

import abc
from dataclasses import dataclass
from enum import Enum
from typing import AsyncGenerator


class AdapterType(str, Enum):
    """支持的 Agent 类型。"""

    CLAUDE_CODE = "claude_code"
    GEMINI_CLI = "gemini_cli"
    CODEX = "codex"


@dataclass(frozen=True)
class SessionConfig:
    """会话创建配置。"""

    project_path: str
    worktree_path: str | None = None
    branch_name: str | None = None
    prompt: str | None = None
    model: str | None = None
    timeout: int = 600
    mcp_servers: list[dict] | None = None
    extra_args: list[str] | None = None


@dataclass(frozen=True)
class SessionInfo:
    """会话运行信息。"""

    session_id: str
    pid: int | None
    status: str
    project_path: str
    worktree_path: str | None
    adapter_type: AdapterType


@dataclass(frozen=True)
class AdapterStatus:
    """适配器运行状态。"""

    available: bool
    version: str | None = None
    path: str | None = None
    error: str | None = None


class AgentAdapter(abc.ABC):
    """Agent 适配器抽象基类。"""

    adapter_type: AdapterType

    def __init__(self, cli_path: str = "", timeout: int = 600) -> None:
        self._cli_path = cli_path
        self._timeout = timeout

    @abc.abstractmethod
    async def check_available(self) -> AdapterStatus:
        """检查 Agent 工具是否可用。"""

    @abc.abstractmethod
    async def start_session(self, config: SessionConfig) -> SessionInfo:
        """启动一个 Agent 会话。"""

    @abc.abstractmethod
    async def stop_session(self, session_id: str) -> bool:
        """停止一个 Agent 会话。"""

    @abc.abstractmethod
    async def get_session_status(self, session_id: str) -> SessionInfo | None:
        """获取会话状态。"""

    @abc.abstractmethod
    async def stream_output(self, session_id: str) -> AsyncGenerator[str, None]:
        """流式获取会话输出。"""

    @abc.abstractmethod
    async def send_input(self, session_id: str, text: str) -> bool:
        """向会话发送输入。"""

    @abc.abstractmethod
    async def list_sessions(self) -> list[SessionInfo]:
        """列出所有活跃会话。"""

    @abc.abstractmethod
    async def cleanup(self) -> None:
        """清理适配器资源。"""
