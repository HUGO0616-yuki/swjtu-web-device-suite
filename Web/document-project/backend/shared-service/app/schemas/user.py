"""
用户相关Schema
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    """用户基础Schema"""
    username: str = Field(..., min_length=3, max_length=50, description="用户名")
    email: Optional[EmailStr] = Field(None, description="邮箱")
    phone: Optional[str] = Field(None, max_length=20, description="手机号")
    nickname: Optional[str] = Field(None, max_length=50, description="昵称")


class UserCreate(UserBase):
    """创建用户Schema"""
    password: str = Field(..., min_length=6, max_length=100, description="密码")


class UserUpdate(BaseModel):
    """更新用户Schema"""
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    status: Optional[int] = None


class UserResponse(UserBase):
    """用户响应Schema"""
    id: int
    status: int
    avatar: Optional[str] = None
    last_login_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserDetailResponse(UserResponse):
    """用户详情响应Schema"""
    roles: List[str] = []


# 角色相关Schema
class RoleBase(BaseModel):
    """角色基础Schema"""
    name: str = Field(..., max_length=50, description="角色名称")
    code: str = Field(..., max_length=50, description="角色代码")
    description: Optional[str] = Field(None, max_length=255, description="角色描述")


class RoleCreate(RoleBase):
    """创建角色Schema"""
    level: int = Field(0, description="角色级别")


class RoleResponse(RoleBase):
    """角色响应Schema"""
    id: int
    level: int
    is_system: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserRoleAssign(BaseModel):
    """分配角色Schema"""
    role_ids: List[int] = Field(..., description="角色ID列表")
