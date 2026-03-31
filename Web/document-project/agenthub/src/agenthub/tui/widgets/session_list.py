"""会话列表组件。"""

from __future__ import annotations

from textual.containers import VerticalScroll
from textual.message import Message
from textual.widgets import Static

from agenthub.utils.i18n import t


class SessionListWidget(VerticalScroll):
    """可滚动的会话列表。"""

    class SessionSelected(Message):
        """会话被选中事件。"""

        def __init__(self, session_id: str) -> None:
            super().__init__()
            self.session_id = session_id

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._sessions: list[dict] = []

    def update_sessions(self, sessions: list[dict]) -> None:
        """更新会话列表。"""
        self._sessions = sessions
        self._render()

    def _render(self) -> None:
        """渲染会话列表。"""
        self.remove_children()

        if not self._sessions:
            self.mount(Static(t("msg.no_sessions")))
            return

        for session in self._sessions:
            status = session.get("status", "unknown")
            adapter = session.get("adapter_type", "")
            project = session.get("project_path", "")
            branch = session.get("branch_name", "")

            status_text = t(f"status.{status}") if status != "unknown" else status
            line = f"[{status_text}] {adapter} | {project}"
            if branch:
                line += f" ({branch})"

            item = Static(line, classes=f"session-item {status}")
            self.mount(item)
