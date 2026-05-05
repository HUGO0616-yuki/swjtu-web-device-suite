"""
Document Backend - API v1 router package.
"""
from fastapi import APIRouter

from app.api.v1 import (
    applications,
    approvals,
    backups,
    categories,
    disks,
    documents,
    favorites,
    feedback,
    folders,
    members,
    notifications,
    permissions,
    preview,
    projects,
    statistics,
    tags,
    templates,
    uploads,
    versions,
)

router = APIRouter()

router.include_router(categories.router, prefix="/categories", tags=["分类管理"])
router.include_router(documents.router, prefix="/documents", tags=["文档管理"])
router.include_router(uploads.router, prefix="/uploads", tags=["上传管理"])
router.include_router(approvals.router, prefix="/approvals", tags=["审批流程"])
router.include_router(versions.router, prefix="/documents", tags=["版本管理"])
router.include_router(permissions.router, prefix="/permissions", tags=["权限管理"])
router.include_router(applications.router, prefix="/applications", tags=["申请管理"])
router.include_router(favorites.router, prefix="/documents", tags=["收藏管理"])
router.include_router(projects.router, prefix="/projects", tags=["项目管理"])
router.include_router(members.router, prefix="/members", tags=["成员管理"])
router.include_router(members.router, tags=["成员管理兼容"])
router.include_router(notifications.router, prefix="/notifications", tags=["通知中心"])
router.include_router(templates.router, prefix="/templates", tags=["模板管理"])
router.include_router(disks.router, prefix="/disks", tags=["存储管理"])
router.include_router(backups.router, prefix="/backups", tags=["备份管理"])
router.include_router(statistics.router, prefix="/statistics", tags=["统计分析"])
router.include_router(folders.router, tags=["文件夹管理"])
router.include_router(preview.router, prefix="/preview", tags=["文档预览"])
router.include_router(tags.router, prefix="/tags", tags=["标签管理"])
router.include_router(feedback.router, prefix="/feedback", tags=["用户反馈"])

__all__ = ["router"]
