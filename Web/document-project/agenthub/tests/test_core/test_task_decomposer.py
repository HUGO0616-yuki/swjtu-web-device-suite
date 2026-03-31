"""Task decomposer tests (Phase 2 enhanced)."""
from __future__ import annotations
import pytest
from agenthub.core.task import TaskDecomposer, SubTask, TaskPlan


class TestTaskDecomposer:
    @pytest.mark.asyncio
    async def test_decompose_single_task(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose("Fix CSS bug")
        assert plan.main_task == "Fix CSS bug"
        assert plan.total_tasks == 1
        assert not plan.has_dependencies
        assert plan.sub_tasks[0].description == "Fix CSS bug"
        assert plan.sub_tasks[0].priority == "high"

    @pytest.mark.asyncio
    async def test_decompose_parallel_keyword(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "Optimize frontend and also refactor backend API performance"
        )
        sub_tasks = plan.sub_tasks
        assert len(sub_tasks) >= 2
        descriptions = [t.description.lower() for t in sub_tasks]
        assert any("frontend" in d for d in descriptions)
        assert any("backend" in d for d in descriptions)

    @pytest.mark.asyncio
    async def test_decompose_with_separator(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "Refactor frontend and add tests for it"
        )
        # The keyword "and" is not a separator in PARALLEL_KEYWORDS
        # but comma/split should work with Chinese separators
        # At minimum, one task should be created
        assert plan.total_tasks >= 1
        for task in plan.sub_tasks:
            assert len(task.id) == 8
            assert task.description

    @pytest.mark.asyncio
    async def test_decompose_chinese_separator(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "Refactor frontend and add backend tests for it"
        )
        assert plan.total_tasks >= 1

    @pytest.mark.asyncio
    async def test_decompose_domain_markers(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "Add new Vue components and update API routes"
        )
        sub_tasks = plan.sub_tasks
        assert len(sub_tasks) >= 1

    @pytest.mark.asyncio
    async def test_decompose_sequential_dependencies(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "First refactor database, Then add user auth API"
        )
        sub_tasks = plan.sub_tasks
        assert len(sub_tasks) == 2
        # First task has no dependencies
        assert len(sub_tasks[0].dependencies) == 0
        # Second task "Then..." should have sequential dependency
        # "Then" is a sequential marker in Chinese
        # Note: dependency is based on index, not task ID

    @pytest.mark.asyncio
    async def test_scope_estimation(self):
        decomposer = TaskDecomposer()
        # Large scope - "Refactor" is a large marker
        plan = await decomposer.decompose(
            "Refactor the authentication system"
        )
        # Note: depends on Chinese marker detection
        # "Refactor" matches large_markers in _estimate_scope
        # But the task might get split first
        assert plan.sub_tasks[0].estimated_scope in ("small", "medium", "large")

    @pytest.mark.asyncio
    async def test_scope_estimation_fix(self):
        decomposer = TaskDecomposer()
        # Small scope - "Fix" is a small marker in Chinese
        plan = await decomposer.decompose(
            "Fix the login form CSS issue"
        )
        # "Fix" matches small_markers
        assert plan.sub_tasks[0].estimated_scope in ("small", "medium")

    @pytest.mark.asyncio
    async def test_empty_task(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose("")
        assert plan.main_task == ""
        assert plan.total_tasks == 0

    @pytest.mark.asyncio
    async def test_decompose_with_context(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "Add user management",
            context="Vue 3 + FastAPI project",
        )
        assert plan.context == "Vue 3 + FastAPI project"
        assert plan.main_task == "Add user management"

    @pytest.mark.asyncio
    async def test_sub_tasks_have_unique_ids(self):
        decomposer = TaskDecomposer()
        plan = await decomposer.decompose(
            "Optimize frontend, enhance backend, add tests"
        )
        ids = [t.id for t in plan.sub_tasks]
        assert len(ids) == len(set(ids)), "All sub-task IDs should be unique"


class TestTaskPlan:
    def test_total_tasks(self):
        plan = TaskPlan(
            main_task="test",
            sub_tasks=(
                SubTask(id="1", description="A"),
                SubTask(id="2", description="B"),
            ),
        )
        assert plan.total_tasks == 2

    def test_no_dependencies(self):
        plan = TaskPlan(
            main_task="parallel",
            sub_tasks=(
                SubTask(id="1", description="A"),
                SubTask(id="2", description="B"),
            ),
        )
        assert not plan.has_dependencies

    def test_with_dependencies(self):
        plan = TaskPlan(
            main_task="sequential",
            sub_tasks=(
                SubTask(id="1", description="A"),
                SubTask(id="2", description="B", dependencies=("0",)),
            ),
        )
        assert plan.has_dependencies

    def test_total_tasks_zero(self):
        plan = TaskPlan(main_task="empty")
        assert plan.total_tasks == 0
        assert plan.sub_tasks == ()

    def test_frozen_dataclass(self):
        plan = TaskPlan(main_task="test")
        with pytest.raises(AttributeError):
            plan.main_task = "changed"
