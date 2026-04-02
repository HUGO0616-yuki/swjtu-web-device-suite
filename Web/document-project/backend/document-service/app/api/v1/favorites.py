"""
文档下载和收藏API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import auth_client
from app.database import get_db
from app.core.deps import get_current_user, is_project_admin, is_super_admin
from app.models.document import Document
from app.models.project import Project
from app.models.log import DocumentFavorite
from app.core.response import success, ErrorCode

router = APIRouter()


def _can_access_document(document: Document, current_user: dict, db: Session) -> bool:
    user_id = current_user["user_id"]

    if is_super_admin(current_user):
        return True

    if document.created_by == user_id:
        return True

    if document.project_id and is_project_admin(user_id, document.project_id, db):
        return True

    return document.status == "approved"


# 注意：固定路径路由必须放在参数路由之前，否则会被匹配
@router.get("/favorites")
async def get_favorites(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取收藏列表"""
    favorites = db.query(DocumentFavorite).filter(
        DocumentFavorite.user_id == current_user["user_id"]
    ).order_by(DocumentFavorite.created_at.desc()).all()

    result = []
    for fav in favorites:
        document = db.query(Document).filter(Document.id == fav.document_id).first()
        if document and _can_access_document(document, current_user, db):
            project_name = None
            if document.project_id:
                project = db.query(Project).filter(Project.id == document.project_id).first()
                project_name = project.name if project else None

            uploader_name = None
            uploader_info = await auth_client.get_user(document.created_by)
            if uploader_info:
                uploader_name = uploader_info.get("nickname") or uploader_info.get("username")

            result.append({
                "id": document.id,
                "title": document.title,
                "description": document.description,
                "file_name": document.file_name,
                "file_size": document.file_size,
                "file_type": document.file_type,
                "project_id": document.project_id,
                "project_name": project_name,
                "uploader_name": uploader_name,
                "status": document.status,
                "created_at": document.created_at,
                "favorited_at": fav.created_at
            })

    return success(result)


@router.post("/{document_id}/favorite")
async def toggle_favorite(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """收藏/取消收藏文档"""
    # 检查文档是否存在
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=ErrorCode.NOT_FOUND.value)

    if not _can_access_document(document, current_user, db):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ErrorCode.FORBIDDEN.value)

    current_user_id = current_user["user_id"]

    # 检查是否已收藏
    favorite = db.query(DocumentFavorite).filter(
        DocumentFavorite.document_id == document_id,
        DocumentFavorite.user_id == current_user_id
    ).first()

    if favorite:
        # 取消收藏
        db.delete(favorite)
        db.commit()
        return success({
            "message": "Favorite removed",
            "is_favorite": False
        })
    else:
        # 添加收藏
        new_favorite = DocumentFavorite(
            document_id=document_id,
            user_id=current_user_id
        )
        db.add(new_favorite)
        db.commit()
        return success({
            "message": "Favorite added",
            "is_favorite": True
        })
