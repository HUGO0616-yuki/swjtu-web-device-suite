"""
认证依赖：通过Shared Backend验证Token
"""
from typing import Optional, Dict
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.internal.auth_client import AuthClient, AuthServiceUnavailable, InvalidAuthToken
from app.database import get_db
from app.models import ProjectMember

# HTTP Bearer认证
security = HTTPBearer()

# 创建AuthClient实例
auth_client = AuthClient()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Dict:
    """
    获取当前登录用户（调用Shared服务）

    Args:
        credentials: HTTP Bearer Token

    Returns:
        Dict: 用户信息字典

    Raises:
        HTTPException: 认证失败
    """
    try:
        # 调用Shared Backend验证Token
        user_info = await auth_client.verify_token(credentials.credentials)
        return user_info
    except InvalidAuthToken as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc)
        ) from exc
    except AuthServiceUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc)
        ) from exc


async def get_current_user_id(
    current_user: Dict = Depends(get_current_user)
) -> int:
    """
    获取当前用户ID

    Args:
        current_user: 当前用户信息

    Returns:
        int: 用户ID
    """
    return current_user.get("user_id")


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
    if not user_roles:
        return 0
    return max(get_role_level(role) for role in user_roles)


class RequireRole:
    """要求特定角色的依赖"""

    def __init__(self, required_roles: list[str], min_level: int = 0):
        self.required_roles = required_roles
        self.min_level = min_level

    async def __call__(
        self,
        current_user: Dict = Depends(get_current_user)
    ) -> Dict:
        """检查用户是否有所需角色"""
        user_roles = current_user.get("roles", [])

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


# =====================================================
# 预定义的角色依赖实例
# =====================================================
require_root_admin = RequireRole(["root_super_admin"])  # 仅 root 管理员（用于删除操作）
require_super_admin = RequireRole(["root_super_admin", "super_admin"])  # 超级管理员（含root）
require_admin = RequireRole(["admin", "super_admin", "root_super_admin"])
require_project_member = RequireRole(["project_member", "admin", "super_admin", "root_super_admin"])
require_project_admin = RequireRole([*PROJECT_ADMIN_ROLE_CODES, "super_admin", "root_super_admin"])  # 项目管理员及以上


# =====================================================
# 角色检查辅助函数
# =====================================================

def is_root_admin(current_user: Dict) -> bool:
    """检查用户是否为 root 超级管理员"""
    user_roles = current_user.get("roles", [])
    return "root_super_admin" in user_roles


def is_super_admin_or_higher(current_user: Dict) -> bool:
    """检查用户是否为超级管理员或更高权限"""
    user_roles = current_user.get("roles", [])
    return "super_admin" in user_roles or "root_super_admin" in user_roles


def is_project_admin_or_higher(current_user: Dict) -> bool:
    """检查用户是否为项目管理员或更高权限"""
    user_roles = current_user.get("roles", [])
    return (
        "root_super_admin" in user_roles or
        "super_admin" in user_roles or
        any(role in user_roles for role in PROJECT_ADMIN_ROLE_CODES)
    )


def is_super_admin(current_user: Dict) -> bool:
    """检查用户是否为超级管理员（包含 root）"""
    user_roles = current_user.get("roles", [])
    return "super_admin" in user_roles or "root_super_admin" in user_roles


# =====================================================
# 项目成员检查函数
# =====================================================

def is_project_member(user_id: int, project_id: int, db: Session) -> bool:
    """
    检查用户是否为项目成员

    Args:
        user_id: 用户ID
        project_id: 项目ID
        db: 数据库会话

    Returns:
        bool: 是否为项目成员
    """
    member = db.query(ProjectMember).filter(
        ProjectMember.user_id == user_id,
        ProjectMember.project_id == project_id
    ).first()

    return member is not None


def is_project_admin(user_id: int, project_id: int, db: Session) -> bool:
    """
    检查用户是否为项目管理员

    Args:
        user_id: 用户ID
        project_id: 项目ID
        db: 数据库会话

    Returns:
        bool: 是否为项目管理员
    """
    member = db.query(ProjectMember).filter(
        ProjectMember.user_id == user_id,
        ProjectMember.project_id == project_id,
        ProjectMember.role == "admin"
    ).first()

    return member is not None


def require_project_access(
    user_id: int,
    project_id: int,
    db: Session,
    current_user: Dict
) -> None:
    """
    要求用户有项目访问权限（超级管理员或项目成员）

    Args:
        user_id: 用户ID
        project_id: 项目ID
        db: 数据库会话
        current_user: 当前用户信息

    Raises:
        HTTPException: 无权限
    """
    # 超级管理员有所有权限
    if is_super_admin(current_user):
        return

    # 检查是否为项目成员
    if not is_project_member(user_id, project_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有访问此项目的权限"
        )


def require_project_admin_or_super(
    user_id: int,
    project_id: int,
    db: Session,
    current_user: Dict
) -> None:
    """
    要求用户为项目管理员或超级管理员

    Args:
        user_id: 用户ID
        project_id: 项目ID
        db: 数据库会话
        current_user: 当前用户信息

    Raises:
        HTTPException: 无权限
    """
    # 超级管理员有所有权限
    if is_super_admin(current_user):
        return

    # 检查是否为项目管理员
    if not is_project_admin(user_id, project_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您需要项目管理员权限"
        )
