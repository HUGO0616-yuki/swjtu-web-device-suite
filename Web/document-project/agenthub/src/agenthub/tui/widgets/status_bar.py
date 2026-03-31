"""状态栏组件。"""

from __future__ import annotations

from textual.widgets import Static

from agenthub.core.status_monitor import HealthStatus, SystemHealth


class StatusBarWidget(Static):
    """底部状态栏，显示系统健康状态。"""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._health: SystemHealth | None = None

    def update_health(self, health: SystemHealth) -> None:
        """更新健康状态显示。"""
        self._health = health
        self._render()

    def _render(self) -> None:
        if not self._health:
            self.update("状态: 等待初始化...")
            return

        status_icon = {
            HealthStatus.HEALTHY: "🟢",
            HealthStatus.DEGRADED: "🟡",
            HealthStatus.UNHEALTHY: "🔴",
        }.get(self._health.status, "⚪")

        text = (
            f"{status_icon} 活跃会话: {self._health.active_sessions} | "
            f"CPU: {self._health.total_cpu:.1f}% | "
            f"内存: {self._health.total_memory_mb:.0f}MB"
        )
        self.update(text)
