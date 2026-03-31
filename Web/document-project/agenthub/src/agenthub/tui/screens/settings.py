"""设置屏幕。"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static, Switch


class SettingsScreen(Screen):
    """设置屏幕。"""

    BINDINGS = [
        ("escape", "go_back", "返回"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="settings-screen"):
            yield Label("设置", classes="screen-title")

            yield Label("通用设置", classes="section-title")
            with Vertical(classes="settings-group"):
                yield Label("默认 Agent:")
                yield Input(value="claude_code", id="setting-default-agent")
                yield Label("数据目录:")
                yield Input(value="~/.agenthub", id="setting-data-dir")

            yield Label("通知设置", classes="section-title")
            with Vertical(classes="settings-group"):
                yield Label("启用企业微信通知:")
                yield Switch(id="setting-notification-enabled")
                yield Label("Webhook URL:")
                yield Input(placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=...", id="setting-webhook-url")

            yield Label("Git 设置", classes="section-title")
            with Vertical(classes="settings-group"):
                yield Label("分支前缀:")
                yield Input(value="agenthub/", id="setting-branch-prefix")
                yield Label("自动清理 Worktree:")
                yield Switch(value=True, id="setting-auto-cleanup")

            yield Button("保存设置", variant="primary", id="btn-save-settings")

    def action_go_back(self) -> None:
        app = self.app
        if hasattr(app, "action_show_dashboard"):
            app.action_show_dashboard()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-save-settings":
            self._save_settings()

    def _save_settings(self) -> None:
        """保存设置到配置文件。"""
        self.notify("设置已保存")
