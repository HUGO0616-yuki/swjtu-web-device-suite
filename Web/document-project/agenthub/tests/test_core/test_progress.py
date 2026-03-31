"""Progress monitoring tests (Phase 2)."""
from __future__ import annotations
import pytest
from agenthub.core.progress import (
    ProgressMonitor,
    TaskExecutionStatus,
    AggregatedResult,
)

class TestProgressMonitor:
    def test_register_and_get_task(self):
        monitor = ProgressMonitor("plan-001", "main task")
        monitor.register_task("t1")
        monitor.register_task("t2")
        p1 = monitor.get_task_progress("t1")
        assert p1 is not None
        assert p1.task_id == "t1"
        assert p1.status == TaskExecutionStatus.PENDING

    def test_update_task_running(self):
        monitor = ProgressMonitor("plan-002", "test")
        monitor.register_task("t1")
        monitor.update_task("t1", TaskExecutionStatus.RUNNING)
        p = monitor.get_task_progress("t1")
        assert p.status == TaskExecutionStatus.RUNNING
        assert p.started_at is not None

    def test_update_task_completed(self):
        monitor = ProgressMonitor("plan-003", "test")
        monitor.register_task("t1")
        monitor.update_task("t1", TaskExecutionStatus.RUNNING)
        monitor.update_task("t1", TaskExecutionStatus.COMPLETED)
        p = monitor.get_task_progress("t1")
        assert p.status == TaskExecutionStatus.COMPLETED
        assert p.progress_percent == 100
        assert p.finished_at is not None

    def test_update_task_failed(self):
        monitor = ProgressMonitor("plan-004", "test")
        monitor.register_task("t1")
        monitor.update_task("t1", TaskExecutionStatus.RUNNING)
        monitor.update_task("t1", TaskExecutionStatus.FAILED, error="test error")
        p = monitor.get_task_progress("t1")
        assert p.status == TaskExecutionStatus.FAILED
        assert p.error == "test error"

    def test_get_all_progress(self):
        monitor = ProgressMonitor("plan-005", "test")
        monitor.register_task("t1")
        monitor.register_task("t2")
        all_progress = monitor.get_all_progress()
        assert len(all_progress) == 2

    def test_aggregate_all_completed(self):
        monitor = ProgressMonitor("plan-006", "test")
        monitor.register_task("t1")
        monitor.register_task("t2")
        monitor.update_task("t1", TaskExecutionStatus.RUNNING)
        monitor.update_task("t1", TaskExecutionStatus.COMPLETED)
        monitor.update_task("t2", TaskExecutionStatus.RUNNING)
        monitor.update_task("t2", TaskExecutionStatus.COMPLETED)
        result = monitor.aggregate()
        assert result.total_tasks == 2
        assert result.completed_tasks == 2
        assert result.failed_tasks == 0
        assert result.success_rate == 1.0
        assert result.is_success

    def test_aggregate_partial_failure(self):
        monitor = ProgressMonitor("plan-007", "test")
        monitor.register_task("t1")
        monitor.register_task("t2")
        monitor.register_task("t3")
        monitor.update_task("t1", TaskExecutionStatus.COMPLETED)
        monitor.update_task("t2", TaskExecutionStatus.FAILED, error="e")
        result = monitor.aggregate()
        assert result.completed_tasks == 1
        assert result.failed_tasks == 1
        assert result.cancelled_tasks == 0
        assert result.success_rate == pytest.approx(1/3, abs=1e-7)
        assert not result.is_success

    def test_nonexistent_task(self):
        monitor = ProgressMonitor("plan-008", "test")
        p = monitor.get_task_progress("nonexistent")
        assert p is None

    def test_progress_callback(self):
        monitor = ProgressMonitor("plan-009", "test")
        monitor.register_task("t1")
        callback_data = []
        def on_update(task_id, progress):
            callback_data.append((task_id, progress.status))
        monitor.on_progress_update(on_update)
        monitor.update_task("t1", TaskExecutionStatus.RUNNING)
        assert len(callback_data) == 1
        assert callback_data[0][0] == "t1"
        assert callback_data[0][1] == TaskExecutionStatus.RUNNING

    def test_summary_text(self):
        monitor = ProgressMonitor("plan-010", "Test summary")
        monitor.register_task("t1")
        monitor.update_task("t1", TaskExecutionStatus.COMPLETED)
        summary = monitor.get_summary_text()
        assert "Test summary" in summary
