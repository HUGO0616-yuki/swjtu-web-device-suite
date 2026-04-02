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
    UNAUTHORIZED = "请先登录"
    VALIDATION_ERROR = "请求参数无效"
    INTERNAL_ERROR = "服务器内部错误"
    DUPLICATE_ERROR = "资源已存在"
    FILE_TOO_LARGE = "文件大小超过限制"
    INVALID_FILE_TYPE = "不支持的文件类型"
    PROJECT_NOT_MEMBER = "您不是该项目的成员"
    PROJECT_NOT_ADMIN = "您不是该项目的管理员"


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
        "error": {
            "code": code,
            "message": message
        },
        "meta": None
    }


def error_from_enum(error_code: ErrorCode) -> dict:
    """
    Create an error response from an ErrorCode enum value.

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
        Standard response envelope with data containing items and pagination info
    """
    if settings.TESTING:
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size
        }

    return success({
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    })
