"""
文档相关Schema
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field

# 文档相关
from .document import (
    DocumentCreate,
    DocumentUpdate,
    DocumentResponse,
    DocumentListResponse,
    DocumentDetailResponse,
    DocumentStatus,
    DocumentVisibility,
)

# 分类相关
from .category import (
    DocumentCategoryCreate,
    DocumentCategoryUpdate,
    DocumentCategoryResponse,
)

# 项目相关
from .project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
    ProjectDetailResponse,
    ProjectStatus,
    ProjectMemberRole,
    DocumentTemplateCreate,
    DocumentTemplateUpdate,
    DocumentTemplateResponse,
    DocumentTemplateDetailResponse,
    DocumentTemplateListResponse,
    TemplateFieldCreate,
    TemplateFieldResponse,
    CopyTemplateRequest,
)

# 文件夹相关
from .folder import (
    FolderCreate,
    FolderUpdate,
    FolderReorderItem,
    FolderReorderRequest,
    FolderResponse,
    FolderListResponse,
    FolderTreeResponse,
    FolderStatsResponse,
    FolderBreadcrumbItem,
    FolderBreadcrumbResponse,
    FolderStatus,
)

__all__ = [
    # 文档
    "DocumentCreate",
    "DocumentUpdate",
    "DocumentResponse",
    "DocumentListResponse",
    "DocumentDetailResponse",
    "DocumentStatus",
    "DocumentVisibility",
    # 分类
    "DocumentCategoryCreate",
    "DocumentCategoryUpdate",
    "DocumentCategoryResponse",
    # 项目
    "ProjectCreate",
    "ProjectUpdate",
    "ProjectResponse",
    "ProjectListResponse",
    "ProjectDetailResponse",
    "ProjectStatus",
    "ProjectMemberRole",
    "DocumentTemplateCreate",
    "DocumentTemplateUpdate",
    "DocumentTemplateResponse",
    "DocumentTemplateDetailResponse",
    "DocumentTemplateListResponse",
    "TemplateFieldCreate",
    "TemplateFieldResponse",
    "CopyTemplateRequest",
    # 文件夹
    "FolderCreate",
    "FolderUpdate",
    "FolderReorderItem",
    "FolderReorderRequest",
    "FolderResponse",
    "FolderListResponse",
    "FolderTreeResponse",
    "FolderStatsResponse",
    "FolderBreadcrumbItem",
    "FolderBreadcrumbResponse",
    "FolderStatus",
]
