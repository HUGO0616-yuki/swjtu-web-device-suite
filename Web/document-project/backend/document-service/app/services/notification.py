"""
Persistent notification service.
"""
from __future__ import annotations

from datetime import datetime
import logging
from typing import List, Optional
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.notification import Notification

logger = logging.getLogger(__name__)
NOTIFICATION_LIMIT = 100


def _trim_user_notifications(db: Session, user_id: int) -> None:
    rows = db.query(Notification.id).filter(
        Notification.user_id == user_id
    ).order_by(
        Notification.created_at.desc(),
        Notification.id.desc()
    ).offset(NOTIFICATION_LIMIT).all()
    if rows:
        ids_to_delete = [row_id for row_id, in rows]
        db.query(Notification).filter(Notification.id.in_(ids_to_delete)).delete(synchronize_session=False)


def _create_notification(
    db: Session,
    *,
    user_id: int,
    notification_type: str,
    title: str,
    content: str,
    document_id: Optional[int] = None,
    action: Optional[str] = None,
    reason: Optional[str] = None,
) -> None:
    db.add(Notification(
        id=uuid4().hex,
        user_id=user_id,
        type=notification_type,
        title=title,
        content=content,
        document_id=document_id,
        action=action,
        reason=reason,
        is_read=False,
    ))


class NotificationService:
    """通知服务"""

    @staticmethod
    async def send_approval_notification(
        db: Session,
        *,
        user_id: int,
        document_id: int,
        document_title: str,
        action: str,
        reason: Optional[str] = None,
        approver_name: Optional[str] = None,
    ) -> bool:
        try:
            if action == "approve":
                title = "文档审批通过"
                content = f"您的文档「{document_title}」已审批通过。"
                if approver_name:
                    content += f" 审批人：{approver_name}"
            else:
                title = "文档审批驳回"
                content = f"您的文档「{document_title}」已被驳回。"
                if reason:
                    content += f" 驳回原因：{reason}"
                if approver_name:
                    content += f" 审批人：{approver_name}"

            _create_notification(
                db,
                user_id=user_id,
                notification_type="approval",
                title=title,
                content=content,
                document_id=document_id,
                action=action,
                reason=reason,
            )
            _trim_user_notifications(db, user_id)
            db.commit()
            logger.info("Approval notification persisted for user %s", user_id)
            return True
        except Exception as exc:
            db.rollback()
            logger.error("Failed to persist approval notification: %s", exc)
            return False

    @staticmethod
    async def send_submit_notification(
        db: Session,
        project_admin_ids: List[int],
        *,
        document_id: int,
        document_title: str,
        submitter_name: str,
    ) -> bool:
        try:
            title = "新文档待审批"
            content = f"「{submitter_name}」提交的文档「{document_title}」待您审批。"

            for admin_id in project_admin_ids:
                _create_notification(
                    db,
                    user_id=admin_id,
                    notification_type="approval_pending",
                    title=title,
                    content=content,
                    document_id=document_id,
                    action="pending",
                )
                _trim_user_notifications(db, admin_id)

            db.commit()
            logger.info("Submit notification persisted for %s admins", len(project_admin_ids))
            return True
        except Exception as exc:
            db.rollback()
            logger.error("Failed to persist submit notifications: %s", exc)
            return False


def get_user_notifications(db: Session, user_id: int, limit: int = 20) -> List[dict]:
    rows = db.query(Notification).filter(
        Notification.user_id == user_id
    ).order_by(
        Notification.created_at.desc(),
        Notification.id.desc()
    ).limit(limit).all()
    return [
        {
            "id": row.id,
            "type": row.type,
            "title": row.title,
            "content": row.content,
            "document_id": row.document_id,
            "action": row.action,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "is_read": bool(row.is_read),
        }
        for row in rows
    ]


def mark_notification_read(db: Session, user_id: int, notification_id: Optional[str] = None) -> None:
    query = db.query(Notification).filter(Notification.user_id == user_id)
    if notification_id is not None:
        query = query.filter(Notification.id == notification_id)
    query.update({"is_read": True}, synchronize_session=False)
    db.commit()


def get_unread_count(db: Session, user_id: int) -> int:
    return db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read.is_(False)
    ).count()


def clear_notifications(db: Session, user_id: Optional[int] = None) -> None:
    query = db.query(Notification)
    if user_id is not None:
        query = query.filter(Notification.user_id == user_id)
    query.delete(synchronize_session=False)
    db.commit()
