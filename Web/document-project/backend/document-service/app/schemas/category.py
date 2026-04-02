"""
分类相关 Schema
"""
from typing import Optional, List
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


class CategoryType(str, Enum):
    """分类类型枚举"""
    SYSTEM = "system"
    DEPARTMENT = "department"
    PERSONAL = "personal"


class DocumentCategoryCreate(BaseModel):
    """创建分类 Schema"""
    name: str = Field(..., min_length=1, max_length=100, description="分类名称")
    code: str = Field(..., min_length=1, max_length=50, description="分类代码")
    parent_id: Optional[int] = Field(None, description="父分类ID")
    category_type: CategoryType = Field(CategoryType.DEPARTMENT, description="分类类型")
    description: Optional[str] = Field(None, description="分类描述")
    icon: Optional[str] = Field(None, max_length=50, description="图标")
    color: Optional[str] = Field(None, max_length=20, description="颜色")
    sort_order: int = Field(0, description="排序")


class DocumentCategoryUpdate(BaseModel):
    """更新分类 Schema"""
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="分类名称")
    parent_id: Optional[int] = Field(None, description="父分类ID")
    description: Optional[str] = Field(None, description="分类描述")
    icon: Optional[str] = Field(None, max_length=50, description="图标")
    color: Optional[str] = Field(None, max_length=20, description="颜色")
    sort_order: Optional[int] = Field(None, description="排序")


class DocumentCategoryResponse(BaseModel):
    """分类响应 Schema"""
    id: int
    name: str
    code: str
    parent_id: Optional[int] = None
    category_type: str
    level: int = 1
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    sort_order: int = 0
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CategoryListResponse(BaseModel):
    """分类列表响应 Schema"""
    items: List[DocumentCategoryResponse]
    total: int
