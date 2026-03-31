"""Claude Code 适配器。

通过 subprocess 管理 Claude Code CLI 进程。
"""

from __future__ import annotations

import asyncio
import os
import shutil
from typing import AsyncGenerator

from agenthub.adapters.base import (
    AdapterStatus,
    AdapterType,
    AgentAdapter,
    SessionConfig,
    SessionInfo,
)


class ClaudeCodeAdapter(AgentAdapter):
    """Claude Code CLI 适配器。"""

    adapter_type = AdapterType.CLAUDE_CODE

    def __init__(self, cli_path: str = "", timeout: int = 600) -> None:
        super().__init__(cli_path, timeout)
        self._processes: dict[str, asyncio.subprocess.Process] = {}
        self._output_buffers: dict[str, asyncio.Queue[str]] = {}

    async def check_available(self) -> AdapterStatus:
        """检查 Claude Code 是否安装。"""
        cli = self._resolve_cli_path()
        if not cli:
            return AdapterStatus(
                available=False,
                error="未找到 Claude Code CLI，请确认已安装 claude 命令",
            )

        try:
            proc = await asyncio.create_subprocess_exec(
                cli, "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            version = stdout.decode().strip() if stdout else None
            return AdapterStatus(available=True, version=version, path=cli)
        except (asyncio.TimeoutError, OSError) as exc:
            return AdapterStatus(available=False, error=str(exc))

    async def start_session(self, config: SessionConfig) -> SessionInfo:
        """启动 Claude Code 会话。"""
        cli = self._resolve_cli_path()
        if not cli:
            raise FileNotFoundError("Claude Code CLI 未找到")

        args = self._build_args(config)
        work_dir = config.worktree_path or config.project_path

        env = {**os.environ}
        if config.mcp_servers:
            # MCP 配置通过环境变量或临时文件传递
            import json
            import tempfile

            mcp_config = {"mcpServers": {}}
            for server in config.mcp_servers:
                name = server.get("name", "default")
                mcp_config["mcpServers"][name] = server.get("config", {})

            config_file = tempfile.NamedTemporaryFile(
                mode="w", suffix=".json", delete=False, prefix="agenthub_mcp_",
            )
            config_file.write(json.dumps(mcp_config, ensure_ascii=False))
            config_file.close()
            env["CLAUDE_MCP_CONFIG"] = config_file.name

        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.PIPE if config.prompt else asyncio.subprocess.DEVNULL,
            cwd=work_dir,
            env=env,
        )

        session_id = str(id(proc))
        self._processes[session_id] = proc
        self._output_buffers[session_id] = asyncio.Queue()

        # 启动输出收集任务
        asyncio.create_task(self._collect_output(session_id, proc))

        # 如果有初始 prompt，发送给进程
        if config.prompt and proc.stdin:
            proc.stdin.write(f"{config.prompt}\n".encode())
            await proc.stdin.drain()

        return SessionInfo(
            session_id=session_id,
            pid=proc.pid,
            status="running",
            project_path=config.project_path,
            worktree_path=config.worktree_path,
            adapter_type=self.adapter_type,
        )

    async def stop_session(self, session_id: str) -> bool:
        """停止会话。"""
        proc = self._processes.get(session_id)
        if not proc or proc.returncode is not None:
            return False

        proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), timeout=5)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()

        self._cleanup_session(session_id)
        return True

    async def get_session_status(self, session_id: str) -> SessionInfo | None:
        """获取会话状态。"""
        proc = self._processes.get(session_id)
        if not proc:
            return None

        status = "running" if proc.returncode is None else "stopped"
        return SessionInfo(
            session_id=session_id,
            pid=proc.pid,
            status=status,
            project_path="",
            worktree_path=None,
            adapter_type=self.adapter_type,
        )

    async def stream_output(self, session_id: str) -> AsyncGenerator[str, None]:
        """流式获取输出。"""
        buffer = self._output_buffers.get(session_id)
        if not buffer:
            return

        while True:
            try:
                line = await asyncio.wait_for(buffer.get(), timeout=1.0)
                yield line
            except asyncio.TimeoutError:
                proc = self._processes.get(session_id)
                if not proc or proc.returncode is not None:
                    break

    async def send_input(self, session_id: str, text: str) -> bool:
        """向会话发送输入。"""
        proc = self._processes.get(session_id)
        if not proc or proc.returncode is not None or not proc.stdin:
            return False

        proc.stdin.write(f"{text}\n".encode())
        await proc.stdin.drain()
        return True

    async def list_sessions(self) -> list[SessionInfo]:
        """列出所有活跃会话。"""
        sessions = []
        for sid, proc in list(self._processes.items()):
            status = "running" if proc.returncode is None else "stopped"
            sessions.append(SessionInfo(
                session_id=sid,
                pid=proc.pid,
                status=status,
                project_path="",
                worktree_path=None,
                adapter_type=self.adapter_type,
            ))
        return sessions

    async def cleanup(self) -> None:
        """清理所有进程。"""
        for sid in list(self._processes.keys()):
            await self.stop_session(sid)

    def _resolve_cli_path(self) -> str:
        """解析 CLI 路径。"""
        if self._cli_path and os.path.isfile(self._cli_path):
            return self._cli_path

        # 自动检测
        for name in ("claude", "claude.exe", "claude-code"):
            found = shutil.which(name)
            if found:
                return found

        return ""

    def _build_args(self, config: SessionConfig) -> list[str]:
        """构建 CLI 参数。"""
        cli = self._resolve_cli_path()
        args = [cli]

        if config.model:
            args.extend(["--model", config.model])

        if config.extra_args:
            args.extend(config.extra_args)

        # 非交互模式用于自动化任务
        if config.prompt:
            args.extend(["--print", config.prompt])

        return args

    async def _collect_output(
        self,
        session_id: str,
        proc: asyncio.subprocess.Process,
    ) -> None:
        """收集进程输出到缓冲队列。"""
        buffer = self._output_buffers.get(session_id)
        if not buffer:
            return

        async def _read_stream(stream: asyncio.StreamReader | None) -> None:
            if not stream:
                return
            while True:
                line = await stream.readline()
                if not line:
                    break
                await buffer.put(line.decode(errors="replace"))

        await asyncio.gather(
            _read_stream(proc.stdout),
            _read_stream(proc.stderr),
        )

        # 进程结束后放入结束标记
        await buffer.put("")
        self._cleanup_session(session_id)

    def _cleanup_session(self, session_id: str) -> None:
        """清理会话资源。"""
        self._processes.pop(session_id, None)
        self._output_buffers.pop(session_id, None)
