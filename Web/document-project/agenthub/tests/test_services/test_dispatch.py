"""Dispatch service tests (Phase 2)."""
from __future__ import annotations
import pytest
from agenthub.services.dispatch import (
    DispatchService,
    TaskSpec,
    DispatchBatch,
    DispatchResult,
)

class TestTaskSpec:
    def test_creation(self):
        spec = TaskSpec(
            task_id="t1",
            description="test task",
            project_path="/test/project",
        )
        assert spec.task_id == "t1"
        assert spec.adapter_type == "claude_code"

class TestDispatchResult:
    def test_success_result(self):
        result = DispatchResult(
            task_id="t1",
            success=True,
            session_id="session-1",
            worktree_path="/tmp/worktree-1",
            branch_name="agenthub/abc123",
        )
        assert result.success
        assert result.error is None

    def test_failure_result(self):
        result = DispatchResult(
            task_id="t1",
            success=False,
            error="worktree creation failed",
        )
        assert not result.success
        assert "failed" in result.error

class TestDispatchBatch:
    def test_success_rate(self):
        batch = DispatchBatch(
            results=(
                DispatchResult(task_id="t1", success=True),
                DispatchResult(task_id="t2", success=True),
                DispatchResult(task_id="t3", success=False, error="e"),
            ),
            total=3,
            succeeded=2,
            failed=1,
        )
        assert batch.total == 3
        assert batch.succeeded == 2
        assert batch.failed == 1
        assert batch.success_rate == pytest.approx(2/3, abs=1e-7)

    def test_empty_batch(self):
        batch = DispatchBatch(
            results=(),
            total=0,
            succeeded=0,
            failed=0,
        )
        assert batch.success_rate == 0.0
