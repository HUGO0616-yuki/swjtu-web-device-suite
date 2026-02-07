"""
用户相关的 Pydantic 模型
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


class UserBase(BaseModel):
    """用户基础模型"""
    username: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class UserCreate(UserBase):
    """创建用户"""
    password: str = Field(..., min_length=6)


class UserUpdate(BaseModel):
    """更新用户"""
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class UserInDB(UserBase):
    """数据库中的用户"""
    id: int
    password_hash: str
    status: int
    last_login_at: Optional[datetime] = None
    last_login_ip: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserResponse(UserBase):
    """用户响应"""
    id: int
    status: int
    last_login_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class UserDetailResponse(UserResponse):
    """用户详细信息响应"""
    roles: List[str] = []
    last_login_ip: Optional[str] = None

    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    """用户列表响应"""
    total: int
    items: List[UserDetailResponse]


class UserStatusUpdate(BaseModel):
    """用户状态更新"""
    status: int = Field(..., ge=0, le=1, description="状态：1=正常，0=禁用")


class UserPasswordUpdate(BaseModel):
    """用户密码更新"""
    old_password: Optional[str] = None
    new_password: str = Field(..., min_length=6)


class RoleAssignRequest(BaseModel):
    """角色分配请求"""
    role_ids: List[int] = Field(..., min_items=1, description="角色ID列表")


class RoleBase(BaseModel):
    """角色基础模型"""
    name: str
    code: str
    description: Optional[str] = None
    level: int = 0
    is_system: bool = False


class RoleCreate(RoleBase):
    """创建角色"""
    pass


class RoleUpdate(BaseModel):
    """更新角色"""
    name: Optional[str] = None
    description: Optional[str] = None
    level: Optional[int] = None


class RoleResponse(RoleBase):
    """角色响应"""
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RoleListResponse(BaseModel):
    """角色列表响应"""
    total: int
    items: List[RoleResponse]


class UserRoleResponse(BaseModel):
    """用户角色关联响应"""
    id: int
    user_id: int
    role_id: int
    role_name: str
    role_code: str
    assigned_by: Optional[int] = None
    assigned_at: datetime

    class Config:
        from_attributes = True
