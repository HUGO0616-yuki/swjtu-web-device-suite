"""仪表盘屏幕。"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Label, Static

from agenthub.utils.i18n import t


class StatCard(Static):
    """统计卡片组件。"""

    def __init__(self, title: str, value: str = "0", **kwargs) -> None:
        super().__init__(**kwargs)
        self._title = title
        self._value = value

    def compose(self) -> ComposeResult:
        yield Label(self._title, classes="card-title")
        yield Label(self._value, id="card-value")

    def update_value(self, value: str) -> None:
        self.query_one("#card-value", Label).update(value)


class DashboardScreen(Screen):
    """主仪表盘屏幕。"""

    BINDINGS = [
        ("n", "new_session", "新建会话"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="dashboard"):
            yield Label("仪表盘", classes="screen-title")

            with Horizontal(id="stats-row"):
                yield StatCard("活跃会话", "0", id="stat-active")
                yield StatCard("运行中任务", "0", id="stat-running")
                yield StatCard("已完成任务", "0", id="stat-completed")
                yield StatCard("失败任务", "0", id="stat-failed")

            yield Label("最近活动", classes="section-title")
            yield Static("暂无活动记录", id="recent-activity")

            with Horizontal(id="quick-actions"):
                yield Button("新建会话 [N]", variant="primary", id="btn-new-session")
                yield Button("刷新 [R]", variant="default", id="btn-refresh")

    def refresh_data(self) -> None:
        """刷新仪表盘数据。"""
        # 后续对接数据库查询
        pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-new-session":
            self.action_new_session()
        elif event.button.id == "btn-refresh":
            self.refresh_data()

    def action_new_session(self) -> None:
        """切换到会话管理页面创建新会话。"""
        app = self.app
        if hasattr(app, "action_show_sessions"):
            app.action_show_sessions()
