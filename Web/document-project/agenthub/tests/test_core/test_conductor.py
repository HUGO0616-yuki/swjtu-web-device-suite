"""Conductor and orchestration tests (Phase 2)."""

from __future__ import annotations

import pytest

from agenthub.core.conductor import (
    Conductor,
    OrchestratorStatus,
    OrchestrationPlan,
    SubTaskDef,
    ParallelGroup,
)


class TestBuildExecutionGroups:
    """Test building execution groups from sub-tasks."""

    def test_single_task_no_deps(self):
        conductor = Conductor()
        tasks = [SubTaskDef(id="t1", description="standalone")]
        groups = conductor._build_execution_groups(tasks)
        assert len(groups) == 1
        assert "t1" in groups[0].task_ids

    def test_two_parallel_tasks(self):
        conductor = Conductor()
        tasks = [
            SubTaskDef(id="t1", description="A"),
            SubTaskDef(id="t2", description="B"),
        ]
        groups = conductor._build_execution_groups(tasks)
        assert len(groups) == 1
        assert set(groups[0].task_ids) == {"t1", "t2"}

    def test_linear_chain(self):
        conductor = Conductor()
        tasks = [
            SubTaskDef(id="t1", description="first"),
            SubTaskDef(id="t2", description="second", dependencies=("t1",)),
            SubTaskDef(id="t3", description="third", dependencies=("t2",)),
        ]
        groups = conductor._build_execution_groups(tasks)
        assert len(groups) == 3
        assert groups[0].task_ids == ("t1",)
        assert groups[1].task_ids == ("t2",)
        assert groups[2].task_ids == ("t3",)

    def test_diamond_dependency(self):
        conductor = Conductor()
        tasks = [
            SubTaskDef(id="t1", description="root"),
            SubTaskDef(id="t2", description="left", dependencies=("t1",)),
            SubTaskDef(id="t3", description="right", dependencies=("t1",)),
            SubTaskDef(id="t4", description="merge", dependencies=("t2", "t3")),
        ]
        groups = conductor._build_execution_groups(tasks)
        assert len(groups) == 3
        assert groups[0].task_ids == ("t1",)
        assert set(groups[1].task_ids) == {"t2", "t3"}
        assert groups[2].task_ids == ("t4",)

    def test_empty_tasks(self):
        conductor = Conductor()
        groups = conductor._build_execution_groups([])
        assert len(groups) == 0


class TestConductor:
    """Conductor integration tests."""

    @pytest.mark.asyncio
    async def test_plan_creates_orchestration_plan(self):
        conductor = Conductor()
        plan = await conductor.plan(
            main_task="Refactor frontend and backend",
            project_path="/test/project",
        )
        assert plan.main_task == "Refactor frontend and backend"
        assert plan.project_path == "/test/project"
        assert len(plan.sub_tasks) >= 1
        assert plan.total_phases >= 1

    @pytest.mark.asyncio
    async def test_list_active_empty(self):
        conductor = Conductor()
        active = await conductor.list_active()
        assert active == []

    @pytest.mark.asyncio
    async def test_get_state_nonexistent(self):
        conductor = Conductor()
        state = await conductor.get_state("nonexistent")
        assert state is None

    @pytest.mark.asyncio
    async def test_cleanup(self):
        conductor = Conductor()
        await conductor.cleanup()

    def test_orchestration_state_to_dict(self):
        plan = OrchestrationPlan(
            id="test-dict",
            main_task="test",
            project_path="/test",
            sub_tasks=(SubTaskDef(id="t1", description="A"),),
            parallel_groups=(ParallelGroup(index=0, task_ids=("t1",)),),
            total_phases=1,
            created_at="2024-01-01T00:00:00",
        )
        from agenthub.core.conductor import OrchestrationState
        state = OrchestrationState(plan=plan)
        d = state.to_dict()
        assert d["plan_id"] == "test-dict"
        assert d["total_tasks"] == 1
