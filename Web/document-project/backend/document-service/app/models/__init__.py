"""
Document Backend - 数据模型包
"""
from app.models.category import DocumentCategory, CategoryPermission, CategoryApplication
from app.models.document import Document, DocumentVersion, DocumentTag, DocumentTagLink, Feedback, BackupSchedule
from app.models.log import DocumentDownload, DocumentView, DocumentFavorite
from app.models.operation_log import OperationLog
from app.models.project import (
    Project,
    StorageDisk,
    BackupRecord,
    ProjectMember,
    MemberRequest,
    DocumentTemplate,
    TemplateField,
    DocumentFieldValue
)
from app.models.folder import Folder
from app.models.approval_record import ApprovalRecord
from app.models.notification import Notification

__all__ = [
    # 分类相关
    "DocumentCategory",
    "CategoryPermission",
    "CategoryApplication",
    # 文档相关
    "Document",
    "DocumentVersion",
    "DocumentTag",
    "DocumentTagLink",
    "Feedback",
    "BackupSchedule",
    # 日志相关
    "DocumentDownload",
    "DocumentView",
    "DocumentFavorite",
    "OperationLog",
    # 项目相关
    "Project",
    "StorageDisk",
    "BackupRecord",
    "BackupDisk",
    "DocumentBackup",
    "ProjectMember",
    "MemberRequest",
    "DocumentTemplate",
    "TemplateField",
    "DocumentFieldValue",
    # 文件夹相关
    "Folder",
    # 审批记录相关
    "ApprovalRecord",
    # 通知相关
    "Notification",
]

BackupDisk = StorageDisk
DocumentBackup = BackupRecord
