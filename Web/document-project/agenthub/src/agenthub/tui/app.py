"""Textual TUI 主应用。"""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal
from textual.widgets import Footer, Header, Static

from agenthub.tui.screens.dashboard import DashboardScreen
from agenthub.tui.screens.sessions import SessionsScreen
from agenthub.tui.screens.settings import SettingsScreen
from agenthub.tui.screens.tasks import TasksScreen
from agenthub.tui.screens.mcp_manager import MCPManagerScreen


class SidebarItem(Static):
    """侧边栏导航项。"""

    def __init__(self, label: str, screen_name: str, **kwargs) -> None:
        super().__init__(label, **kwargs)
        self.screen_name = screen_name


class AgentHubApp(App):
    """AgentHub TUI 主应用。"""

    TITLE = "AgentHub"
    CSS_PATH = "styles.tcss"
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("d", "show_dashboard", "Dashboard"),
        Binding("s", "show_sessions", "Sessions"),
        Binding("k", "show_tasks", "Tasks"),
        Binding("m", "show_mcp", "MCP"),
        Binding("t", "show_settings", "Settings"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._current_screen = "dashboard"

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main-container"):
            with Container(id="sidebar"):
                yield SidebarItem("Dashboard [D]", "dashboard", id="nav-dashboard")
                yield SidebarItem("Sessions [S]", "sessions", id="nav-sessions")
                yield SidebarItem("Tasks [K]", "tasks", id="nav-tasks")
                yield SidebarItem("MCP [M]", "mcp", id="nav-mcp")
                yield SidebarItem("Settings [T]", "settings", id="nav-settings")
            with Container(id="content"):
                yield Static("Welcome to AgentHub", id="main-content")
        yield Footer()

    def on_mount(self) -> None:
        self.install_screen(DashboardScreen(), "dashboard")
        self.install_screen(SessionsScreen(), "sessions")
        self.install_screen(TasksScreen(), "tasks")
        self.install_screen(MCPManagerScreen(), "mcp")
        self.install_screen(SettingsScreen(), "settings")
        self.action_show_dashboard()

    def action_show_dashboard(self) -> None:
        self._switch_screen("dashboard")

    def action_show_sessions(self) -> None:
        self._switch_screen("sessions")

    def action_show_tasks(self) -> None:
        self._switch_screen("tasks")

    def action_show_mcp(self) -> None:
        self._switch_screen("mcp")

    def action_show_settings(self) -> None:
        self._switch_screen("settings")

    def action_refresh(self) -> None:
        current = self.get_screen(self._current_screen)
        if hasattr(current, "refresh_data"):
            current.refresh_data()

    def _switch_screen(self, screen_name: str) -> None:
        self._current_screen = screen_name
        self.switch_screen(screen_name)
