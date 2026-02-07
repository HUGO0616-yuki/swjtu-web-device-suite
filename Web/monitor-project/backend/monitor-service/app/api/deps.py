"""
API依赖项
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, Role, UserRole
from app.core.security import verify_token

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """获取当前登录用户"""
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


def get_current_user_roles(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[str]:
    """获取当前用户的角色列表"""
    roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == current_user.id
    ).all()

    return [role.code for role in roles]


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """获取当前活跃用户"""
    if current_user.status != 1:
        raise HTTPException(status_code=400, detail="用户已被禁用")
    return current_user


class RequireRole:
    """要求特定角色的依赖"""

    def __init__(self, required_roles: list[str]):
        self.required_roles = required_roles

    def __call__(
        self,
        current_user: User = Depends(get_current_user),
        user_roles: list[str] = Depends(get_current_user_roles)
    ) -> User:
        """检查用户是否有所需角色"""
        # 超级管理员拥有所有权限
        if "super_admin" in user_roles:
            return current_user

        # 检查是否有必需的角色
        if not any(role in user_roles for role in self.required_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足"
            )

        return current_user


# 便捷角色检查依赖
require_admin = RequireRole(["admin"])
require_super_admin = RequireRole(["super_admin"])
require_viewer = RequireRole(["viewer", "admin", "super_admin"])
require_document_manager = RequireRole(["document_manager", "admin", "super_admin"])


class RequireDocumentOwnerOrAdmin:
    """要求文档所有者或管理员的依赖"""

    def __call__(
        self,
        document_id: int,
        current_user: User = Depends(get_current_user),
        user_roles: list[str] = Depends(get_current_user_roles),
        db: Session = Depends(get_db)
    ) -> User:
        """检查用户是否是文档所有者或管理员"""
        from app.models.document import Document

        # 超级管理员拥有所有权限
        if "super_admin" in user_roles or "admin" in user_roles:
            return current_user

        # 查询文档
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文档不存在"
            )

        # 检查是否是文档上传者
        if document.uploader_id == current_user.id:
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )


require_document_owner_or_admin = RequireDocumentOwnerOrAdmin()


def check_document_visibility(
    document,
    current_user: User,
    user_roles: list[str]
) -> bool:
    """检查用户是否有权限查看文档"""
    from app.schemas.document import VisibilityEnum

    # 超级管理员可以看到所有文档
    if "super_admin" in user_roles:
        return True

    # 公开文档所有人可见
    if document.visibility == VisibilityEnum.PUBLIC:
        return True

    # 内部文档登录用户可见
    if document.visibility == VisibilityEnum.INTERNAL and current_user:
        return True

    # 受限文档需要检查权限
    if document.visibility == VisibilityEnum.RESTRICTED and current_user:
        # 检查用户是否在允许列表中
        if document.allowed_users and current_user.id in document.allowed_users:
            return True

        # 检查用户角色是否在允许列表中
        if document.allowed_roles:
            user_role_ids = []
            from app.models.user import Role, UserRole
            roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
                UserRole.user_id == current_user.id
            ).all()
            user_role_ids = [role.id for role in roles]

            if any(role_id in document.allowed_roles for role_id in user_role_ids):
                return True

    return False


def filter_documents_by_permission(query, current_user: User, user_roles: list[str]):
    """根据权限过滤文档查询"""
    from app.schemas.document import VisibilityEnum
    from app.models.user import Role, UserRole

    # 超级管理员可以看到所有文档
    if "super_admin" in user_roles or "admin" in user_roles:
        return query

    # 获取用户的角色ID列表
    user_role_ids = []
    if current_user:
        roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
            UserRole.user_id == current_user.id
        ).all()
        user_role_ids = [role.id for role in roles]

    # 过滤可见的文档
    return query.filter(
        (
            # 公开文档
            (Document.visibility == VisibilityEnum.PUBLIC) |
            # 内部文档
            (Document.visibility == VisibilityEnum.INTERNAL) |
            # 受限文档：用户在允许列表中
            (
                (Document.visibility == VisibilityEnum.RESTRICTED) &
                (Document.allowed_users.contains(current_user.id))
            ) |
            # 受限文档：用户角色在允许列表中
            (
                (Document.visibility == VisibilityEnum.RESTRICTED) &
                (Document.allowed_roles.op('&')(user_role_ids)) != 0
            )
        )
    )
