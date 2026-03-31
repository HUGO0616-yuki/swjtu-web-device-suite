"""会话管理 API 路由。"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.api.deps import get_db
from agenthub.models.session import Session, SessionStatus


router = APIRouter()


class CreateSessionRequest(BaseModel):
    """创建会话请求。"""

    project_path: str
    adapter_type: str = "claude_code"
    prompt: Optional[str] = None
    use_worktree: bool = True


class SessionResponse(BaseModel):
    """会话响应。"""

    id: str
    project_path: str
    worktree_path: Optional[str] = None
    branch_name: Optional[str] = None
    adapter_type: str
    status: str
    pid: Optional[int] = None
    prompt: Optional[str] = None
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class SessionListResponse(BaseModel):
    """会话列表响应。"""

    success: bool = True
    data: list[SessionResponse]
    total: int


@router.post("/", response_model=SessionResponse)
async def create_session(
    request: CreateSessionRequest,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """创建新的 Agent 会话。"""
    from agenthub.services.session_service import SessionService

    service = SessionService()
    session = await service.create_session(
        project_path=request.project_path,
        adapter_type=request.adapter_type,
        prompt=request.prompt,
        use_worktree=request.use_worktree,
        db_session=db,
    )

    return SessionResponse(**session.to_dict())


@router.get("/", response_model=SessionListResponse)
async def list_sessions(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> SessionListResponse:
    """列出所有会话。"""
    from sqlalchemy import select

    stmt = select(Session).order_by(Session.created_at.desc())
    if status:
        try:
            session_status = SessionStatus(status)
            stmt = stmt.where(Session.status == session_status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {status}")

    result = await db.execute(stmt)
    sessions = list(result.scalars().all())

    return SessionListResponse(
        data=[SessionResponse(**s.to_dict()) for s in sessions],
        total=len(sessions),
    )


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """获取会话详情。"""
    session = await db.get(Session, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    return SessionResponse(**session.to_dict())


@router.post("/{session_id}/stop", response_model=SessionResponse)
async def stop_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """停止会话。"""
    session = await db.get(Session, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    from agenthub.services.session_service import SessionService
    service = SessionService()
    updated = await service.stop_session(session_id, db_session=db)

    if not updated:
        raise HTTPException(status_code=500, detail="停止会话失败")

    return SessionResponse(**updated.to_dict())


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """删除会话。"""
    from agenthub.services.session_service import SessionService

    service = SessionService()
    deleted = await service.delete_session(session_id, db_session=db)

    if not deleted:
        raise HTTPException(status_code=404, detail="会话不存在")

    return {"success": True, "message": "会话已删除"}
