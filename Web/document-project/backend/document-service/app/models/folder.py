"""
文件夹模型
"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, Enum as SQLEnum, ForeignKey, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class Folder(Base):
    """文件夹表"""
    __tablename__ = "folders"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="文件夹ID")
    project_id = Column(ID_TYPE, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, comment="项目ID")
    parent_id = Column(ID_TYPE, ForeignKey("folders.id", ondelete="CASCADE"), nullable=True, comment="父文件夹ID")
    name = Column(String(255), nullable=False, comment="文件夹名称")
    path_key = Column(String(500), nullable=False, comment="物理路径片段")
    target_count = Column(Integer, nullable=False, default=0, comment="目标文件数")
    cap_count = Column(Integer, nullable=False, default=100, comment="最大文件容量")
    current_total_count = Column(Integer, nullable=False, default=0, comment="当前文件总数")
    current_approved_count = Column(Integer, nullable=False, default=0, comment="当前已审批文件数")
    status = Column(
        SQLEnum("active", "archived", name="folder_status"),
        nullable=False,
        default="active",
        comment="文件夹状态"
    )
    sort_order = Column(Integer, nullable=False, default=0, comment="排序")
    created_by = Column(ID_TYPE, nullable=False, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关联关系
    project = relationship("Project", back_populates="folders")
    parent = relationship("Folder", remote_side=[id], back_populates="subfolders", foreign_keys=[parent_id])
    subfolders = relationship("Folder", back_populates="parent", foreign_keys=[parent_id])
    documents = relationship("Document", back_populates="folder")

    def __repr__(self):
        return f"<Folder(id={self.id}, name={self.name}, project_id={self.project_id})>"

    @property
    def full_path(self) -> str:
        """获取完整路径键（包含父级路径）"""
        if self.parent:
            return f"{self.parent.full_path}/{self.path_key}"
        return self.path_key

    @property
    def progress_percentage(self) -> float:
        """进度百分比"""
        if self.target_count == 0:
            return 0.0
        return (self.current_approved_count / self.target_count) * 100

    @property
    def capacity_percentage(self) -> float:
        """容量使用百分比"""
        if self.cap_count == 0:
            return 0.0
        return (self.current_total_count / self.cap_count) * 100

    @property
    def is_at_capacity(self) -> bool:
        """是否已达容量上限"""
        return self.current_total_count >= self.cap_count

    def can_upload(self) -> bool:
        """检查是否可以上传文件"""
        return self.status == "active" and not self.is_at_capacity
