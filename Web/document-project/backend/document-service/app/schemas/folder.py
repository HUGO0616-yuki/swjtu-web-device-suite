"""
文件夹相关 Schema
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from enum import Enum


class FolderStatus(str, Enum):
    """文件夹状态枚举"""
    ACTIVE = "active"
    ARCHIVED = "archived"


# =====================================================
# 文件夹 Schemas
# =====================================================

class FolderCreate(BaseModel):
    """创建文件夹 Schema"""
    parent_id: Optional[int] = Field(None, description="父文件夹ID，None表示根文件夹")
    name: str = Field(..., min_length=1, max_length=255, description="文件夹名称")
    target_count: int = Field(0, ge=0, description="目标文件数")
    cap_count: int = Field(100, gt=0, description="最大文件容量（默认 100）")
    sort_order: int = Field(0, ge=0, description="排序")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "parent_id": None,
                "name": "设计文档",
                "target_count": 10,
                "cap_count": 20,
                "sort_order": 0,
            }
        }
    )


class FolderUpdate(BaseModel):
    """更新文件夹 Schema"""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="文件夹名称")
    parent_id: Optional[int] = Field(None, description="父文件夹ID，None表示根文件夹")
    target_count: Optional[int] = Field(None, ge=0, description="目标文件数")
    cap_count: Optional[int] = Field(None, gt=0, description="最大文件容量")
    status: Optional[FolderStatus] = Field(None, description="文件夹状态")
    sort_order: Optional[int] = Field(None, ge=0, description="排序")


class FolderResponse(BaseModel):
    """文件夹响应 Schema"""
    id: int
    project_id: int
    parent_id: Optional[int]
    name: str
    path_key: str
    target_count: int
    cap_count: int
    current_total_count: int = 0
    current_approved_count: int = 0
    status: str
    sort_order: int
    created_by: int
    created_at: datetime
    updated_at: datetime

    # 计算属性
    progress_percentage: float = 0.0
    capacity_percentage: float = 0.0
    is_at_capacity: bool = False

    # 子文件夹（用于树形结构）
    children: Optional[List["FolderResponse"]] = None

    model_config = ConfigDict(from_attributes=True)

    @staticmethod
    def from_orm(folder, include_children: bool = False):
        """从 ORM 模型创建响应对象"""
        data = {
            "id": folder.id,
            "project_id": folder.project_id,
            "parent_id": folder.parent_id,
            "name": folder.name,
            "path_key": folder.path_key,
            "target_count": folder.target_count,
            "cap_count": folder.cap_count,
            "current_total_count": folder.current_total_count,
            "current_approved_count": folder.current_approved_count,
            "status": folder.status,
            "sort_order": folder.sort_order,
            "created_by": folder.created_by,
            "created_at": folder.created_at,
            "updated_at": folder.updated_at,
        }

        # 计算进度百分比
        if folder.target_count > 0:
            data["progress_percentage"] = round(
                folder.current_approved_count / folder.target_count * 100, 2
            )
        else:
            data["progress_percentage"] = 0.0

        # 计算容量百分比
        if folder.cap_count > 0:
            data["capacity_percentage"] = round(
                folder.current_total_count / folder.cap_count * 100, 2
            )
            data["is_at_capacity"] = folder.current_total_count >= folder.cap_count
        else:
            data["capacity_percentage"] = 0.0
            data["is_at_capacity"] = False

        return FolderResponse(**data)


class FolderReorderItem(BaseModel):
    """文件夹排序/移动项"""
    id: int = Field(..., description="文件夹ID")
    parent_id: Optional[int] = Field(None, description="目标父文件夹ID，None表示根目录")
    sort_order: int = Field(..., ge=0, description="新的排序值")


class FolderReorderRequest(BaseModel):
    """批量排序/移动请求"""
    items: List[FolderReorderItem] = Field(..., min_length=1, description="需要更新的文件夹列表")


class FolderTreeResponse(BaseModel):
    """文件夹树响应 Schema"""
    folders: List[FolderResponse]
    total_folders: int
    max_depth: int


class FolderListResponse(BaseModel):
    """文件夹列表响应 Schema（扁平列表）"""
    items: List[FolderResponse]
    total: int


class FolderStatsResponse(BaseModel):
    """文件夹统计响应 Schema"""
    folder_id: int
    folder_name: str
    folder_path: str
    target_count: int
    cap_count: int
    current_total_count: int
    current_approved_count: int
    pending_count: int = 0
    rejected_count: int = 0
    progress_percentage: float = 0.0
    capacity_percentage: float = 0.0
    is_at_capacity: bool = False

    model_config = ConfigDict(from_attributes=True)


class FolderBreadcrumbItem(BaseModel):
    """面包屑导航项"""
    id: int
    name: str
    parent_id: Optional[int]


class FolderBreadcrumbResponse(BaseModel):
    """文件夹面包屑响应"""
    items: List[FolderBreadcrumbItem]
    full_path: str
