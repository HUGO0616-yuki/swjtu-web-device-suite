"""
认证相关Schema
"""
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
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
    password: str = Field(..., min_length=6, max_length=100, description="密码")
    email: Optional[EmailStr] = Field(None, description="邮箱")


class RegisterResponse(BaseModel):
    """注册响应Schema"""
    id: int
    username: str
    email: Optional[str] = None
