"""
认证依赖：通过Shared Backend验证Token
"""
from typing import Optional, Dict
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.api.internal.auth_client import AuthClient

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
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"认证失败: {str(e)}"
        )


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


class RequireRole:
    """要求特定角色的依赖"""

    def __init__(self, required_roles: list[str]):
        self.required_roles = required_roles

    async def __call__(
        self,
        current_user: Dict = Depends(get_current_user)
    ) -> Dict:
        """检查用户是否有所需角色"""
        user_roles = current_user.get("roles", [])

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
