"""Progress monitoring and result aggregation for parallel task execution."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable


class TaskExecutionStatus(str, Enum):
    """Task execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class TaskProgress:
    """Progress of a single task execution."""

    task_id: str
    status: TaskExecutionStatus
    progress_percent: int = 0
    output_lines: int = 0
    started_at: str | None = None
    finished_at: str | None = None
    duration_seconds: float | None = None
    error: str | None = None


@dataclass(frozen=True)
class AggregatedResult:
    """Aggregated result of all tasks in an orchestration."""

    plan_id: str
    main_task: str
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    cancelled_tasks: int
    total_duration_seconds: float
    task_results: tuple[TaskProgress, ...]
    success_rate: float

    @property
    def is_success(self) -> bool:
        return self.failed_tasks == 0 and self.cancelled_tasks == 0


class ProgressMonitor:
    """Monitors parallel task execution progress.

    Features:
    - Real-time status tracking per task
    - Progress callbacks for UI updates
    - Result aggregation when all tasks complete
    """

    def __init__(self, plan_id: str, main_task: str) -> None:
        self._plan_id = plan_id
        self._main_task = main_task
        self._started_at = datetime.now()
        self._task_progress: dict[str, TaskProgress] = {}
        self._callbacks: list[Callable[[str, TaskProgress], None]] = []
        self._output_counts: dict[str, int] = {}

    def register_task(self, task_id: str) -> None:
        """Register a task for monitoring."""
        self._task_progress[task_id] = TaskProgress(
            task_id=task_id,
            status=TaskExecutionStatus.PENDING,
        )
        self._output_counts[task_id] = 0

    def on_progress_update(
        self,
        callback: Callable[[str, TaskProgress], None],
    ) -> None:
        """Register a progress update callback."""
        self._callbacks.append(callback)

    def update_task(
        self,
        task_id: str,
        status: TaskExecutionStatus,
        error: str | None = None,
    ) -> None:
        """Update task status and notify callbacks."""
        old = self._task_progress.get(task_id)
        if not old:
            return

        now = datetime.now()
        duration = None
        if old.started_at and status in (
            TaskExecutionStatus.COMPLETED,
            TaskExecutionStatus.FAILED,
            TaskExecutionStatus.CANCELLED,
        ):
            try:
                started = datetime.fromisoformat(old.started_at)
                duration = (now - started).total_seconds()
            except (ValueError, TypeError):
                pass

        updated = TaskProgress(
            task_id=task_id,
            status=status,
            progress_percent=100 if status == TaskExecutionStatus.COMPLETED else old.progress_percent,
            output_lines=old.output_lines,
            started_at=old.started_at or now.isoformat() if status == TaskExecutionStatus.RUNNING else old.started_at,
            finished_at=now.isoformat() if duration is not None else None,
            duration_seconds=duration,
            error=error,
        )
        self._task_progress[task_id] = updated

        for callback in self._callbacks:
            try:
                callback(task_id, updated)
            except Exception:
                pass

    def increment_output(self, task_id: str, lines: int = 1) -> None:
        """Increment output line count for a task."""
        old = self._task_progress.get(task_id)
        if not old:
            return

        self._output_counts[task_id] = self._output_counts.get(task_id, 0) + lines
        updated = TaskProgress(
            task_id=task_id,
            status=old.status,
            progress_percent=old.progress_percent,
            output_lines=self._output_counts[task_id],
            started_at=old.started_at,
            finished_at=old.finished_at,
            duration_seconds=old.duration_seconds,
            error=old.error,
        )
        self._task_progress[task_id] = updated

    def get_task_progress(self, task_id: str) -> TaskProgress | None:
        """Get progress for a specific task."""
        return self._task_progress.get(task_id)

    def get_all_progress(self) -> list[TaskProgress]:
        """Get progress for all tasks."""
        return list(self._task_progress.values())

    def aggregate(self) -> AggregatedResult:
        """Aggregate results from all tasks."""
        total = len(self._task_progress)
        completed = sum(
            1 for p in self._task_progress.values()
            if p.status == TaskExecutionStatus.COMPLETED
        )
        failed = sum(
            1 for p in self._task_progress.values()
            if p.status == TaskExecutionStatus.FAILED
        )
        cancelled = sum(
            1 for p in self._task_progress.values()
            if p.status == TaskExecutionStatus.CANCELLED
        )

        total_duration = (datetime.now() - self._started_at).total_seconds()
        success_rate = completed / total if total > 0 else 0.0

        return AggregatedResult(
            plan_id=self._plan_id,
            main_task=self._main_task,
            total_tasks=total,
            completed_tasks=completed,
            failed_tasks=failed,
            cancelled_tasks=cancelled,
            total_duration_seconds=total_duration,
            task_results=tuple(self._task_progress.values()),
            success_rate=success_rate,
        )

    def get_summary_text(self) -> str:
        """Get a human-readable summary in Chinese."""
        result = self.aggregate()
        lines = [
            f"=== \u4efb\u52a1\u6267\u884c\u62a5\u544a ===",
            f"\u4e3b\u4efb\u52a1: {self._main_task}",
            f"\u603b\u4efb\u52a1: {result.total_tasks}",
            f"\u5b8c\u6210: {result.completed_tasks} | \u5931\u8d25: {result.failed_tasks} | \u53d6\u6d88: {result.cancelled_tasks}",
            f"\u6210\u529f\u7387: {result.success_rate:.0%}",
            f"\u603b\u8017\u65f6: {result.total_duration_seconds:.1f}\u79d2",
            "",
        ]

        for p in self._task_progress.values():
            status_text = {
                TaskExecutionStatus.PENDING: "\u7b49\u5f85",
                TaskExecutionStatus.RUNNING: "\u8fd0\u884c\u4e2d",
                TaskExecutionStatus.COMPLETED: "\u5b8c\u6210",
                TaskExecutionStatus.FAILED: "\u5931\u8d25",
                TaskExecutionStatus.CANCELLED: "\u53d6\u6d88",
            }.get(p.status, str(p.status))
            duration_text = f" ({p.duration_seconds:.1f}s)" if p.duration_seconds else ""
            lines.append(f"  [{status_text}] {p.task_id[:8]}...{duration_text}")

        return "\n".join(lines)
