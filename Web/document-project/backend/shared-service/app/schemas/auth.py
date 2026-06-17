"""
认证相关Schema
"""
import re
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr, field_validator
from datetime import datetime


class LoginRequest(BaseModel):
    """登录请求Schema"""
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class UserInfo(BaseModel):
    """用户信息Schema"""
    id: int
    username: str
    email: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    status: int = 1
    roles: List[str] = []
    created_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    """Token响应Schema"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: Optional[UserInfo] = None


class RefreshTokenRequest(BaseModel):
    """刷新Token请求Schema"""
    refresh_token: str


class RegisterRequest(BaseModel):
    """注册请求Schema"""
    username: str = Field(..., min_length=3, max_length=50, description="用户名")
    password: str = Field(..., min_length=8, max_length=100, description="密码")
    email: Optional[EmailStr] = Field(None, description="邮箱")

    @field_validator("username")
    @classmethod
    def validate_username_safe(cls, v: str) -> str:
        """用户名只允许字母、数字、下划线、连字符和中文，防存储型 XSS。"""
        if not re.fullmatch(r"[\w\u4e00-\u9fa5\-]+", v):
            raise ValueError("用户名只能包含字母、数字、下划线、连字符和中文")
        return v

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        """验证密码复杂度：至少8位，必须包含大写字母、小写字母和数字"""
        if len(v) < 8:
            raise ValueError("密码长度不能少于8个字符")
        if not re.search(r"[A-Z]", v):
            raise ValueError("密码必须包含至少一个大写字母")
        if not re.search(r"[a-z]", v):
            raise ValueError("密码必须包含至少一个小写字母")
        if not re.search(r"\d", v):
            raise ValueError("密码必须包含至少一个数字")
        return v


class RegisterResponse(BaseModel):
    """注册响应Schema"""
    id: int
    username: str
    email: Optional[str] = None
