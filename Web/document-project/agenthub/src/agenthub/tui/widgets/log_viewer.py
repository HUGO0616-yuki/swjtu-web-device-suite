"""日志查看器组件。"""

from __future__ import annotations

from datetime import datetime

from textual.widgets import RichLog


class LogViewerWidget(RichLog):
    """实时日志查看器。"""

    def __init__(self, max_lines: int = 1000, **kwargs) -> None:
        super().__init__(max_lines=max_lines, **kwargs)

    def add_log(self, level: str, message: str) -> None:
        """添加一条日志。"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        level_style = {
            "DEBUG": "dim",
            "INFO": "",
            "WARNING": "yellow",
            "ERROR": "red",
        }
        style = level_style.get(level, "")
        self.write(f"[{timestamp}] [{level}] {message}")
