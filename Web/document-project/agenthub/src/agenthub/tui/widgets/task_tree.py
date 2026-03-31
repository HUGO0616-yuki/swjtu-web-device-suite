"""任务树组件。"""

from __future__ import annotations

from textual.widgets import Tree

from agenthub.models.task import TaskStatus
from agenthub.utils.i18n import t


class TaskTreeWidget(Tree):
    """任务树形展示组件。"""

    def __init__(self, **kwargs) -> None:
        super().__init__(label="任务", **kwargs)
        self._tasks: list[dict] = []

    def update_tasks(self, tasks: list[dict]) -> None:
        """更新任务列表。"""
        self._tasks = tasks
        self._render()

    def _render(self) -> None:
        """渲染任务树。"""
        self.clear()

        # 分离主任务和子任务
        main_tasks = [t for t in self._tasks if not t.get("parent_task_id")]
        sub_task_map: dict[str, list[dict]] = {}
        for task in self._tasks:
            parent_id = task.get("parent_task_id")
            if parent_id:
                sub_task_map.setdefault(parent_id, []).append(task)

        if not main_tasks:
            self.root.add_leaf(t("msg.no_tasks"))
            return

        for task in main_tasks:
            status = task.get("status", "pending")
            status_text = t(f"status.{status}")
            desc = task.get("description", "未命名任务")

            node = self.root.add(f"[{status_text}] {desc}", expand=True)

            # 添加子任务
            for sub in sub_task_map.get(task.get("id", ""), []):
                sub_status = sub.get("status", "pending")
                sub_status_text = t(f"status.{sub_status}")
                sub_desc = sub.get("description", "子任务")
                node.add_leaf(f"[{sub_status_text}] {sub_desc}")
