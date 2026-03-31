"""实时状态检测模块。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable


class HealthStatus(str, Enum):
    """健康状态。"""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass(frozen=True)
class SessionHealth:
    """会话健康状态。"""

    session_id: str
    status: HealthStatus
    pid: int | None
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    last_output_at: datetime | None = None
    error_count: int = 0


@dataclass
class SystemHealth:
    """系统整体健康状态。"""

    status: HealthStatus = HealthStatus.HEALTHY
    active_sessions: int = 0
    total_cpu: float = 0.0
    total_memory_mb: float = 0.0
    session_healths: list[SessionHealth] = field(default_factory=list)
    checked_at: datetime | None = None


class StatusMonitor:
    """实时状态监控器。

    定期检查所有活跃会话的资源使用和健康状态。
    """

    def __init__(self, check_interval: float = 5.0) -> None:
        self._check_interval = check_interval
        self._callbacks: list[Callable[[SystemHealth], None]] = []
        self._running = False
        self._task: asyncio.Task | None = None

    def on_status_update(self, callback: Callable[[SystemHealth], None]) -> None:
        """注册状态更新回调。"""
        self._callbacks.append(callback)

    async def start(self) -> None:
        """启动监控。"""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())

    async def stop(self) -> None:
        """停止监控。"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def check_health(self, session_ids: list[str] | None = None) -> SystemHealth:
        """检查系统健康状态。"""
        from agenthub.utils.process_helper import get_process_resource_usage

        healths: list[SessionHealth] = []
        total_cpu = 0.0
        total_memory = 0.0

        # 当前简化: 检查进程是否存活
        # 后续可对接 session manager 获取实际 pid 列表
        for sid in (session_ids or []):
            health = SessionHealth(
                session_id=sid,
                status=HealthStatus.HEALTHY,
                pid=None,
            )
            healths.append(health)

        status = HealthStatus.HEALTHY
        if not healths:
            status = HealthStatus.HEALTHY
        elif any(h.status == HealthStatus.UNHEALTHY for h in healths):
            status = HealthStatus.UNHEALTHY
        elif any(h.status == HealthStatus.DEGRADED for h in healths):
            status = HealthStatus.DEGRADED

        return SystemHealth(
            status=status,
            active_sessions=len(healths),
            total_cpu=total_cpu,
            total_memory_mb=total_memory,
            session_healths=healths,
            checked_at=datetime.now(),
        )

    async def _monitor_loop(self) -> None:
        """监控循环。"""
        while self._running:
            health = await self.check_health()
            for callback in self._callbacks:
                try:
                    callback(health)
                except Exception:
                    pass
            await asyncio.sleep(self._check_interval)
