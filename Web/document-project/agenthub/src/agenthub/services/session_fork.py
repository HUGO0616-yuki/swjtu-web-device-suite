"""Session Fork - 会话上下文继承。

允许从现有会话创建新会话，继承:
- 父会话的输出历史
- MCP 配置
- 项目上下文
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any

from agenthub.adapters.base import SessionConfig
from agenthub.adapters.factory import create_adapter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ForkOptions:
    """Fork 选项。"""

    inherit_output: bool = True
    inherit_mcp: bool = True
    inherit_worktree: bool = False
    new_prompt: str | None = None
    adapter_override: str | None = None


@dataclass(frozen=True)
class ForkedSessionInfo:
    """Fork 后的新会话信息。"""

    original_session_id: str
    new_session_id: str
    inherited_context: dict[str, Any]
    adapter_type: str


class SessionForkService:
    """会话 Fork 服务。

    从父会话 fork 出一个新会话:
    1. 继承父会话的输出历史作为上下文
    2. 继承父会话的 MCP 配置
    3. 可选择继承或创建新的 worktree
    4. 启动新的 Agent 会话
    """

    def __init__(self) -> None:
        self._fork_history: dict[str, ForkedSessionInfo] = {}

    async def fork(
        self,
        parent_session_id: str,
        project_path: str,
        options: ForkOptions | None = None,
        parent_output: list[str] | None = None,
        parent_mcp_config: dict[str, Any] | None = None,
        parent_worktree_path: str | None = None,
    ) -> ForkedSessionInfo:
        """从父会话 fork 一个新会话。

        参数:
            parent_session_id: 父会话 ID
            project_path: 项目路径
            options: Fork 选项
            parent_output: 父会话的输出历史
            parent_mcp_config: 父会话的 MCP 配置
            parent_worktree_path: 父会话的 worktree 路径
        """
        opts = options or ForkOptions()
        new_id = uuid.uuid4().hex[:12]

        inherited: dict[str, Any] = {}

        # 1. 继承输出历史作为上下文
        if opts.inherit_output and parent_output:
            inherited["output_history"] = parent_output[-100:]  # 最近 100 行

        # 2. 继承 MCP 配置
        mcp_servers = None
        if opts.inherit_mcp and parent_mcp_config:
            mcp_servers = parent_mcp_config.get("mcpServers", [])
            inherited["mcp_servers"] = mcp_servers

        # 3. Worktree 策略
        worktree_path = None
        if opts.inherit_worktree and parent_worktree_path:
            worktree_path = parent_worktree_path
            inherited["worktree_path"] = worktree_path

        # 4. 构建 prompt
        prompt_parts = []
        if opts.new_prompt:
            prompt_parts.append(opts.new_prompt)
        if inherited.get("output_history"):
            history_text = "\n".join(inherited["output_history"][-20:])
            prompt_parts.append(
                f"[上下文继承 - 父会话 {parent_session_id} 的最近输出]\n{history_text}"
            )

        combined_prompt = "\n\n".join(prompt_parts) if prompt_parts else None

        # 5. 创建适配器配置
        adapter_type = opts.adapter_override or "claude_code"
        config = SessionConfig(
            project_path=project_path,
            worktree_path=worktree_path,
            prompt=combined_prompt,
            mcp_servers=mcp_servers,
        )

        # 6. 启动新会话
        adapter = create_adapter(adapter_type)
        session_info = await adapter.start_session(config)

        fork_info = ForkedSessionInfo(
            original_session_id=parent_session_id,
            new_session_id=new_id,
            inherited_context=inherited,
            adapter_type=adapter_type,
        )

        self._fork_history[new_id] = fork_info
        logger.info(
            "Session forked: %s -> %s",
            parent_session_id, new_id,
        )

        return fork_info

    async def get_fork_info(self, session_id: str) -> ForkedSessionInfo | None:
        """获取 Fork 信息。"""
        return self._fork_history.get(session_id)

    async def list_forks(self, parent_session_id: str) -> list[ForkedSessionInfo]:
        """列出从指定父会话 fork 出的所有子会话。"""
        return [
            info for info in self._fork_history.values()
            if info.original_session_id == parent_session_id
        ]
