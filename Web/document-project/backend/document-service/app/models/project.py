"""
Project-related models.
"""
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class Project(Base):
    __tablename__ = "projects"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="项目ID")
    name = Column(String(255), nullable=False, comment="项目名称")
    description = Column(Text, nullable=True, comment="项目描述")
    storage_disk_id = Column(ID_TYPE, ForeignKey("storage_disks.id"), nullable=False, comment="主存储磁盘ID")
    status = Column(
        SQLEnum("active", "inactive", "archived", "suspended", name="project_status"),
        nullable=False,
        default="active",
        comment="项目状态",
    )
    created_by = Column(ID_TYPE, nullable=False, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    disk = relationship("StorageDisk", back_populates="projects")
    members = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan")
    templates = relationship("DocumentTemplate", back_populates="project", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="project")
    folders = relationship("Folder", back_populates="project")

    def __repr__(self):
        return f"<Project(id={self.id}, name={self.name})>"


class StorageDisk(Base):
    __tablename__ = "storage_disks"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="磁盘ID")
    name = Column(String(100), nullable=False, unique=True, comment="磁盘名称")
    mount_path = Column(String(500), nullable=False, unique=True, comment="挂载路径")
    total_space = Column(BigInteger, nullable=False, default=0, comment="总空间(字节)")
    used_space = Column(BigInteger, nullable=False, default=0, comment="已用空间(字节)")
    is_default = Column(Boolean, nullable=False, default=False, comment="是否默认备份盘")
    is_backup = Column(Boolean, nullable=False, default=False, comment="是否备份盘")
    is_active = Column(Boolean, nullable=False, default=True, comment="是否启用")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    projects = relationship("Project", back_populates="disk")
    backup_records = relationship("BackupRecord", back_populates="backup_disk")

    def __init__(self, **kwargs):
        kwargs.pop("code", None)
        legacy_status = kwargs.pop("status", None)
        if legacy_status is not None and "is_active" not in kwargs:
            kwargs["is_active"] = legacy_status == "active"
        super().__init__(**kwargs)

    def __repr__(self):
        return f"<StorageDisk(id={self.id}, name={self.name})>"

    @property
    def status(self) -> str:
        return "active" if self.is_active else "inactive"

    @status.setter
    def status(self, value: str) -> None:
        self.is_active = value == "active"

    @property
    def free_space(self) -> int:
        return max((self.total_space or 0) - (self.used_space or 0), 0)

    @property
    def usage_percentage(self) -> float:
        if not self.total_space:
            return 0.0
        return (self.used_space / self.total_space) * 100


class BackupRecord(Base):
    __tablename__ = "backup_records"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="备份ID")
    document_id = Column(ID_TYPE, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, comment="文档ID")
    backup_disk_id = Column(ID_TYPE, ForeignKey("storage_disks.id"), nullable=False, comment="备份磁盘ID")
    backup_path = Column(String(500), nullable=False, comment="备份文件路径")
    file_size = Column(BigInteger, nullable=False, default=0, comment="备份文件大小")
    checksum = Column(String(64), nullable=False, comment="校验和")
    status = Column(
        SQLEnum("pending", "completed", "verified", "failed", "corrupted", name="backup_status"),
        nullable=False,
        default="completed",
        comment="备份状态",
    )
    error_message = Column(Text, nullable=True, comment="错误信息")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    verified_at = Column(DateTime, nullable=True, comment="校验时间")

    document = relationship("Document", back_populates="backup_records")
    backup_disk = relationship("StorageDisk", back_populates="backup_records")

    def __repr__(self):
        return f"<BackupRecord(id={self.id}, document_id={self.document_id}, status={self.status})>"


class ProjectMember(Base):
    __tablename__ = "project_members"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="成员记录ID")
    project_id = Column(ID_TYPE, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, comment="项目ID")
    user_id = Column(ID_TYPE, nullable=False, comment="用户ID")
    role = Column(
        SQLEnum("member", "admin", name="project_member_role"),
        nullable=False,
        default="member",
        comment="项目内角色",
    )
    joined_at = Column(DateTime, nullable=False, server_default=func.now(), comment="加入时间")

    project = relationship("Project", back_populates="members")

    def __init__(self, **kwargs):
        if kwargs.get("role") == "project_admin":
            kwargs["role"] = "admin"
        super().__init__(**kwargs)

    def __repr__(self):
        return f"<ProjectMember(project_id={self.project_id}, user_id={self.user_id}, role={self.role})>"


class MemberRequest(Base):
    __tablename__ = "member_requests"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="申请ID")
    user_id = Column(ID_TYPE, nullable=False, comment="申请人ID")
    project_id = Column(ID_TYPE, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, comment="项目ID")
    requested_role = Column(
        SQLEnum("member", "project_admin", name="requested_role"),
        nullable=False,
        default="member",
        comment="申请角色",
    )
    status = Column(
        SQLEnum("pending", "approved", "rejected", name="member_request_status"),
        nullable=False,
        default="pending",
        comment="申请状态",
    )
    reason = Column(Text, nullable=True, comment="申请理由")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="申请时间")
    reviewed_at = Column(DateTime, nullable=True, comment="审批时间")
    reviewed_by = Column(ID_TYPE, nullable=True, comment="审批人ID")

    def __repr__(self):
        return (
            f"<MemberRequest(id={self.id}, user_id={self.user_id}, "
            f"project_id={self.project_id}, requested_role={self.requested_role}, status={self.status})>"
        )


class DocumentTemplate(Base):
    __tablename__ = "document_templates"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="模板ID")
    project_id = Column(ID_TYPE, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, comment="项目ID")
    name = Column(String(255), nullable=False, comment="模板名称")
    description = Column(Text, nullable=True, comment="模板描述")
    is_required = Column(Boolean, nullable=False, default=False, comment="是否必须提交")
    sort_order = Column(BigInteger, nullable=False, default=0, comment="排序")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    project = relationship("Project", back_populates="templates")
    fields = relationship("TemplateField", back_populates="template", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<DocumentTemplate(id={self.id}, name={self.name})>"


class TemplateField(Base):
    __tablename__ = "template_fields"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="字段ID")
    template_id = Column(ID_TYPE, ForeignKey("document_templates.id", ondelete="CASCADE"), nullable=False, comment="模板ID")
    field_name = Column(String(100), nullable=False, comment="字段名称")
    field_type = Column(
        SQLEnum("text", "textarea", "number", "date", "select", name="field_type"),
        nullable=False,
        default="text",
        comment="字段类型",
    )
    is_required = Column(Boolean, nullable=False, default=False, comment="是否必填")
    sort_order = Column(BigInteger, nullable=False, default=0, comment="排序")
    options = Column(Text, nullable=True, comment="选项(JSON)")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    template = relationship("DocumentTemplate", back_populates="fields")

    def __repr__(self):
        return f"<TemplateField(id={self.id}, field_name={self.field_name}, field_type={self.field_type})>"


class DocumentFieldValue(Base):
    __tablename__ = "document_field_values"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="记录ID")
    document_id = Column(ID_TYPE, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, comment="文档ID")
    field_id = Column(ID_TYPE, ForeignKey("template_fields.id", ondelete="CASCADE"), nullable=False, comment="字段ID")
    value = Column(Text, nullable=True, comment="字段值")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    document = relationship("Document", back_populates="field_values", overlaps="field_values")
    field = relationship("TemplateField")

    def __repr__(self):
        return f"<DocumentFieldValue(document_id={self.document_id}, field_id={self.field_id})>"
