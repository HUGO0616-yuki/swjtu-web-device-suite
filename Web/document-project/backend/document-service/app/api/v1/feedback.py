"""
用户反馈API
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from app.database import get_db
from app.core.deps import get_current_user, is_super_admin
from app.models.document import Feedback
from app.core.response import success, ErrorCode, paginated

router = APIRouter()


class FeedbackCreateRequest(BaseModel):
    type: str = "question"  # question / suggestion / other
    content: str = Field(..., min_length=5, max_length=5000, description="反馈内容（5-5000 字符）")
    contact: Optional[str] = Field(None, max_length=200, description="联系方式")


class FeedbackReplyRequest(BaseModel):
    reply: str


@router.post("")
async def create_feedback(
    data: FeedbackCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """提交反馈"""
    if not data.content or len(data.content.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="反馈内容至少5个字符"
        )
    fb = Feedback(
        user_id=current_user["user_id"],
        username=current_user.get("username", ""),
        type=data.type,
        content=data.content.strip(),
        contact=data.contact,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return success({"id": fb.id, "message": "反馈已提交，感谢您的意见！"})


@router.get("")
async def list_feedback(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    fb_status: Optional[str] = Query(None, alias="status"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取反馈列表（管理员）"""
    if not is_super_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )
    query = db.query(Feedback)
    if fb_status:
        query = query.filter(Feedback.status == fb_status)
    total = query.count()
    items = query.order_by(Feedback.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginated([
        {
            "id": f.id,
            "user_id": f.user_id,
            "username": f.username,
            "type": f.type,
            "content": f.content,
            "contact": f.contact,
            "status": f.status,
            "reply": f.reply,
            "replied_by": f.replied_by,
            "replied_at": f.replied_at,
            "created_at": f.created_at,
        }
        for f in items
    ], total, page, page_size)


@router.put("/{feedback_id}")
async def reply_feedback(
    feedback_id: int,
    data: FeedbackReplyRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """管理员回复反馈"""
    if not is_super_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )
    fb = db.query(Feedback).filter(Feedback.id == feedback_id).first()
    if not fb:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="反馈不存在"
        )
    fb.reply = data.reply
    fb.replied_by = current_user["user_id"]
    fb.replied_at = datetime.utcnow()
    fb.status = "processed"
    db.commit()
    return success({"message": "回复成功", "id": fb.id})
