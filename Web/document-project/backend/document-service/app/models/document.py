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
    file_type = Column(String(255), nullable=False, comment="文件类型")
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
    cloud_url = Column(String(500), nullable=True, comment="云盘链接")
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


class DocumentTag(Base):
    __tablename__ = "document_tags"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True, comment="标签名")
    color = Column(String(7), nullable=True, default="#409EFF", comment="标签颜色")
    created_by = Column(ID_TYPE, nullable=False, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    def __repr__(self):
        return f"<DocumentTag(id={self.id}, name={self.name})>"


class DocumentTagLink(Base):
    __tablename__ = "document_tag_links"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True)
    document_id = Column(ID_TYPE, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    tag_id = Column(ID_TYPE, ForeignKey("document_tags.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    def __repr__(self):
        return f"<DocumentTagLink(doc={self.document_id}, tag={self.tag_id})>"


class Feedback(Base):
    __tablename__ = "feedbacks"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id = Column(ID_TYPE, nullable=False, comment="提交用户ID")
    username = Column(String(50), nullable=True, comment="用户名(冗余)")
    type = Column(String(20), nullable=False, default="question", comment="类型: question/suggestion/other")
    content = Column(Text, nullable=False, comment="反馈内容")
    contact = Column(String(100), nullable=True, comment="联系方式")
    status = Column(String(20), nullable=False, default="pending", comment="状态: pending/processed")
    reply = Column(Text, nullable=True, comment="管理员回复")
    replied_by = Column(ID_TYPE, nullable=True, comment="回复人ID")
    replied_at = Column(DateTime, nullable=True, comment="回复时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    def __repr__(self):
        return f"<Feedback(id={self.id}, type={self.type}, status={self.status})>"


class BackupSchedule(Base):
    __tablename__ = "backup_schedules"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="计划名称")
    frequency = Column(String(20), nullable=False, default="daily", comment="频率: daily/weekly/monthly")
    backup_disk_id = Column(ID_TYPE, ForeignKey("storage_disks.id"), nullable=False, comment="目标备份盘")
    project_id = Column(ID_TYPE, nullable=True, comment="限定项目(空=全部)")
    is_active = Column(Boolean, nullable=False, default=True, comment="是否启用")
    last_run_at = Column(DateTime, nullable=True, comment="上次执行时间")
    created_by = Column(ID_TYPE, nullable=False, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<BackupSchedule(id={self.id}, name={self.name}, freq={self.frequency})>"
