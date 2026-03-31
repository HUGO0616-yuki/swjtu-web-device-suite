"""Parallel dispatch service.

Creates isolated Git Worktree and launches Agent for each sub-task.
Supports concurrency limiting and resource management.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from agenthub.adapters.base import SessionConfig
from agenthub.adapters.factory import create_adapter
from agenthub.services.git_service import GitService


@dataclass(frozen=True)
class DispatchResult:
    """Result of dispatching a single sub-task."""

    task_id: str
    success: bool
    session_id: str | None = None
    worktree_path: str | None = None
    branch_name: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class DispatchBatch:
    """Result of dispatching a batch of sub-tasks."""

    results: tuple[DispatchResult, ...]
    total: int
    succeeded: int
    failed: int

    @property
    def success_rate(self) -> float:
        return self.succeeded / self.total if self.total > 0 else 0.0


@dataclass(frozen=True)
class TaskSpec:
    """Specification for a sub-task to dispatch."""

    task_id: str
    description: str
    project_path: str
    adapter_type: str = "claude_code"


class DispatchService:
    """Parallel dispatcher.

    For each sub-task:
    1. Creates an isolated Git Worktree
    2. Launches the corresponding Agent session
    3. Returns dispatch results for the orchestrator to track

    Supports concurrency limiting to avoid resource contention.
    """

    def __init__(
        self,
        max_parallel: int = 3,
        adapter_type: str = "claude_code",
        timeout_per_task: int = 600,
    ) -> None:
        self._max_parallel = max_parallel
        self._adapter_type = adapter_type
        self._timeout_per_task = timeout_per_task
        self._git_service = GitService()

    async def dispatch_batch(
        self,
        specs: list[TaskSpec],
    ) -> DispatchBatch:
        """Dispatch a batch of sub-tasks in parallel.

        Respects max_parallel concurrency limit.
        """
        semaphore = asyncio.Semaphore(self._max_parallel)

        async def _dispatch_one(spec: TaskSpec) -> DispatchResult:
            async with semaphore:
                return await self._dispatch_single(spec)

        results = await asyncio.gather(
            *[_dispatch_one(spec) for spec in specs],
            return_exceptions=True,
        )

        dispatch_results: list[DispatchResult] = []
        for r in results:
            if isinstance(r, Exception):
                dispatch_results.append(DispatchResult(
                    task_id="unknown",
                    success=False,
                    error=str(r),
                ))
            else:
                dispatch_results.append(r)

        succeeded = sum(1 for r in dispatch_results if r.success)
        failed = len(dispatch_results) - succeeded

        return DispatchBatch(
            results=tuple(dispatch_results),
            total=len(dispatch_results),
            succeeded=succeeded,
            failed=failed,
        )

    async def _dispatch_single(self, spec: TaskSpec) -> DispatchResult:
        """Dispatch a single sub-task."""
        worktree_path = None
        branch_name = None

        try:
            # 1. Create worktree
            worktree_info = await self._git_service.create_session_worktree(
                spec.project_path,
            )
            if worktree_info:
                worktree_path = worktree_info.path
                branch_name = worktree_info.branch

            # 2. Build session config
            config = SessionConfig(
                project_path=spec.project_path,
                worktree_path=worktree_path,
                branch_name=branch_name,
                prompt=spec.description,
                timeout=self._timeout_per_task,
            )

            # 3. Launch agent
            adapter = create_adapter(spec.adapter_type)
            session_info = await adapter.start_session(config)

            return DispatchResult(
                task_id=spec.task_id,
                success=True,
                session_id=session_info.session_id,
                worktree_path=worktree_path,
                branch_name=branch_name,
            )

        except Exception as exc:
            # Cleanup worktree on failure
            if worktree_path:
                try:
                    await self._git_service.remove_session_worktree(
                        spec.project_path, worktree_path,
                    )
                except Exception:
                    pass

            return DispatchResult(
                task_id=spec.task_id,
                success=False,
                error=str(exc),
            )

    async def cleanup_worktrees(
        self,
        project_path: str,
        worktree_paths: list[str],
    ) -> int:
        """Clean up worktrees after task completion.

        Returns count of successfully removed worktrees.
        """
        cleaned = 0
        for path in worktree_paths:
            try:
                removed = await self._git_service.remove_session_worktree(
                    project_path, path,
                )
                if removed:
                    cleaned += 1
            except Exception:
                pass
        return cleaned
