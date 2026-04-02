"""
Document-related models.
"""
from sqlalchemy import BigInteger, Boolean, Column, DateTime, Enum as SQLEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class Document(Base):
    __tablename__ = "documents"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="文档ID")
    title = Column(String(255), nullable=False, comment="文档标题")
    project_id = Column(ID_TYPE, ForeignKey("projects.id"), nullable=True, comment="项目ID")
    folder_id = Column(ID_TYPE, ForeignKey("folders.id", ondelete="SET NULL"), nullable=True, comment="文件夹ID")
    template_id = Column(ID_TYPE, ForeignKey("document_templates.id"), nullable=True, comment="模板ID")
    category_id = Column(ID_TYPE, nullable=True, comment="分类ID")
    description = Column(Text, nullable=True, comment="文档描述")
    file_name = Column(String(255), nullable=False, comment="文件名")
    file_path = Column(String(500), nullable=False, comment="文件路径")
    file_size = Column(BigInteger, nullable=False, comment="文件大小")
    file_type = Column(String(50), nullable=False, comment="文件类型")
    version = Column(String(20), nullable=False, default="1.0", comment="当前版本")
    status = Column(
        SQLEnum("draft", "pending_approval", "approved", "rejected", name="document_status"),
        nullable=False,
        default="pending_approval",
        comment="状态",
    )
    visibility = Column(
        SQLEnum("private", "public", name="visibility"),
        nullable=False,
        default="private",
        comment="可见性",
    )
    created_by = Column(ID_TYPE, nullable=False, comment="创建人ID")
    approved_by = Column(ID_TYPE, nullable=True, comment="最后审批人ID")
    approved_at = Column(DateTime, nullable=True, comment="最后审批时间")
    is_backed_up = Column(Boolean, nullable=False, default=False, comment="是否已备份")
    backed_up_at = Column(DateTime, nullable=True, comment="备份时间")
    backup_disk_id = Column(ID_TYPE, ForeignKey("storage_disks.id"), nullable=True, comment="备份磁盘ID")
    download_count = Column(Integer, nullable=False, default=0, comment="下载次数")
    view_count = Column(Integer, nullable=False, default=0, comment="查看次数")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    project = relationship("Project", back_populates="documents")
    folder = relationship("Folder", back_populates="documents")
    template = relationship("DocumentTemplate")
    field_values = relationship(
        "DocumentFieldValue",
        back_populates="document",
        cascade="all, delete-orphan",
        overlaps="field_values",
    )
    approval_records = relationship("ApprovalRecord", back_populates="document", cascade="all, delete-orphan")
    backup_records = relationship("BackupRecord", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Document(id={self.id}, title={self.title}, status={self.status})>"


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="版本ID")
    document_id = Column(ID_TYPE, nullable=False, comment="文档ID")
    version = Column(String(20), nullable=False, comment="版本号")
    file_path = Column(String(500), nullable=False, comment="文件路径")
    file_size = Column(BigInteger, nullable=False, comment="文件大小")
    change_log = Column(Text, nullable=True, comment="变更日志")
    created_by = Column(ID_TYPE, nullable=False, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<DocumentVersion(id={self.id}, document_id={self.document_id}, version={self.version})>"
