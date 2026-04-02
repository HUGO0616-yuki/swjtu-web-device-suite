"""
文档分类相关模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, DateTime, Enum as SQLEnum
from sqlalchemy.sql import func
from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class DocumentCategory(Base):
    """文档分类表"""
    __tablename__ = "document_categories"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="分类ID")
    name = Column(String(100), nullable=False, comment="分类名称")
    code = Column(String(50), nullable=False, unique=True, comment="分类代码")
    parent_id = Column(ID_TYPE, nullable=True, comment="父分类ID")
    category_type = Column(SQLEnum("system", "department", "personal", name="category_type", nullable=False, default="department", comment="分类类型"))
    level = Column(Integer, nullable=False, default=1, comment="分类级别")
    description = Column(Text, nullable=True, comment="分类描述")
    icon = Column(String(50), nullable=True, comment="图标")
    color = Column(String(20), nullable=True, comment="颜色")
    sort_order = Column(Integer, nullable=False, default=0, comment="排序")
    created_by = Column(ID_TYPE, nullable=True, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<DocumentCategory(id={self.id}, name={self.name})>"


class CategoryPermission(Base):
    """分类权限表"""
    __tablename__ = "category_permissions"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="权限ID")
    category_id = Column(ID_TYPE, nullable=False, comment="分类ID")
    permission_type = Column(SQLEnum("role", "user", name="permission_type", nullable=False, comment="权限类型"))
    target_id = Column(ID_TYPE, nullable=False, comment="目标ID（角色ID或用户ID）")
    can_view = Column(Integer, nullable=False, default=0, comment="可以查看")
    can_upload = Column(Integer, nullable=False, default=0, comment="可以上传")
    can_download = Column(Integer, nullable=False, default=0, comment="可以下载")
    created_by = Column(ID_TYPE, nullable=True, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<CategoryPermission(id={self.id}, category_id={self.category_id}, type={self.permission_type})>"


class CategoryApplication(Base):
    """分类申请表"""
    __tablename__ = "category_applications"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="申请ID")
    category_name = Column(String(100), nullable=False, comment="分类名称")
    category_code = Column(String(50), nullable=False, comment="分类代码")
    parent_id = Column(ID_TYPE, nullable=True, comment="上级分类ID")
    category_type = Column(SQLEnum("department", "personal", name="category_type"), nullable=False, comment="分类类型")
    description = Column(Text, nullable=True, comment="分类描述")
    reason = Column(Text, nullable=False, comment="申请理由")
    applicant_id = Column(ID_TYPE, nullable=False, comment="申请人ID")
    status = Column(SQLEnum("pending", "approved", "rejected", name="status"), nullable=False, default="pending", comment="状态")
    approver_id = Column(ID_TYPE, nullable=True, comment="审核人ID")
    approval_comment = Column(Text, nullable=True, comment="审核意见")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<CategoryApplication(id={self.id}, category_name={self.category_name}, status={self.status})>"
