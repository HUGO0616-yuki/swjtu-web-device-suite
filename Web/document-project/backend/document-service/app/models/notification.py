"""
Persistent notification model.
"""
from sqlalchemy import Column, DateTime, Enum as SQLEnum, String, Text, Boolean, BigInteger, Integer
from sqlalchemy.sql import func

from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(32), primary_key=True, comment="通知ID")
    user_id = Column(ID_TYPE, nullable=False, index=True, comment="接收用户ID")
    type = Column(
        SQLEnum("approval", "approval_pending", "system", name="notification_type"),
        nullable=False,
        default="system",
        comment="通知类型",
    )
    title = Column(String(255), nullable=False, comment="通知标题")
    content = Column(Text, nullable=False, comment="通知内容")
    document_id = Column(ID_TYPE, nullable=True, index=True, comment="关联文档ID")
    action = Column(String(50), nullable=True, comment="动作标识")
    reason = Column(Text, nullable=True, comment="补充原因")
    is_read = Column(Boolean, nullable=False, default=False, index=True, comment="是否已读")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), index=True, comment="创建时间")

    def __repr__(self) -> str:
        return f"<Notification(id={self.id}, user_id={self.user_id}, type={self.type})>"
