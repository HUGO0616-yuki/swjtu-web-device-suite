"""会话管理屏幕。"""

from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Select, Static

from agenthub.adapters.factory import get_supported_types
from agenthub.utils.i18n import t


class SessionItem(Static):
    """会话列表项。"""

    def __init__(self, session_data: dict, **kwargs) -> None:
        super().__init__(**kwargs)
        self._data = session_data

    def compose(self) -> ComposeResult:
        status = self._data.get("status", "unknown")
        adapter = self._data.get("adapter_type", "")
        project = self._data.get("project_path", "")
        branch = self._data.get("branch_name", "main")

        status_text = t(f"status.{status}") if status != "unknown" else status

        with Horizontal():
            yield Label(f"[{status_text}] {adapter}", classes="session-info")
            yield Label(f"{project}", classes="session-path")
            yield Label(f"分支: {branch}", classes="session-branch")
            yield Button("停止", variant="error", classes="session-stop")
            yield Button("日志", variant="default", classes="session-logs")


class SessionsScreen(Screen):
    """会话管理屏幕。"""

    BINDINGS = [
        ("n", "new_session", "新建会话"),
        ("escape", "go_back", "返回"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="sessions-screen"):
            yield Label("会话管理", classes="screen-title")

            # 创建会话表单
            with Horizontal(id="create-form"):
                yield Input(placeholder="项目路径", id="input-project-path")
                adapter_options = [(t(f"adapter.{at.value}"), at.value) for at in get_supported_types()]
                yield Select(adapter_options, id="select-adapter", value="claude_code")
                yield Input(placeholder="初始提示 (可选)", id="input-prompt")
                yield Button("创建会话", variant="primary", id="btn-create")

            # 会话列表
            yield Label("活跃会话", classes="section-title")
            with Vertical(id="session-list"):
                yield Static(t("msg.no_sessions"), id="no-sessions-msg")

    def refresh_data(self) -> None:
        """刷新会话列表。"""
        # 后续对接数据库查询
        pass

    def action_new_session(self) -> None:
        """聚焦到创建表单。"""
        try:
            self.query_one("#input-project-path", Input).focus()
        except Exception:
            pass

    def action_go_back(self) -> None:
        app = self.app
        if hasattr(app, "action_show_dashboard"):
            app.action_show_dashboard()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-create":
            await self._handle_create()

    async def _handle_create(self) -> None:
        """处理创建会话。"""
        try:
            project_path = self.query_one("#input-project-path", Input).value
            adapter = self.query_one("#select-adapter", Select).value
            prompt = self.query_one("#input-prompt", Input).value

            if not project_path:
                self.notify("请输入项目路径", severity="warning")
                return

            self.notify(f"正在创建会话: {project_path}")

            # 后续对接 SessionLifecycleManager
            # manager = SessionLifecycleManager()
            # request = SessionCreateRequest(
            #     project_path=project_path,
            #     adapter_type=adapter or "claude_code",
            #     prompt=prompt or None,
            # )
            # snapshot = await manager.create(request)

        except Exception as exc:
            self.notify(f"创建失败: {exc}", severity="error")
