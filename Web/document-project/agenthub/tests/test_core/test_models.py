"""数据模型测试。"""

from __future__ import annotations

from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import select

from agenthub.models import (
    AgentTask,
    Project,
    Session,
    SessionStatus,
    TaskPriority,
    TaskStatus,
)


class TestSessionModel:
    """Session 模型测试。"""

    @pytest.mark.asyncio
    async def test_create_session(self, db_session):
        session = Session(
            project_path="/test/project",
            adapter_type="claude_code",
            status=SessionStatus.RUNNING,
            pid=12345,
        )
        db_session.add(session)
        await db_session.commit()

        result = await db_session.get(Session, session.id)
        assert result is not None
        assert result.project_path == "/test/project"
        assert result.adapter_type == "claude_code"
        assert result.status == SessionStatus.RUNNING
        assert result.pid == 12345

    @pytest.mark.asyncio
    async def test_session_to_dict(self, db_session):
        session = Session(
            project_path="/test/project",
            adapter_type="claude_code",
            status=SessionStatus.CREATING,
        )
        db_session.add(session)
        await db_session.commit()

        result = await db_session.get(Session, session.id)
        d = result.to_dict()
        assert d["project_path"] == "/test/project"
        assert d["status"] == "creating"
        assert d["adapter_type"] == "claude_code"
        assert "id" in d
        assert "created_at" in d

    @pytest.mark.asyncio
    async def test_session_status_transition(self, db_session):
        session = Session(
            project_path="/test",
            adapter_type="claude_code",
            status=SessionStatus.CREATING,
        )
        db_session.add(session)
        await db_session.commit()

        session.status = SessionStatus.RUNNING
        await db_session.commit()

        result = await db_session.get(Session, session.id)
        assert result.status == SessionStatus.RUNNING

    @pytest.mark.asyncio
    async def test_list_sessions(self, db_session):
        for i in range(3):
            db_session.add(Session(
                project_path=f"/test/{i}",
                adapter_type="claude_code",
                status=SessionStatus.RUNNING,
            ))
        await db_session.commit()

        stmt = select(Session)
        result = await db_session.execute(stmt)
        sessions = list(result.scalars().all())
        assert len(sessions) == 3


class TestAgentTaskModel:
    """AgentTask 模型测试。"""

    @pytest.mark.asyncio
    async def test_create_task(self, db_session):
        session = Session(
            project_path="/test",
            adapter_type="claude_code",
            status=SessionStatus.RUNNING,
        )
        db_session.add(session)
        await db_session.commit()

        task = AgentTask(
            session_id=session.id,
            description="测试任务",
            status=TaskStatus.PENDING,
            priority=TaskPriority.HIGH,
        )
        db_session.add(task)
        await db_session.commit()

        result = await db_session.get(AgentTask, task.id)
        assert result is not None
        assert result.description == "测试任务"
        assert result.status == TaskStatus.PENDING
        assert result.priority == TaskPriority.HIGH

    @pytest.mark.asyncio
    async def test_task_to_dict(self, db_session):
        session = Session(
            project_path="/test",
            adapter_type="claude_code",
            status=SessionStatus.RUNNING,
        )
        db_session.add(session)
        await db_session.commit()

        task = AgentTask(
            session_id=session.id,
            description="字典测试",
            status=TaskStatus.RUNNING,
        )
        db_session.add(task)
        await db_session.commit()

        result = await db_session.get(AgentTask, task.id)
        d = result.to_dict()
        assert d["description"] == "字典测试"
        assert d["status"] == "running"
        assert d["session_id"] == session.id

    @pytest.mark.asyncio
    async def test_sub_tasks(self, db_session):
        session = Session(
            project_path="/test",
            adapter_type="claude_code",
            status=SessionStatus.RUNNING,
        )
        db_session.add(session)
        await db_session.commit()

        parent = AgentTask(
            session_id=session.id,
            description="主任务",
            status=TaskStatus.RUNNING,
        )
        db_session.add(parent)
        await db_session.commit()

        for i in range(3):
            db_session.add(AgentTask(
                session_id=session.id,
                description=f"子任务 {i}",
                parent_task_id=parent.id,
                order_index=i,
                status=TaskStatus.PENDING,
            ))
        await db_session.commit()

        stmt = select(AgentTask).where(AgentTask.parent_task_id == parent.id)
        result = await db_session.execute(stmt)
        sub_tasks = list(result.scalars().all())
        assert len(sub_tasks) == 3


class TestProjectModel:
    """Project 模型测试。"""

    @pytest.mark.asyncio
    async def test_create_project(self, db_session):
        project = Project(
            name="测试项目",
            path="/test/project",
            description="项目描述",
            default_adapter="claude_code",
        )
        db_session.add(project)
        await db_session.commit()

        result = await db_session.get(Project, project.id)
        assert result is not None
        assert result.name == "测试项目"
        assert result.path == "/test/project"

    @pytest.mark.asyncio
    async def test_project_to_dict(self, db_session):
        project = Project(
            name="字典测试项目",
            path="/test/dict",
        )
        db_session.add(project)
        await db_session.commit()

        result = await db_session.get(Project, project.id)
        d = result.to_dict()
        assert d["name"] == "字典测试项目"
        assert d["path"] == "/test/dict"
