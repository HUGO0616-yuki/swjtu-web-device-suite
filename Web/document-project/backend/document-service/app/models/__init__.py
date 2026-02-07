"""
Document Backend - 数据模型包
"""
from app.models.category import DocumentCategory, CategoryPermission, CategoryApplication
from app.models.document import Document, DocumentVersion, DocumentApproval
from app.models.log import DocumentDownload, DocumentView, DocumentFavorite

__all__ = [
    "DocumentCategory",
    "CategoryPermission",
    "CategoryApplication",
    "Document",
    "DocumentVersion",
    "DocumentApproval",
    "DocumentDownload",
    "DocumentView",
    "DocumentFavorite",
]
