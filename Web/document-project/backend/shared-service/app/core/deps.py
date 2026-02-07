"""
依赖注入：认证和权限检查
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import verify_token
from app.models.user import User
from app.redis_client import cache_get, cache_set

# HTTP Bearer认证
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """
    获取当前登录用户

    Args:
        credentials: HTTP Bearer Token
        db: 数据库会话

    Returns:
        User: 当前用户对象

    Raises:
        HTTPException: 认证失败
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="未授权，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # 验证Token
    payload = verify_token(credentials.credentials, token_type="access")
    if payload is None:
        raise credentials_exception

    username: str = payload.get("sub")
    if username is None:
        raise credentials_exception

    # 查询用户
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception

    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用"
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    获取当前活跃用户

    Args:
        current_user: 当前用户

    Returns:
        User: 活跃用户对象

    Raises:
        HTTPException: 用户未激活
    """
    if current_user.status != 1:
        raise HTTPException(status_code=400, detail="用户已被禁用")
    return current_user


async def get_current_user_roles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> list:
    """
    获取当前用户的角色列表

    Args:
        current_user: 当前用户
        db: 数据库会话

    Returns:
        list: 角色代码列表
    """
    # 尝试从缓存获取
    cache_key = f"user:roles:{current_user.id}"
    cached_roles = cache_get(cache_key)
    if cached_roles:
        return cached_roles

    # 从数据库查询
    from app.models.role import Role, UserRole

    roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == current_user.id
    ).all()

    role_codes = [role.code for role in roles]

    # 缓存角色列表
    cache_set(cache_key, role_codes, ttl=3600)  # 1小时

    return role_codes


class RequireRole:
    """要求特定角色的依赖"""

    def __init__(self, required_roles: list[str]):
        self.required_roles = required_roles

    async def __call__(
        self,
        current_user: User = Depends(get_current_user),
        user_roles: list = Depends(get_current_user_roles)
    ) -> User:
        """检查用户是否有所需角色"""
        # 超级管理员拥有所有权限
        if "super_admin" in user_roles:
            return current_user

        # 检查是否有所需角色
        if not any(role in user_roles for role in self.required_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"需要以下角色之一: {', '.join(self.required_roles)}"
            )

        return current_user


# 预定义的角色依赖
require_admin = RequireRole(["admin", "super_admin"])
require_super_admin = RequireRole(["super_admin"])
require_operator = RequireRole(["operator", "admin", "super_admin"])
