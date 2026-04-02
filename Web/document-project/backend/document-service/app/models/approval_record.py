"""
审批记录模型
"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class ApprovalRecord(Base):
    """审批记录表"""
    __tablename__ = "approval_records"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="审批记录ID")
    document_id = Column(ID_TYPE, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, comment="文档ID")
    approver_id = Column(ID_TYPE, nullable=False, comment="审批人ID")
    action = Column(
        SQLEnum("submit", "approve", "reject", "resubmit", name="approval_action"),
        nullable=False,
        comment="审批动作"
    )
    reason = Column(Text, nullable=True, comment="审批理由/驳回原因")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    # 关联关系
    document = relationship("Document", back_populates="approval_records")

    def __repr__(self):
        return f"<ApprovalRecord(id={self.id}, document_id={self.document_id}, action={self.action})>"
