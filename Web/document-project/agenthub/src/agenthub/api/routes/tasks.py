"""任务管理 API 路由。"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.api.deps import get_db
from agenthub.models.task import AgentTask, TaskStatus


router = APIRouter()


class CreateTaskRequest(BaseModel):
    """创建任务请求。"""

    session_id: str
    description: str
    priority: str = "medium"
    parent_task_id: Optional[str] = None


class TaskResponse(BaseModel):
    """任务响应。"""

    id: str
    session_id: str
    parent_task_id: Optional[str] = None
    description: str
    status: str
    priority: str
    result: Optional[str] = None
    error_message: Optional[str] = None
    order_index: int
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class DecomposeRequest(BaseModel):
    """任务分解请求。"""

    session_id: str
    main_description: str
    sub_descriptions: list[str]


@router.post("/", response_model=TaskResponse)
async def create_task(
    request: CreateTaskRequest,
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    """创建新任务。"""
    from agenthub.services.task_service import TaskService
    from agenthub.models.task import TaskPriority

    service = TaskService()
    task = await service.create_task(
        session_id=request.session_id,
        description=request.description,
        priority=TaskPriority(request.priority),
        parent_task_id=request.parent_task_id,
        db=db,
    )
    return TaskResponse(**task.to_dict())


@router.get("/session/{session_id}", response_model=list[TaskResponse])
async def get_session_tasks(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[TaskResponse]:
    """获取会话的所有任务。"""
    stmt = (
        select(AgentTask)
        .where(AgentTask.session_id == session_id)
        .order_by(AgentTask.order_index, AgentTask.created_at)
    )
    result = await db.execute(stmt)
    tasks = list(result.scalars().all())
    return [TaskResponse(**t.to_dict()) for t in tasks]


@router.post("/decompose", response_model=list[TaskResponse])
async def decompose_task(
    request: DecomposeRequest,
    db: AsyncSession = Depends(get_db),
) -> list[TaskResponse]:
    """分解主任务为子任务。"""
    from agenthub.services.task_service import TaskService

    service = TaskService()
    sub_tasks = await service.decompose_task(
        session_id=request.session_id,
        main_description=request.main_description,
        sub_descriptions=request.sub_descriptions,
        db=db,
    )
    return [TaskResponse(**t.to_dict()) for t in sub_tasks]


@router.post("/{task_id}/status", response_model=TaskResponse)
async def update_task_status(
    task_id: str,
    status: str,
    result: Optional[str] = None,
    error_message: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    """更新任务状态。"""
    from agenthub.services.task_service import TaskService

    service = TaskService()
    try:
        task_status = TaskStatus(status)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"无效的状态: {status}")

    task = await service.update_task_status(
        task_id=task_id,
        status=task_status,
        result=result,
        error_message=error_message,
        db=db,
    )

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    return TaskResponse(**task.to_dict())
