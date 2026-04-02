"""
通知中心 API
"""
from typing import Optional

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel

from app.core.deps import get_current_user
from app.core.response import success
from app.database import get_db
from app.services.notification import (
    get_unread_count,
    get_user_notifications,
    mark_notification_read,
)

router = APIRouter()


class NotificationReadRequest(BaseModel):
    notification_id: Optional[str] = None


@router.get("")
async def list_notifications(
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db),
):
    user_id = current_user["user_id"]
    items = get_user_notifications(db, user_id, limit=limit)
    return success({
        "items": items,
        "total": len(items),
        "unread_count": get_unread_count(db, user_id)
    })


@router.get("/unread-count")
async def unread_notifications_count(
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db),
):
    user_id = current_user["user_id"]
    return success({
        "unread_count": get_unread_count(db, user_id)
    })


@router.post("/read")
async def read_notifications(
    payload: NotificationReadRequest | None = Body(default=None),
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db),
):
    user_id = current_user["user_id"]
    mark_notification_read(db, user_id, payload.notification_id if payload else None)
    return success({
        "message": "通知已标记为已读",
        "unread_count": get_unread_count(db, user_id)
    })
