"""
Shared Backend - API v1路由包
"""
from fastapi import APIRouter

from app.api.v1 import auth, users, operation_logs

router = APIRouter()

# 包含子路由
router.include_router(auth.router, tags=["认证"], prefix="/auth")
router.include_router(users.router, tags=["用户管理"], prefix="/users")
router.include_router(operation_logs.router, tags=["操作日志"], prefix="/logs")

__all__ = ["router"]
