"""Conductor 模式 - 多 Agent 任务编排核心。

协调器负责:
1. 接收主任务并分解为子任务
2. 分析子任务间的依赖关系
3. 为并行组创建 worktree 和 agent 会话
4. 监控进度并聚合结果
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class OrchestratorStatus(str, Enum):
    """编排状态。"""

    PLANNING = "planning"
    DISPATCHING = "dispatching"
    RUNNING = "running"
    AGGREGATING = "aggregating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class SubTaskDef:
    """子任务定义 (不可变)。"""

    id: str
    description: str
    dependencies: tuple[str, ...] = ()
    priority: int = 0
    group_index: int = 0
    estimated_scope: str = "medium"


@dataclass(frozen=True)
class ParallelGroup:
    """并行执行组。"""

    index: int
    task_ids: tuple[str, ...]
    can_start: bool = False


@dataclass(frozen=True)
class TaskExecution:
    """任务执行记录。"""

    task_id: str
    session_id: str | None = None
    worktree_path: str | None = None
    branch_name: str | None = None
    status: str = "pending"
    started_at: str | None = None
    finished_at: str | None = None
    result: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class OrchestrationPlan:
    """编排计划 (不可变)。"""

    id: str
    main_task: str
    project_path: str
    sub_tasks: tuple[SubTaskDef, ...]
    parallel_groups: tuple[ParallelGroup, ...]
    total_phases: int
    created_at: str


@dataclass
class OrchestrationState:
    """编排运行时状态 (可变，内部使用)。"""

    plan: OrchestrationPlan
    status: OrchestratorStatus = OrchestratorStatus.PLANNING
    executions: dict[str, TaskExecution] = field(default_factory=dict)
    completed_count: int = 0
    failed_count: int = 0
    current_phase: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan.id,
            "main_task": self.plan.main_task,
            "project_path": self.plan.project_path,
            "status": self.status.value,
            "total_tasks": len(self.plan.sub_tasks),
            "completed_count": self.completed_count,
            "failed_count": self.failed_count,
            "current_phase": self.current_phase,
            "total_phases": self.plan.total_phases,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "error_message": self.error_message,
            "executions": {
                tid: ex._asdict() if hasattr(ex, "_asdict") else {
                    "task_id": ex.task_id,
                    "session_id": ex.session_id,
                    "worktree_path": ex.worktree_path,
                    "branch_name": ex.branch_name,
                    "status": ex.status,
                    "result": ex.result,
                    "error": ex.error,
                }
                for tid, ex in self.executions.items()
            },
        }


class Conductor:
    """多 Agent 任务编排器。

    Ralph Loop 的核心实现:
    1. Plan: 分解任务，生成依赖图和并行组
    2. Dispatch: 为当前可执行的并行组创建 worktree + agent
    3. Monitor: 追踪每个 agent 的执行状态
    4. Aggregate: 收集结果，触发下一阶段
    """

    def __init__(
        self,
        max_parallel: int = 3,
        adapter_type: str = "claude_code",
    ) -> None:
        self._max_parallel = max_parallel
        self._adapter_type = adapter_type
        self._active_orchestrations: dict[str, OrchestrationState] = {}
        self._task_handles: dict[str, asyncio.Task] = {}

    async def plan(
        self,
        main_task: str,
        project_path: str,
        context: str = "",
    ) -> OrchestrationPlan:
        """阶段一: 规划 - 分解任务并生成执行计划。

        参数:
            main_task: 主任务描述
            project_path: 项目路径
            context: 附加上下文

        返回:
            OrchestrationPlan 编排计划
        """
        from agenthub.core.task import TaskDecomposer

        decomposer = TaskDecomposer()
        task_plan = await decomposer.decompose(main_task, context)

        # 转换为 SubTaskDef (不可变)
        sub_task_defs: list[SubTaskDef] = []
        for st in task_plan.sub_tasks:
            sub_task_defs.append(SubTaskDef(
                id=st.id,
                description=st.description,
                dependencies=tuple(st.dependencies),
                priority=0,
                group_index=0,
            ))

        # 构建依赖图并分组
        groups = self._build_execution_groups(sub_task_defs)
        total_phases = len(groups)

        plan = OrchestrationPlan(
            id=uuid.uuid4().hex[:12],
            main_task=main_task,
            project_path=project_path,
            sub_tasks=tuple(sub_task_defs),
            parallel_groups=tuple(groups),
            total_phases=total_phases,
            created_at=datetime.now().isoformat(),
        )

        return plan

    async def execute(self, plan: OrchestrationPlan) -> OrchestrationState:
        """阶段二: 执行 - 按并行组顺序执行任务。

        参数:
            plan: 编排计划

        返回:
            OrchestrationState 编排状态
        """
        state = OrchestrationState(plan=plan)
        state.started_at = datetime.now()
        state.status = OrchestratorStatus.DISPATCHING

        # 初始化执行记录
        for task_def in plan.sub_tasks:
            state.executions[task_def.id] = TaskExecution(task_id=task_def.id)

        self._active_orchestrations[plan.id] = state

        # 启动后台编排循环
        self._task_handles[plan.id] = asyncio.create_task(
            self._orchestration_loop(state),
        )

        return state

    async def cancel(self, plan_id: str) -> bool:
        """取消正在执行的编排。"""
        state = self._active_orchestrations.get(plan_id)
        if not state:
            return False

        state.status = OrchestratorStatus.CANCELLED

        # 取消后台任务
        handle = self._task_handles.get(plan_id)
        if handle and not handle.done():
            handle.cancel()
            try:
                await handle
            except asyncio.CancelledError:
                pass

        # 停止所有活跃的 agent 会话
        await self._stop_all_executions(state)

        state.finished_at = datetime.now()
        return True

    async def get_state(self, plan_id: str) -> OrchestrationState | None:
        """获取编排状态。"""
        return self._active_orchestrations.get(plan_id)

    async def list_active(self) -> list[OrchestrationState]:
        """列出所有活跃的编排。"""
        return [
            s for s in self._active_orchestrations.values()
            if s.status not in (OrchestratorStatus.COMPLETED, OrchestratorStatus.CANCELLED)
        ]

    async def cleanup(self) -> None:
        """清理所有编排资源。"""
        for plan_id in list(self._task_handles.keys()):
            await self.cancel(plan_id)

    # ── 内部方法 ──────────────────────────────

    def _build_execution_groups(
        self,
        tasks: list[SubTaskDef],
    ) -> list[ParallelGroup]:
        """基于依赖关系构建执行阶段。

        拓扑排序: 无依赖的任务在同一阶段并行执行。
        """
        if not tasks:
            return []

        task_map = {t.id: t for t in tasks}
        remaining = set(t.id for t in tasks)
        groups: list[ParallelGroup] = []
        group_index = 0

        while remaining:
            # 找到所有依赖已满足的任务
            ready = set()
            for tid in remaining:
                task = task_map[tid]
                if all(dep not in remaining for dep in task.dependencies):
                    ready.add(tid)

            if not ready:
                # 检测循环依赖 - 将剩余任务放入最后一组
                ready = set(remaining)

            groups.append(ParallelGroup(
                index=group_index,
                task_ids=tuple(ready),
                can_start=True,
            ))

            remaining -= ready
            group_index += 1

        return groups

    async def _orchestration_loop(self, state: OrchestrationState) -> None:
        """编排主循环: 逐阶段执行并行任务组。"""
        plan = state.plan

        try:
            for group in plan.parallel_groups:
                if state.status == OrchestratorStatus.CANCELLED:
                    return

                state.current_phase = group.index
                state.status = OrchestratorStatus.RUNNING

                # 并行执行当前组的所有任务
                tasks_to_run = [
                    t for t in plan.sub_tasks if t.id in group.task_ids
                ]

                # 限制并发数
                semaphore = asyncio.Semaphore(self._max_parallel)

                async def _run_with_semaphore(task_def: SubTaskDef) -> None:
                    async with semaphore:
                        if state.status == OrchestratorStatus.CANCELLED:
                            return
                        await self._execute_single_task(state, task_def)

                await asyncio.gather(
                    *[_run_with_semaphore(td) for td in tasks_to_run],
                    return_exceptions=True,
                )

                # 检查是否有失败的任务
                failed_in_group = sum(
                    1 for tid in group.task_ids
                    if state.executions[tid].status == "failed"
                )
                if failed_in_group > 0:
                    state.failed_count += failed_in_group
                    # 可以选择继续或中止
                    # 当前策略: 记录失败但继续

            # 所有阶段完成
            state.status = OrchestratorStatus.COMPLETED

        except asyncio.CancelledError:
            state.status = OrchestratorStatus.CANCELLED
        except Exception as exc:
            state.status = OrchestratorStatus.FAILED
            state.error_message = str(exc)
        finally:
            state.finished_at = datetime.now()
            self._task_handles.pop(plan.id, None)

    async def _execute_single_task(
        self,
        state: OrchestrationState,
        task_def: SubTaskDef,
    ) -> None:
        """执行单个子任务: 创建 worktree + 启动 agent。"""
        execution = state.executions[task_def.id]

        try:
            # 更新状态为 running
            state.executions[task_def.id] = TaskExecution(
                task_id=task_def.id,
                status="running",
                started_at=datetime.now().isoformat(),
            )
            state.status = OrchestratorStatus.DISPATCHING

            # 创建 worktree
            from agenthub.services.git_service import GitService

            git_service = GitService()
            worktree_info = await git_service.create_session_worktree(
                state.plan.project_path,
            )

            worktree_path = worktree_info.path if worktree_info else None
            branch = worktree_info.branch if worktree_info else None

            # 启动 agent
            from agenthub.adapters.base import SessionConfig
            from agenthub.adapters.factory import create_adapter

            adapter = create_adapter(self._adapter_type)
            config = SessionConfig(
                project_path=state.plan.project_path,
                worktree_path=worktree_path,
                branch_name=branch,
                prompt=task_def.description,
            )

            session_info = await adapter.start_session(config)

            # 记录执行信息
            state.executions[task_def.id] = TaskExecution(
                task_id=task_def.id,
                session_id=session_info.session_id,
                worktree_path=worktree_path,
                branch_name=branch,
                status="running",
                started_at=datetime.now().isoformat(),
            )

            # 等待 agent 完成 (简化: 轮询状态)
            max_wait = 600  # 10 分钟超时
            poll_interval = 5
            elapsed = 0

            while elapsed < max_wait:
                await asyncio.sleep(poll_interval)
                elapsed += poll_interval

                info = await adapter.get_session_status(session_info.session_id)
                if info and info.status != "running":
                    break

                if state.status == OrchestratorStatus.CANCELLED:
                    await adapter.stop_session(session_info.session_id)
                    return

            # 获取最终状态
            final_info = await adapter.get_session_status(session_info.session_id)
            final_status = final_info.status if final_info else "completed"

            if final_status == "stopped":
                final_status = "completed"

            # 更新执行结果
            state.executions[task_def.id] = TaskExecution(
                task_id=task_def.id,
                session_id=session_info.session_id,
                worktree_path=worktree_path,
                branch_name=branch,
                status=final_status,
                started_at=state.executions[task_def.id].started_at,
                finished_at=datetime.now().isoformat(),
                result="completed" if final_status == "completed" else None,
            )

            if final_status == "completed":
                state.completed_count += 1
            else:
                state.failed_count += 1

            # 清理 worktree
            if worktree_info:
                await git_service.remove_session_worktree(
                    state.plan.project_path, worktree_info.path,
                )

        except Exception as exc:
            state.executions[task_def.id] = TaskExecution(
                task_id=task_def.id,
                status="failed",
                error=str(exc),
                finished_at=datetime.now().isoformat(),
            )
            state.failed_count += 1

    async def _stop_all_executions(self, state: OrchestrationState) -> None:
        """停止所有活跃执行。"""
        for tid, execution in state.executions.items():
            if execution.status == "running" and execution.session_id:
                try:
                    from agenthub.adapters.factory import create_adapter
                    adapter = create_adapter(self._adapter_type)
                    await adapter.stop_session(execution.session_id)
                except Exception:
                    pass
