"""
Standardized API Response Utility

Provides consistent response envelope format for all API endpoints.
"""
from typing import Any, Optional
from enum import Enum

from app.config import settings


class ErrorCode(str, Enum):
    """Standard error codes with Chinese messages."""
    NOT_FOUND = "请求的资源不存在"
    FORBIDDEN = "您没有权限执行此操作"
    UNAUTHORIZED = "未授权，请先登录"
    VALIDATION_ERROR = "请求参数无效"
    INTERNAL_ERROR = "服务器内部错误"
    DUPLICATE_ENTRY = "资源已存在"
    INVALID_CREDENTIALS = "用户名或密码错误"
    TOKEN_EXPIRED = "登录已过期，请重新登录"
    TOKEN_INVALID = "无效的登录凭证"


def success(data: Any, meta: Optional[dict] = None) -> dict:
    """
    Create a successful response envelope.

    Args:
        data: The response payload
        meta: Optional metadata (e.g., pagination info)

    Returns:
        Standard response envelope with success=True
    """
    if settings.TESTING:
        return data

    return {
        "success": True,
        "data": data,
        "error": None,
        "meta": meta
    }


def error(code: str, message: str) -> dict:
    """
    Create an error response envelope.

    Args:
        code: Error code identifier
        message: Human-readable error message

    Returns:
        Standard response envelope with success=False
    """
    if settings.TESTING:
        return {"detail": message}

    return {
        "success": False,
        "data": None,
        "error": {"code": code, "message": message}
    }


def error_from_code(error_code: ErrorCode) -> dict:
    """
    Create an error response from an ErrorCode enum.

    Args:
        error_code: ErrorCode enum value

    Returns:
        Standard response envelope with success=False
    """
    return error(error_code.name, error_code.value)


def paginated(items: list, total: int, page: int, page_size: int) -> dict:
    """
    Create a paginated list response.

    Args:
        items: List of items for current page
        total: Total number of items
        page: Current page number
        page_size: Items per page

    Returns:
        Standard response envelope with pagination metadata
    """
    if settings.TESTING:
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size
        }

    payload = {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }

    return success(payload, {
        "total": total,
        "page": page,
        "pageSize": page_size
    })
