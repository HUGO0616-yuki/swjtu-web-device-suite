"""
API v1路由包
"""
from fastapi import APIRouter
from app.api.v1 import categories, documents, uploads, approvals, versions, permissions, applications, favorites

router = APIRouter()
router.include_router(categories.router, prefix="/categories", tags=["分类"])
router.include_router(documents.router, tags=["文档"])
router.include_router(uploads.router, prefix="/uploads", tags=["上传"])
router.include_router(approvals.router, prefix="/approvals", tags=["审批"])
router.include_router(versions.router, prefix="/versions", tags=["版本"])
router.include_router(permissions.router, prefix="/permissions", tags=["权限"])
router.include_router(applications.router, prefix="/applications", tags=["申请"])
router.include_router(favorites.router, prefix="/favorites", tags=["收藏"])
