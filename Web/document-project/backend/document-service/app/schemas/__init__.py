"""
文档相关Schema
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field


class DocumentCategoryCreate(BaseModel):
    """创建分类Schema"""
    name: str = Field(..., max_length=100)
    code: str = Field(..., max_length=50)
    parent_id: Optional[int] = None
    category_type: str = Field("department", pattern="^(system|department|personal)$")
    description: Optional[str] = None


class DocumentCategoryResponse(BaseModel):
    """分类响应Schema"""
    id: int
    name: str
    code: str
    parent_id: Optional[int]
    category_type: str
    level: int
    description: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentCreate(BaseModel):
    """创建文档Schema"""
    title: str = Field(..., max_length=255)
    category_id: int
    description: Optional[str] = None


class DocumentResponse(BaseModel):
    """文档响应Schema"""
    id: int
    title: str
    category_id: int
    description: Optional[str]
    file_name: str
    file_size: int
    file_type: str
    version: str
    status: str
    created_by: int
    download_count: int
    view_count: int
    created_at: datetime

    class Config:
        from_attributes = True
