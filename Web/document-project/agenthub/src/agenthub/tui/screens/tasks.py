"""任务编排屏幕。

提供任务分解、并行编排、进度监控的完整 UI。
"""

from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Button,
    Input,
    Label,
    ProgressBar,
    RichLog,
    Static,
)

from agenthub.utils.i18n import t


class TaskCard(Static):
    """单个子任务卡片。"""

    def __init__(self, task_id: str, description: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self._task_id = task_id
        self._description = description

    def compose(self) -> ComposeResult:
        with Horizontal(classes="task-card-row"):
            yield Label(
                f"[pending] {self._description[:60]}",
                id=f"task-label-{self._task_id[:8]}",
                classes="task-label",
            )
            yield Static("", id=f"task-status-{self._task_id[:8]}", classes="task-status")

    def update_status(self, status: str, detail: str = "") -> None:
        status_text = t(f"status.{status}") if status != "unknown" else status
        try:
            label = self.query_one(f"#task-label-{self._task_id[:8]}", Label)
            label.update(f"[{status_text}] {self._description[:60]}")
        except Exception:
            pass


class TasksScreen(Screen):
    """任务编排屏幕。

    功能:
    - 输入主任务描述
    - 查看分解后的子任务列表
    - 一键启动并行编排
    - 实时进度监控
    """

    BINDINGS = [
        Binding("d", "decompose", "分解任务"),
        Binding("r", "run", "执行"),
        Binding("escape", "go_back", "返回"),
    ]

    CSS = """
    #tasks-screen { padding: 1; }
    .screen-title { text-style: bold; margin-bottom: 1; }
    .section-title { color: $accent; margin-top: 1; margin-bottom: 0; }
    #task-input-area { margin-bottom: 1; height: auto; }
    #task-input { height: 3; }
    .task-card-row { height: 1; padding: 0 1; }
    .task-label { width: 3fr; }
    .task-status { width: 1fr; }
    #progress-area { margin-top: 1; }
    #summary-area { margin-top: 1; }
    """

    def __init__(self) -> None:
        super().__init__()
        self._plan = None
        self._conductor = None

    def compose(self) -> ComposeResult:
        with Vertical(id="tasks-screen"):
            yield Label("任务编排", classes="screen-title")

            # 任务输入区
            with Vertical(id="task-input-area"):
                yield Label("主任务描述:", classes="section-title")
                yield Input(
                    placeholder="描述你要完成的任务 (例如: 重构项目的前端组件、优化后端 API 性能、编写测试)",
                    id="task-input",
                )
                with Horizontal():
                    yield Button("分解任务 [D]", variant="primary", id="btn-decompose")
                    yield Button("执行 [R]", variant="success", id="btn-run")
                    yield Button("取消", variant="default", id="btn-cancel")

            # 子任务列表
            yield Label("子任务列表", classes="section-title")
            with VerticalScroll(id="task-list"):
                yield Static("请先输入主任务并点击分解", id="task-placeholder")

            # 进度区域
            with Vertical(id="progress-area"):
                yield Label("执行进度", classes="section-title")
                yield ProgressBar(total=100, id="progress-bar")
                yield Static("", id="progress-text")

            # 结果摘要
            with Vertical(id="summary-area"):
                yield Label("执行日志", classes="section-title")
                log = RichLog(id="execution-log", highlight=True, markup=True)
                yield log

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-decompose":
            await self.action_decompose()
        elif event.button.id == "btn-run":
            await self.action_run()
        elif event.button.id == "btn-cancel":
            await self.action_cancel()

    async def action_decompose(self) -> None:
        """分解主任务。"""
        try:
            task_input = self.query_one("#task-input", Input)
            main_task = task_input.value.strip()
            if not main_task:
                self.notify("请输入主任务描述", severity="warning")
                return

            from agenthub.core.task import TaskDecomposer

            self._log("[dim]正在分析任务...[/dim]")
            decomposer = TaskDecomposer()
            plan = await decomposer.decompose(main_task)
            self._plan = plan

            # 清空列表并显示子任务
            task_list = self.query_one("#task-list", VerticalScroll)
            task_list.remove_children()

            if plan.total_tasks == 0:
                task_list.mount(Static("未能分解出子任务"))
                return

            for task in plan.sub_tasks:
                card = TaskCard(
                    task_id=task.id,
                    description=task.description,
                )
                task_list.mount(card)

            dep_info = " (有依赖)" if plan.has_dependencies else " (全部可并行)"
            self._log(f"[green]分解完成: {plan.total_tasks} 个子任务{dep_info}[/green]")
            self.notify(f"已分解为 {plan.total_tasks} 个子任务")

        except Exception as exc:
            self._log(f"[red]分解失败: {exc}[/red]")
            self.notify(f"分解失败: {exc}", severity="error")

    async def action_run(self) -> None:
        """执行编排。"""
        if not self._plan:
            self.notify("请先分解任务", severity="warning")
            return

        try:
            from agenthub.core.conductor import Conductor

            self._conductor = Conductor()

            project_path = self._get_project_path()
            orchestration_plan = await self._conductor.plan(
                main_task=self._plan.main_task,
                project_path=project_path,
            )

            state = await self._conductor.execute(orchestration_plan)
            self._log(f"[green]编排已启动 (ID: {orchestration_plan.id})[/green]")

            # 启动进度监控
            asyncio.create_task(self._monitor_progress(state))

        except Exception as exc:
            self._log(f"[red]启动失败: {exc}[/red]")
            self.notify(f"启动失败: {exc}", severity="error")

    async def action_cancel(self) -> None:
        """取消编排。"""
        if self._conductor:
            self._log("[yellow]正在取消...[/yellow]")
            active = await self._conductor.list_active()
            for state in active:
                await self._conductor.cancel(state.plan.id)
            self._log("[yellow]已取消[/yellow]")
            self.notify("已取消")

    async def _monitor_progress(self, state) -> None:
        """监控编排进度并更新 UI。"""
        try:
            while state.status.value not in ("completed", "failed", "cancelled"):
                total = len(state.plan.sub_tasks)
                if total > 0:
                    progress = int((state.completed_count + state.failed_count) / total * 100)
                    try:
                        bar = self.query_one("#progress-bar", ProgressBar)
                        bar.update(progress=progress)
                        text = self.query_one("#progress-text", Static)
                        text.update(
                            f"阶段 {state.current_phase + 1}/{state.plan.total_phases} | "
                            f"完成: {state.completed_count} | 失败: {state.failed_count}"
                        )
                    except Exception:
                        pass

                await asyncio.sleep(1)

            # 最终更新
            self._log(state.to_dict().__str__())
            self._log("[bold green]=== 编排完成 ===[/bold green]")

        except asyncio.CancelledError:
            pass

    def action_go_back(self) -> None:
        app = self.app
        if hasattr(app, "action_show_dashboard"):
            app.action_show_dashboard()

    def _log(self, message: str) -> None:
        try:
            log = self.query_one("#execution-log", RichLog)
            log.write(message)
        except Exception:
            pass

    def _get_project_path(self) -> str:
        """获取当前项目路径 (简化: 使用 cwd)。"""
        import os
        return os.getcwd()
