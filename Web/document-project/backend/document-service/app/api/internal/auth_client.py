"""
认证客户端：调用Shared Backend的内部API
"""
import httpx
from typing import Dict, Optional, List
from app.config import settings


class AuthClient:
    """认证客户端：调用Shared Backend的认证服务"""

    BASE_URL = settings.SHARED_SERVICE_URL

    async def verify_token(self, token: str) -> Dict:
        """
        验证Token并获取用户信息

        Args:
            token: JWT Token

        Returns:
            Dict: 用户信息
            {
                "user_id": int,
                "username": str,
                "email": str,
                "status": int,
                "roles": List[str]
            }

        Raises:
            HTTPException: Token验证失败
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.post(
                    f"{self.BASE_URL}/auth/verify",
                    json={"token": token}
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPError as e:
                raise Exception(f"Token验证失败: {str(e)}")

    async def get_user(self, user_id: int) -> Optional[Dict]:
        """
        获取用户信息

        Args:
            user_id: 用户ID

        Returns:
            Dict: 用户信息或None
        """
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                response = await client.get(f"{self.BASE_URL}/users/{user_id}")
                response.raise_for_status()
                return response.json()
            except httpx.HTTPError:
                return None

    async def get_user_roles(self, user_id: int) -> List[str]:
        """
        获取用户角色列表

        Args:
            user_id: 用户ID

        Returns:
            List[str]: 角色代码列表
        """
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                response = await client.get(f"{self.BASE_URL}/users/{user_id}/roles")
                response.raise_for_status()
                data = response.json()
                return [role["code"] for role in data.get("roles", [])]
            except httpx.HTTPError:
                return []
