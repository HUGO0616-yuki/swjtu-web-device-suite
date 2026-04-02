"""
Shared Backend - API v1 router package
"""
from fastapi import APIRouter

from app.api.v1 import auth, operation_logs, password_recovery, users

router = APIRouter()

router.include_router(auth.router, tags=["认证"], prefix="/auth")
router.include_router(password_recovery.router, tags=["密码恢复"], prefix="/auth")
router.include_router(users.router, tags=["用户管理"], prefix="/users")
router.include_router(operation_logs.router, tags=["操作日志"], prefix="/logs")

__all__ = ["router"]
