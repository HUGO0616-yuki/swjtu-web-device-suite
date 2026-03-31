"""任务服务。

负责任务的创建、分解和状态管理。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.database import get_session
from agenthub.models.task import AgentTask, TaskPriority, TaskStatus


class TaskService:
    """任务管理服务。"""

    async def create_task(
        self,
        session_id: str,
        description: str,
        priority: TaskPriority = TaskPriority.MEDIUM,
        parent_task_id: str | None = None,
        order_index: int = 0,
        db: AsyncSession | None = None,
    ) -> AgentTask:
        """创建新任务。"""
        task = AgentTask(
            session_id=session_id,
            description=description,
            priority=priority,
            parent_task_id=parent_task_id,
            order_index=order_index,
        )

        db = db_session or (await anext(get_session()))
        db.add(task)
        await db.commit()
        await db.refresh(task)
        return task

    async def decompose_task(
        self,
        session_id: str,
        main_description: str,
        sub_descriptions: list[str],
        db: AsyncSession | None = None,
    ) -> list[AgentTask]:
        """分解主任务为子任务列表。

        参数:
            session_id: 关联的会话 ID
            main_description: 主任务描述
            sub_descriptions: 子任务描述列表

        返回:
            创建的子任务列表
        """
        # 创建主任务
        main_task = await self.create_task(
            session_id=session_id,
            description=main_description,
            priority=TaskPriority.HIGH,
            db=db,
        )

        # 创建子任务
        sub_tasks = []
        for idx, desc in enumerate(sub_descriptions):
            task = await self.create_task(
                session_id=session_id,
                description=desc,
                parent_task_id=main_task.id,
                order_index=idx,
                db=db,
            )
            sub_tasks.append(task)

        return sub_tasks

    async def update_task_status(
        self,
        task_id: str,
        status: TaskStatus,
        result: str | None = None,
        error_message: str | None = None,
        db: AsyncSession | None = None,
    ) -> AgentTask | None:
        """更新任务状态。"""
        db = db_session or (await anext(get_session()))
        task = await db.get(AgentTask, task_id)
        if not task:
            return None

        task.status = status
        if result is not None:
            task.result = result
        if error_message is not None:
            task.error_message = error_message
        if status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
            task.finished_at = datetime.now()

        await db.commit()
        await db.refresh(task)
        return task

    async def get_tasks_by_session(
        self,
        session_id: str,
        db: AsyncSession | None = None,
    ) -> list[AgentTask]:
        """获取会话的所有任务。"""
        db = db_session or (await anext(get_session()))
        stmt = (
            select(AgentTask)
            .where(AgentTask.session_id == session_id)
            .order_by(AgentTask.order_index, AgentTask.created_at)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_sub_tasks(
        self,
        parent_task_id: str,
        db: AsyncSession | None = None,
    ) -> list[AgentTask]:
        """获取子任务列表。"""
        db = db_session or (await anext(get_session()))
        stmt = (
            select(AgentTask)
            .where(AgentTask.parent_task_id == parent_task_id)
            .order_by(AgentTask.order_index)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def cancel_pending_tasks(
        self,
        session_id: str,
        db: AsyncSession | None = None,
    ) -> int:
        """取消会话的所有待执行任务。

        返回:
            取消的任务数量
        """
        db = db_session or (await anext(get_session()))
        stmt = (
            select(AgentTask)
            .where(
                AgentTask.session_id == session_id,
                AgentTask.status == TaskStatus.PENDING,
            )
        )
        result = await db.execute(stmt)
        tasks = list(result.scalars().all())

        for task in tasks:
            task.status = TaskStatus.CANCELLED
            task.finished_at = datetime.now()

        await db.commit()
        return len(tasks)
