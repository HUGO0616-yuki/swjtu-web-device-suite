"""
文档相关模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, DateTime, Enum as SQLEnum, LargeBinary
from sqlalchemy.sql import func
from app.database import Base


class Document(Base):
    """文档表"""
    __tablename__ = "documents"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="文档ID")
    title = Column(String(255), nullable=False, comment="文档标题")
    category_id = Column(BigInteger, nullable=False, comment="分类ID")
    description = Column(Text, nullable=True, comment="文档描述")
    file_name = Column(String(255), nullable=False, comment="文件名")
    file_path = Column(String(500), nullable=False, comment="文件路径")
    file_size = Column(BigInteger, nullable=False, comment="文件大小（字节）")
    file_type = Column(String(50), nullable=False, comment="文件类型")
    version = Column(String(20), nullable=False, default="1.0", comment="当前版本")
    status = Column(SQLEnum("draft", "pending_approval", "published", "rejected", name="status", nullable=False, default="draft", comment="状态")
    visibility = Column(SQLEnum("private", "public", name="visibility", nullable=False, default="private", comment="可见性")
    created_by = Column(BigInteger, nullable=False, comment="创建人ID")
    approved_by = Column(BigInteger, nullable=True, comment="审批人ID")
    approved_at = Column(DateTime, nullable=True, comment="审批时间")
    download_count = Column(Integer, nullable=False, default=0, comment="下载次数")
    view_count = Column(Integer, nullable=False, default=0, comment="查看次数")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<Document(id={self.id}, title={self.title})>"


class DocumentVersion(Base):
    """文档版本表"""
    __tablename__ = "document_versions"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="版本ID")
    document_id = Column(BigInteger, nullable=False, comment="文档ID")
    version = Column(String(20), nullable=False, comment="版本号")
    file_path = Column(String(500), nullable=False, comment="文件路径")
    file_size = Column(BigInteger, nullable=False, comment="文件大小")
    change_log = Column(Text, nullable=True, comment="变更日志")
    created_by = Column(BigInteger, nullable=False, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<DocumentVersion(id={self.id}, document_id={self.document_id}, version={self.version})>"


class DocumentApproval(Base):
    """文档审批表"""
    __tablename__ = "document_approvals"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="审批ID")
    document_id = Column(BigInteger, nullable=False, comment="文档ID")
    applicant_id = Column(BigInteger, nullable=False, comment="申请人ID")
    approver_id = Column(BigInteger, nullable=True, comment="审批人ID")
    status = Column(SQLEnum("pending", "approved", "rejected", name="status", nullable=False, default="pending", comment="状态")
    comment = Column(Text, nullable=True, comment="审批意见")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<DocumentApproval(id={self.id}, document_id={self.document_id}, status={self.status})>"
