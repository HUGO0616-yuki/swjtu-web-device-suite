"""
项目相关 Schema
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from enum import Enum


class ProjectStatus(str, Enum):
    """项目状态枚举"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"
    SUSPENDED = "suspended"


class ProjectMemberRole(str, Enum):
    """项目成员角色枚举"""
    MEMBER = "member"
    ADMIN = "admin"


# =====================================================
# 项目 Schemas
# =====================================================

class ProjectCreate(BaseModel):
    """创建项目 Schema"""
    name: str = Field(..., max_length=255, description="项目名称")
    description: Optional[str] = Field(None, description="项目描述")
    storage_disk_id: int = Field(..., description="分配的硬盘ID")


class ProjectUpdate(BaseModel):
    """更新项目 Schema"""
    name: Optional[str] = Field(None, max_length=255, description="项目名称")
    description: Optional[str] = Field(None, description="项目描述")
    status: Optional[ProjectStatus] = Field(None, description="项目状态")


class ProjectResponse(BaseModel):
    """项目响应 Schema"""
    id: int
    name: str
    description: Optional[str]
    storage_disk_id: int
    disk_name: Optional[str] = None
    status: str
    created_by: int
    member_count: Optional[int] = 0
    document_count: Optional[int] = 0
    is_member: bool = False  # 当前用户是否是项目成员
    has_pending_request: bool = False  # 当前用户是否有待审批申请
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectListResponse(BaseModel):
    """项目列表响应 Schema"""
    items: List[ProjectResponse]
    total: int
    page: int
    page_size: int


class ProjectDetailResponse(BaseModel):
    """项目详情响应 Schema"""
    id: int
    name: str
    description: Optional[str]
    storage_disk_id: int
    disk_name: Optional[str] = None
    disk_mount_path: Optional[str] = None
    status: str
    created_by: int
    created_at: datetime
    updated_at: datetime
    member_count: int = 0
    document_count: int = 0
    template_count: int = 0
    storage_used: int = 0  # 字节

    model_config = ConfigDict(from_attributes=True)


class ProjectStatusUpdate(BaseModel):
    """项目状态更新 Schema"""
    status: ProjectStatus


# =====================================================
# 硬盘 Schemas
# =====================================================

class StorageDiskCreate(BaseModel):
    """创建硬盘配置 Schema"""
    name: str = Field(..., max_length=100, description="硬盘名称")
    mount_path: str = Field(..., max_length=500, description="挂载路径")
    total_space: int = Field(..., description="总空间（字节）")


class StorageDiskUpdate(BaseModel):
    """更新硬盘配置 Schema"""
    name: Optional[str] = Field(None, max_length=100, description="硬盘名称")
    total_space: Optional[int] = Field(None, description="总空间（字节）")
    is_active: Optional[bool] = Field(None, description="是否启用")


class StorageDiskResponse(BaseModel):
    """硬盘响应 Schema"""
    id: int
    name: str
    mount_path: str
    total_space: int
    used_space: int
    free_space: int
    usage_percentage: float
    is_active: bool
    project_count: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StorageDiskListResponse(BaseModel):
    """硬盘列表响应 Schema"""
    items: List[StorageDiskResponse]
    total: int


# =====================================================
# 项目成员 Schemas
# =====================================================

class ProjectMemberCreate(BaseModel):
    """添加项目成员 Schema"""
    user_id: int = Field(..., description="用户ID")
    role: ProjectMemberRole = Field(ProjectMemberRole.MEMBER, description="项目内角色")


class ProjectMemberResponse(BaseModel):
    """项目成员响应 Schema"""
    id: int
    project_id: int
    user_id: int
    role: str
    joined_at: datetime
    # 用户信息（可选，需要从 shared-service 获取）
    username: Optional[str] = None
    nickname: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ProjectMemberListResponse(BaseModel):
    """项目成员列表响应 Schema"""
    items: List[ProjectMemberResponse]
    total: int


# =====================================================
# 成员申请 Schemas
# =====================================================

class RequestedRole(str, Enum):
    """申请角色枚举"""
    MEMBER = "member"
    PROJECT_ADMIN = "project_admin"


class MemberRequestCreate(BaseModel):
    """创建成员申请 Schema"""
    project_id: int = Field(..., description="申请加入的项目ID")
    requested_role: RequestedRole = Field(RequestedRole.MEMBER, description="申请角色：member 或 project_admin")
    reason: Optional[str] = Field(None, description="申请理由")


