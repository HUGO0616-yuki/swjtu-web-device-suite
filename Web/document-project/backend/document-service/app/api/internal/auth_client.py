"""
认证客户端：调用Shared Backend的内部API
"""
import httpx
from typing import Dict, Optional, List, TypedDict
from app.config import settings


class UserRoleInfo(TypedDict, total=False):
    id: int
    name: str
    code: str


class AuthClientError(Exception):
    """Base class for shared-service auth failures."""


class InvalidAuthToken(AuthClientError):
    """Raised when the token is invalid or the user is forbidden."""


class AuthServiceUnavailable(AuthClientError):
    """Raised when shared-service is unavailable or unhealthy."""


class AuthClient:
    """认证客户端：调用Shared Backend的认证服务"""

    BASE_URL = settings.SHARED_SERVICE_URL

    def _internal_headers(self) -> dict:
        """Build headers for internal API requests, including the API key."""
        headers = {"Content-Type": "application/json"}
        if settings.INTERNAL_API_KEY:
            headers["X-Internal-API-Key"] = settings.INTERNAL_API_KEY
        return headers

    def _internal_url(self, path: str) -> str:
        """Build a shared-service internal API URL."""
        base_url = self.BASE_URL.rstrip("/")
        normalized_path = path if path.startswith("/") else f"/{path}"
        if base_url.endswith("/internal"):
            return f"{base_url}{normalized_path}"
        return f"{base_url}/internal{normalized_path}"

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
                    self._internal_url("/auth/verify"),
                    json={"token": token},
                    headers=self._internal_headers(),
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in {401, 403}:
                    raise InvalidAuthToken("令牌无效或已过期") from exc
                raise AuthServiceUnavailable("认证服务暂不可用") from exc
            except httpx.RequestError as exc:
                raise AuthServiceUnavailable("认证服务暂不可用") from exc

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
                response = await client.get(
                    self._internal_url(f"/users/{user_id}"),
                    headers=self._internal_headers(),
                )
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
                response = await client.get(
                    self._internal_url(f"/users/{user_id}/roles"),
                    headers=self._internal_headers(),
                )
                response.raise_for_status()
                data = response.json()
                return [role["code"] for role in data.get("roles", [])]
            except httpx.HTTPError:
                return []

    async def get_user_role_details(self, user_id: int) -> List[UserRoleInfo]:
        """
        获取用户角色详情（含角色ID）

        Args:
            user_id: 用户ID

        Returns:
            List[UserRoleInfo]: 角色详情列表
        """
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                response = await client.get(
                    self._internal_url(f"/users/{user_id}/roles"),
                    headers=self._internal_headers(),
                )
                response.raise_for_status()
                data = response.json()
                roles = data.get("roles", [])
                return [
                    {
                        "id": int(role["id"]),
                        "name": role.get("name"),
                        "code": role.get("code"),
                    }
                    for role in roles
                    if role.get("id") is not None
                ]
            except (httpx.HTTPError, TypeError, ValueError, KeyError):
                return []
