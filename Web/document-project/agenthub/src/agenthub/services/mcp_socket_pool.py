"""MCP Socket Pool - 共享 MCP 进程池。

管理 MCP 服务器进程的生命周期，支持跨会话复用:
- 按需启动 MCP 服务器进程
- 引用计数管理，最后一个消费者释放时关闭进程
- 健康检查与自动重启
- 进程状态监控
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class MCPProcessStatus(str, Enum):
    """MCP 进程状态。"""

    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    FAILED = "failed"


@dataclass(frozen=True)
class MCPServerSpec:
    """MCP 服务器启动规格。"""

    name: str
    command: str
    args: tuple[str, ...] = ()
    env: dict[str, str] | None = None


@dataclass
class MCPProcessEntry:
    """MCP 进程池条目 (可变内部状态)。"""

    spec: MCPServerSpec
    status: MCPProcessStatus = MCPProcessStatus.STOPPED
    process: asyncio.subprocess.Process | None = None
    ref_count: int = 0
    started_at: float = 0.0
    last_health_check: float = 0.0
    restart_count: int = 0
    max_restarts: int = 3
    error_message: str | None = None


@dataclass(frozen=True)
class MCPProcessInfo:
    """MCP 进程信息的不可变视图。"""

    name: str
    command: str
    status: str
    ref_count: int
    pid: int | None
    uptime_seconds: float
    restart_count: int
    error_message: str | None


class MCPSocketPool:
    """MCP 进程共享池。

    管理多个 MCP 服务器进程，允许跨会话复用:
    - acquire(name): 获取一个 MCP 服务器引用 (引用计数 +1)
    - release(name): 释放引用 (引用计数 -1，归零时停止进程)
    - get_info(): 获取所有进程的状态信息
    - health_check(): 检查所有进程健康状态
    """

    def __init__(self, max_processes: int = 10) -> None:
        self._max_processes = max_processes
        self._entries: dict[str, MCPProcessEntry] = {}
        self._lock = asyncio.Lock()

    async def acquire(
        self,
        spec: MCPServerSpec,
    ) -> MCPProcessInfo:
        """获取 MCP 服务器引用。

        如果进程未运行则启动，引用计数 +1。

        参数:
            spec: MCP 服务器规格

        返回:
            MCPProcessInfo 进程信息
        """
        async with self._lock:
            entry = self._entries.get(spec.name)

            if entry is None:
                if len(self._entries) >= self._max_processes:
                    raise RuntimeError(
                        f"MCP process pool full (max {self._max_processes})"
                    )
                entry = MCPProcessEntry(spec=spec)
                self._entries[spec.name] = entry

            entry.spec = spec
            entry.ref_count += 1

            if entry.status in (
                MCPProcessStatus.STOPPED,
                MCPProcessStatus.FAILED,
            ):
                await self._start_process(entry)

            return self._entry_to_info(entry)

    async def release(self, name: str) -> bool:
        """释放 MCP 服务器引用。

        引用计数 -1。归零时停止进程释放资源。

        参数:
            name: MCP 服务器名称

        返回:
            bool 是否成功释放
        """
        async with self._lock:
            entry = self._entries.get(name)
            if not entry or entry.ref_count <= 0:
                return False

            entry.ref_count -= 1

            if entry.ref_count <= 0:
                await self._stop_process(entry)
                entry.ref_count = 0

            return True

    async def health_check(self) -> dict[str, MCPProcessInfo]:
        """检查所有进程健康状态。

        运行中的进程会检查是否存活，失败的可自动重启。

        返回:
            dict[name, MCPProcessInfo] 所有进程的状态
        """
        async with self._lock:
            result: dict[str, MCPProcessInfo] = {}

            for name, entry in self._entries.items():
                if entry.status == MCPProcessStatus.RUNNING:
                    await self._check_alive(entry)

                result[name] = self._entry_to_info(entry)

            return result

    async def get_info(self, name: str) -> MCPProcessInfo | None:
        """获取单个进程信息。"""
        entry = self._entries.get(name)
        if not entry:
            return None
        return self._entry_to_info(entry)

    async def get_all_info(self) -> dict[str, MCPProcessInfo]:
        """获取所有进程信息。"""
        return {
            name: self._entry_to_info(entry)
            for name, entry in self._entries.items()
        }

    async def stop_all(self) -> int:
        """停止所有进程。

        返回:
            int 停止的进程数量
        """
        async with self._lock:
            count = 0
            for entry in self._entries.values():
                if entry.status in (
                    MCPProcessStatus.RUNNING,
                    MCPProcessStatus.STARTING,
                ):
                    await self._stop_process(entry)
                    count += 1
            return count

    async def restart(self, name: str) -> MCPProcessInfo | None:
        """重启指定 MCP 进程。"""
        async with self._lock:
            entry = self._entries.get(name)
            if not entry:
                return None

            if entry.status in (
                MCPProcessStatus.RUNNING,
                MCPProcessStatus.STARTING,
            ):
                await self._stop_process(entry)

            entry.restart_count += 1
            await self._start_process(entry)
            return self._entry_to_info(entry)

    # ── 内部方法 ──────────────────────────────────

    async def _start_process(self, entry: MCPProcessEntry) -> None:
        """启动 MCP 服务器进程。"""
        spec = entry.spec
        entry.status = MCPProcessStatus.STARTING
        entry.error_message = None

        try:
            import os

            env = dict(os.environ)
            if spec.env:
                env.update(spec.env)

            cmd = [spec.command, *spec.args]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            entry.process = process
            entry.status = MCPProcessStatus.RUNNING
            entry.started_at = time.monotonic()
            entry.last_health_check = time.monotonic()

            logger.info(
                "MCP process started: %s (pid=%d)",
                spec.name, process.pid,
            )

        except Exception as exc:
            entry.status = MCPProcessStatus.FAILED
            entry.error_message = str(exc)
            logger.error("Failed to start MCP process %s: %s", spec.name, exc)

    async def _stop_process(self, entry: MCPProcessEntry) -> None:
        """停止 MCP 服务器进程。"""
        entry.status = MCPProcessStatus.STOPPING

        if entry.process and entry.process.returncode is None:
            try:
                entry.process.terminate()
                try:
                    await asyncio.wait_for(entry.process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    entry.process.kill()
                    await entry.process.wait()
            except Exception as exc:
                logger.warning(
                    "Error stopping MCP process %s: %s",
                    entry.spec.name, exc,
                )

        entry.process = None
        entry.status = MCPProcessStatus.STOPPED
        logger.info("MCP process stopped: %s", entry.spec.name)

    async def _check_alive(self, entry: MCPProcessEntry) -> None:
        """检查进程是否存活。"""
        if not entry.process or entry.process.returncode is not None:
            # 进程已退出
            old_status = entry.status
            entry.status = MCPProcessStatus.FAILED
            entry.error_message = f"Process exited with code {entry.process.returncode if entry.process else 'N/A'}"

            if (
                entry.ref_count > 0
                and entry.restart_count < entry.max_restarts
            ):
                logger.warning(
                    "MCP process %s died, restarting (attempt %d/%d)",
                    entry.spec.name,
                    entry.restart_count + 1,
                    entry.max_restarts,
                )
                entry.restart_count += 1
                await self._start_process(entry)
            else:
                logger.error(
                    "MCP process %s died and cannot restart", entry.spec.name,
                )

        entry.last_health_check = time.monotonic()

    def _entry_to_info(self, entry: MCPProcessEntry) -> MCPProcessInfo:
        """将内部条目转换为不可变信息视图。"""
        uptime = 0.0
        if entry.started_at > 0 and entry.status == MCPProcessStatus.RUNNING:
            uptime = time.monotonic() - entry.started_at

        return MCPProcessInfo(
            name=entry.spec.name,
            command=entry.spec.command,
            status=entry.status.value,
            ref_count=entry.ref_count,
            pid=entry.process.pid if entry.process else None,
            uptime_seconds=round(uptime, 1),
            restart_count=entry.restart_count,
            error_message=entry.error_message,
        )
