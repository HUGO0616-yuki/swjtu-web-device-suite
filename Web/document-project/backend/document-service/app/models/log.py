"""
日志相关模型
"""
from sqlalchemy import Column, BigInteger, Integer, String, DateTime
from sqlalchemy.sql import func
from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class DocumentDownload(Base):
    """文档下载日志表"""
    __tablename__ = "document_downloads"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="日志ID")
    document_id = Column(ID_TYPE, nullable=False, comment="文档ID")
    user_id = Column(ID_TYPE, nullable=False, comment="用户ID")
    ip_address = Column(String(50), nullable=True, comment="IP地址")
    user_agent = Column(String(500), nullable=True, comment="用户代理")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="下载时间")

    def __repr__(self):
        return f"<DocumentDownload(id={self.id}, document_id={self.document_id}, user_id={self.user_id})>"


class DocumentView(Base):
    """文档查看日志表"""
    __tablename__ = "document_views"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="日志ID")
    document_id = Column(ID_TYPE, nullable=False, comment="文档ID")
    user_id = Column(ID_TYPE, nullable=False, comment="用户ID")
    ip_address = Column(String(50), nullable=True, comment="IP地址")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="查看时间")

    def __repr__(self):
        return f"<DocumentView(id={self.id}, document_id={self.document_id}, user_id={self.user_id})>"


class DocumentFavorite(Base):
    """文档收藏表"""
    __tablename__ = "document_favorites"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="收藏ID")
    document_id = Column(ID_TYPE, nullable=False, comment="文档ID")
    user_id = Column(ID_TYPE, nullable=False, comment="用户ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="收藏时间")

    def __repr__(self):
        return f"<DocumentFavorite(id={self.id}, document_id={self.document_id}, user_id={self.user_id})>"
