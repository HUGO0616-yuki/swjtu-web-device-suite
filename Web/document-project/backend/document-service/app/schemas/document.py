"""
文档相关 Schema
"""
from typing import Optional, List
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


class DocumentStatus(str, Enum):
    """文档状态枚举"""
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class DocumentVisibility(str, Enum):
    """文档可见性枚举"""
    PRIVATE = "private"
    PUBLIC = "public"


class DocumentCreate(BaseModel):
    """创建文档 Schema"""
    title: str = Field(..., min_length=1, max_length=255, description="文档标题")
    project_id: Optional[int] = Field(None, description="项目ID")
    folder_id: Optional[int] = Field(None, description="文件夹ID")
    template_id: Optional[int] = Field(None, description="模板ID")
    category_id: Optional[int] = Field(None, description="分类ID")
    description: Optional[str] = Field(None, description="文档描述")
    visibility: DocumentVisibility = Field(DocumentVisibility.PRIVATE, description="可见性")
    cloud_url: Optional[str] = Field(None, max_length=500, description="云盘链接")


class DocumentUpdate(BaseModel):
    """更新文档 Schema"""
    title: Optional[str] = Field(None, max_length=255, description="文档标题")
    description: Optional[str] = Field(None, description="文档描述")
    category_id: Optional[int] = Field(None, description="分类ID")
    project_id: Optional[int] = Field(None, description="项目ID")
    cloud_url: Optional[str] = Field(None, max_length=500, description="云盘链接")


class DocumentResponse(BaseModel):
    """文档响应 Schema"""
    id: int
    title: str
    project_id: Optional[int] = None
    folder_id: Optional[int] = None
    template_id: Optional[int] = None
    category_id: Optional[int] = None
    description: Optional[str] = None
    file_name: str
    file_path: str
    file_size: int
    file_type: str
    version: str
    status: str
    visibility: str
    cloud_url: Optional[str] = None
    created_by: int
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    is_backed_up: bool = False
    backed_up_at: Optional[datetime] = None
    backup_disk_id: Optional[int] = None
    backup_disk_name: Optional[str] = None
    download_count: int = 0
    view_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FieldValuesResponse(BaseModel):
    """模板字段值响应"""
    field_id: int
    field_name: str = ""
    field_type: str = ""
    value: str


class DocumentListResponse(BaseModel):
    """文档列表响应 Schema"""
    items: List[DocumentResponse]
    total: int
    page: int
    page_size: int


class DocumentDetailResponse(BaseModel):
    """文档详情响应 Schema"""
    id: int
    title: str
    project_id: Optional[int] = None
    folder_id: Optional[int] = None
    template_id: Optional[int] = None
    category_id: Optional[int] = None
    description: Optional[str] = None
    file_name: str
    file_path: str
    file_size: int
    file_type: str
    version: str
    status: str
    visibility: str
    cloud_url: Optional[str] = None
    created_by: int
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    is_backed_up: bool = False
    backed_up_at: Optional[datetime] = None
    backup_disk_id: Optional[int] = None
    backup_disk_name: Optional[str] = None
    download_count: int = 0
    view_count: int = 0
    created_at: datetime
    updated_at: datetime
    field_values: List[FieldValuesResponse] = []

    model_config = ConfigDict(from_attributes=True)
