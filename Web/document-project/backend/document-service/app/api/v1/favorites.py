"""
文档下载和收藏API
"""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import os

from app.database import get_db
from app.core.deps import get_current_user, get_current_user_id
from app.models.document import Document, DocumentDownload, DocumentView, DocumentFavorite

router = APIRouter()


@router.get("/{document_id}/download")
async def download_document(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """下载文档"""
    # 检查文档是否存在
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="文档不存在")

    # 检查权限（这里简化，实际应该检查下载权限）

    # 记录下载日志
    download_log = DocumentDownload(
        document_id=document_id,
        user_id=current_user["user_id"]
    )
    db.add(download_log)

    # 更新下载计数
    document.download_count += 1

    db.commit()

    # 返回文件
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(
        path=document.file_path,
        filename=document.file_name,
        media_type="application/octet-stream"
    )


@router.post("/{document_id}/favorite")
async def toggle_favorite(
    document_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """收藏/取消收藏文档"""
    # 检查文档是否存在
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="文档不存在")

    # 检查是否已收藏
    favorite = db.query(DocumentFavorite).filter(
        DocumentFavorite.document_id == document_id,
        DocumentFavorite.user_id == current_user_id
    ).first()

    if favorite:
        # 取消收藏
        db.delete(favorite)
        db.commit()
        return {"message": "Favorite removed", "is_favorite": False}
    else:
        # 添加收藏
        new_favorite = DocumentFavorite(
            document_id=document_id,
            user_id=current_user_id
        )
        db.add(new_favorite)
        db.commit()
        return {"message": "Favorite added", "is_favorite": True}


@router.get("/favorites", response_model=List[dict])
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
        if document:
            result.append({
                "id": document.id,
                "title": document.title,
                "file_name": document.file_name,
                "file_size": document.file_size,
                "file_type": document.file_type,
                "category_id": document.category_id,
                "created_at": document.created_at,
                "favorited_at": fav.created_at
            })

    return result