class MemberRequestApprove(BaseModel):
    """审批成员申请 Schema"""
    approve: bool = Field(..., description="是否批准")
    reason: Optional[str] = Field(None, description="审批意见")


class MemberRequestResponse(BaseModel):
    """成员申请响应 Schema"""
    id: int
    user_id: int
    project_id: int
    project_name: Optional[str] = None
    requested_role: str = "member"  # 申请的角色
    status: str
    reason: Optional[str]
    created_at: datetime
    reviewed_at: Optional[datetime]
    reviewed_by: Optional[int]
    # 用户信息（可选）
    username: Optional[str] = None
    nickname: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class MemberRequestListResponse(BaseModel):
    """成员申请列表响应 Schema"""
    items: List[MemberRequestResponse]
    total: int
    page: int
    page_size: int


class BatchApproveRequest(BaseModel):
    """批量审批 Schema"""
    request_ids: List[int] = Field(..., description="申请ID列表")
    approve: bool = Field(..., description="是否批准")
    reason: Optional[str] = Field(None, description="审批意见")


class MoveMemberRequest(BaseModel):
    """移动成员请求 Schema"""
    user_id: int = Field(..., description="待移动的用户ID")
    target_project_id: int = Field(..., description="目标项目ID")
    role: Optional[ProjectMemberRole] = Field(ProjectMemberRole.MEMBER, description="项目内角色")


# =====================================================
# 模板字段 Schemas
# =====================================================

class FieldType(str, Enum):
    """字段类型枚举"""
    TEXT = "text"
    TEXTAREA = "textarea"
    NUMBER = "number"
    DATE = "date"
    SELECT = "select"


class TemplateFieldCreate(BaseModel):
    """创建模板字段 Schema"""
    field_name: str = Field(..., max_length=100, description="字段名称")
    field_type: FieldType = Field(FieldType.TEXT, description="字段类型")
    is_required: bool = Field(False, description="是否必填")
    sort_order: int = Field(0, description="排序")
    options: Optional[str] = Field(None, description="选项（JSON格式，用于select类型）")


class TemplateFieldUpdate(BaseModel):
    """更新模板字段 Schema"""
    field_name: Optional[str] = Field(None, max_length=100, description="字段名称")
    field_type: Optional[FieldType] = Field(None, description="字段类型")
    is_required: Optional[bool] = Field(None, description="是否必填")
    sort_order: Optional[int] = Field(None, description="排序")
    options: Optional[str] = Field(None, description="选项（JSON格式，用于select类型）")


class TemplateFieldResponse(BaseModel):
    """模板字段响应 Schema"""
    id: int
    template_id: int
    field_name: str
    field_type: str
    is_required: bool
    sort_order: int
    options: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =====================================================
# 文档模板 Schemas
# =====================================================

class DocumentTemplateCreate(BaseModel):
    """创建文档模板 Schema"""
    project_id: int = Field(..., description="项目ID")
    name: str = Field(..., max_length=255, description="模板名称")
    description: Optional[str] = Field(None, description="模板描述")
    is_required: bool = Field(False, description="是否必须提交")
    sort_order: int = Field(0, description="排序")
    fields: Optional[List[TemplateFieldCreate]] = Field(None, description="字段列表")


class DocumentTemplateUpdate(BaseModel):
    """更新文档模板 Schema"""
    name: Optional[str] = Field(None, max_length=255, description="模板名称")
    description: Optional[str] = Field(None, description="模板描述")
    is_required: Optional[bool] = Field(None, description="是否必须提交")
    sort_order: Optional[int] = Field(None, description="排序")


class DocumentTemplateResponse(BaseModel):
    """文档模板响应 Schema"""
    id: int
    project_id: int
    name: str
    description: Optional[str]
    is_required: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentTemplateDetailResponse(BaseModel):
    """文档模板详情响应 Schema（含字段列表）"""
    id: int
    project_id: int
    project_name: Optional[str] = None
    name: str
    description: Optional[str]
    is_required: bool
    sort_order: int
    fields: List[TemplateFieldResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentTemplateListResponse(BaseModel):
    """文档模板列表响应 Schema"""
    items: List[DocumentTemplateResponse]
    total: int
    page: int
    page_size: int


class CopyTemplateRequest(BaseModel):
    """复制模板请求 Schema"""
    target_project_id: int = Field(..., description="目标项目ID")
