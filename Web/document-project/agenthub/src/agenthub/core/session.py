"""会话生命周期管理。

协调适配器、Git 服务和数据库，管理会话完整生命周期。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import AsyncGenerator

from agenthub.adapters.base import AdapterType, SessionConfig, SessionInfo
from agenthub.adapters.factory import create_adapter
from agenthub.services.git_service import GitService, WorktreeInfo
from agenthub.services.notification import NotificationService


@dataclass(frozen=True)
class SessionCreateRequest:
    """会话创建请求。"""

    project_path: str
    adapter_type: str = "claude_code"
    prompt: str | None = None
    use_worktree: bool = True
    model: str | None = None
    mcp_servers: list[dict] | None = None


@dataclass(frozen=True)
class SessionSnapshot:
    """会话快照，用于 UI 展示。"""

    id: str
    project_path: str
    adapter_type: str
    status: str
    pid: int | None
    branch: str | None
    worktree_path: str | None
    prompt: str | None
    output_lines: list[str]


class SessionLifecycleManager:
    """会话生命周期管理器。"""

    def __init__(self) -> None:
        self._git_service = GitService()
        self._notification = NotificationService()
        self._active_sessions: dict[str, SessionSnapshot] = {}
        self._output_buffers: dict[str, asyncio.Queue[str]] = {}
        self._output_history: dict[str, list[str]] = {}

    async def create(self, request: SessionCreateRequest) -> SessionSnapshot:
        """创建并启动新会话。"""
        # 创建 worktree
        worktree_info: WorktreeInfo | None = None
        if request.use_worktree:
            worktree_info = await self._git_service.create_session_worktree(
                request.project_path,
            )

        # 构建适配器配置
        config = SessionConfig(
            project_path=request.project_path,
            worktree_path=worktree_info.path if worktree_info else None,
            branch_name=worktree_info.branch if worktree_info else None,
            prompt=request.prompt,
            model=request.model,
            mcp_servers=request.mcp_servers,
        )

        # 启动 Agent
        adapter = create_adapter(request.adapter_type)
        info = await adapter.start_session(config)

        # 创建快照
        import uuid
        session_id = str(uuid.uuid4())
        snapshot = SessionSnapshot(
            id=session_id,
            project_path=request.project_path,
            adapter_type=request.adapter_type,
            status="running",
            pid=info.pid,
            branch=worktree_info.branch if worktree_info else None,
            worktree_path=worktree_info.path if worktree_info else None,
            prompt=request.prompt,
            output_lines=[],
        )

        self._active_sessions[session_id] = snapshot
        self._output_buffers[session_id] = asyncio.Queue()
        self._output_history[session_id] = []

        # 启动输出收集
        asyncio.create_task(self._collect_output(session_id, info.session_id, adapter))

        # 发送通知
        await self._notification.notify_session_created(
            project=request.project_path,
            agent_type=request.adapter_type,
            branch=worktree_info.branch if worktree_info else "main",
        )

        return snapshot

    async def stop(self, session_id: str) -> bool:
        """停止会话。"""
        snapshot = self._active_sessions.get(session_id)
        if not snapshot:
            return False

        adapter = create_adapter(snapshot.adapter_type)
        await adapter.stop_session(session_id)

        updated = SessionSnapshot(
            **{**snapshot.__dict__, "status": "stopped"},
        )
        self._active_sessions[session_id] = updated
        return True

    async def get_snapshot(self, session_id: str) -> SessionSnapshot | None:
        """获取会话快照。"""
        return self._active_sessions.get(session_id)

    async def list_active(self) -> list[SessionSnapshot]:
        """列出所有活跃会话。"""
        return list(self._active_sessions.values())

    async def get_output(self, session_id: str) -> AsyncGenerator[str, None]:
        """获取会话输出流。"""
        buffer = self._output_buffers.get(session_id)
        if not buffer:
            return

        while True:
            try:
                line = await asyncio.wait_for(buffer.get(), timeout=1.0)
                if not line:
                    break
                yield line
            except asyncio.TimeoutError:
                snapshot = self._active_sessions.get(session_id)
                if not snapshot or snapshot.status != "running":
                    break

    async def send_input(self, session_id: str, text: str) -> bool:
        """向会话发送输入。"""
        snapshot = self._active_sessions.get(session_id)
        if not snapshot or snapshot.status != "running":
            return False

        adapter = create_adapter(snapshot.adapter_type)
        return await adapter.send_input(session_id, text)

    async def cleanup(self) -> None:
        """清理所有资源。"""
        for session_id in list(self._active_sessions.keys()):
            await self.stop(session_id)

    async def _collect_output(
        self,
        internal_id: str,
        adapter_session_id: str,
        adapter: object,
    ) -> None:
        """收集适配器输出。"""
        buffer = self._output_buffers.get(internal_id)
        history = self._output_history.get(internal_id, [])

        async for line in adapter.stream_output(adapter_session_id):
            if buffer:
                await buffer.put(line)
            history.append(line)

            # 限制历史长度
            if len(history) > 1000:
                del history[:500]

        # 更新快照状态
        snapshot = self._active_sessions.get(internal_id)
        if snapshot:
            self._active_sessions[internal_id] = SessionSnapshot(
                **{**snapshot.__dict__, "status": "completed", "output_lines": history},
            )
