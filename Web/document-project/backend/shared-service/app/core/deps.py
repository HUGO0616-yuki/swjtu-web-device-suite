"""
依赖注入：认证和权限检查
"""
import logging
from typing import Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.core.security import verify_token
from app.models.user import Role, User, UserRole
from app.redis_client import cache_get, cache_set

_logger = logging.getLogger("shared.internal_auth")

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

    roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == current_user.id
    ).all()

    role_codes = [role.code for role in roles]

    # 缓存角色列表
    cache_set(cache_key, role_codes, ttl=3600)  # 1小时

    return role_codes


# =====================================================
# 角色层级定义（级别越高权限越大）
# =====================================================
PROJECT_ADMIN_ROLE_CODES = ("projects_admin", "project_admin")


ROLE_HIERARCHY = {
    "root_super_admin": 200,  # 最高权限，唯一删除权
    "super_admin": 100,       # 超级管理员
    "projects_admin": 50,     # 项目管理员
    "project_admin": 50,      # 历史兼容角色名
    "project_member": 10,     # 项目成员
    "user": 1,                # 普通用户
}


def get_role_level(role_code: str) -> int:
    """
    获取角色级别

    Args:
        role_code: 角色代码

    Returns:
        int: 角色级别，未知角色返回0
    """
    return ROLE_HIERARCHY.get(role_code, 0)


def get_highest_role_level(user_roles: list) -> int:
    """
    获取用户的最高角色级别

    Args:
        user_roles: 用户角色列表

    Returns:
        int: 最高角色级别
    """
    return max(get_role_level(role) for role in user_roles) if user_roles else 0


class RequireRole:
    """要求特定角色的依赖"""

    def __init__(self, required_roles: list[str], min_level: int = 0):
        self.required_roles = required_roles
        self.min_level = min_level

    async def __call__(
        self,
        current_user: User = Depends(get_current_user),
        user_roles: list = Depends(get_current_user_roles)
    ) -> User:
        """检查用户是否有所需角色"""
        # root_super_admin 拥有所有权限
        if "root_super_admin" in user_roles:
            return current_user

        # super_admin 拥有除 root 专属权限外的所有权限
        if "super_admin" in user_roles and "root_super_admin" not in self.required_roles:
            return current_user

        # 检查角色级别是否满足最低要求
        if self.min_level > 0:
            user_level = get_highest_role_level(user_roles)
            if user_level >= self.min_level:
                return current_user

        # 检查是否有所需角色
        if not any(role in user_roles for role in self.required_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"需要以下角色之一: {', '.join(self.required_roles)}"
            )

        return current_user


# 预定义的角色依赖
require_root_admin = RequireRole(["root_super_admin"])  # 仅 root 管理员
require_super_admin = RequireRole(["root_super_admin", "super_admin"])  # 超级管理员（含root）
require_admin = RequireRole(["admin", "super_admin", "root_super_admin"])
require_operator = RequireRole(["operator", "admin", "super_admin", "root_super_admin"])
require_project_member = RequireRole(["project_member", "admin", "super_admin", "root_super_admin"])
require_project_admin = RequireRole([*PROJECT_ADMIN_ROLE_CODES, "super_admin", "root_super_admin"])  # 项目管理员及以上


def is_root_admin(user_roles: list) -> bool:
    """检查用户是否为 root 超级管理员"""
    return "root_super_admin" in user_roles


def is_super_admin_or_higher(user_roles: list) -> bool:
    """检查用户是否为超级管理员或更高权限"""
    return "super_admin" in user_roles or "root_super_admin" in user_roles


def is_project_admin_or_higher(user_roles: list) -> bool:
    """检查用户是否为项目管理员或更高权限。"""
    return (
        "root_super_admin" in user_roles or
        "super_admin" in user_roles or
        any(role in user_roles for role in PROJECT_ADMIN_ROLE_CODES)
    )


async def verify_internal_api_key(request: Request) -> bool:
    """
    验证内部API密钥

    用于 /internal/* 端点的服务间认证。
    调用方必须在请求头中携带 X-Internal-API-Key，
    且值必须与 settings.INTERNAL_API_KEY 匹配。

    Args:
        request: FastAPI 请求对象

    Returns:
        bool: 验证通过返回 True

    Raises:
        HTTPException: 密钥缺失或不匹配时返回 401
    """
    api_key = request.headers.get("X-Internal-API-Key")
    expected_key = settings.INTERNAL_API_KEY

    if not expected_key:
        _logger.warning("INTERNAL_API_KEY 未配置，内部API认证已跳过（仅限开发环境）")
        if settings.APP_ENV.lower() in {"development", "dev", "local", "test"}:
            return True
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal API authentication not configured",
        )

    if not api_key or api_key != expected_key:
        _logger.warning(
            "内部API密钥验证失败, path=%s, client_ip=%s",
            request.url.path,
            request.client.host if request.client else "unknown",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing internal API key",
        )

    return True
