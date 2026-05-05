"""
文档标签管理API
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.core.deps import get_current_user
from app.models.document import Document, DocumentTag, DocumentTagLink
from app.core.response import success, ErrorCode

router = APIRouter()


@router.get("")
async def list_tags(
    keyword: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取所有标签"""
    query = db.query(DocumentTag)
    if keyword:
        query = query.filter(DocumentTag.name.contains(keyword))
    tags = query.order_by(DocumentTag.name).all()
    return success([
        {"id": t.id, "name": t.name, "color": t.color, "created_at": t.created_at}
        for t in tags
    ])


@router.post("")
async def create_tag(
    name: str,
    color: str = "#409EFF",
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """创建标签"""
    existing = db.query(DocumentTag).filter(DocumentTag.name == name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="标签已存在"
        )
    tag = DocumentTag(
        name=name,
        color=color,
        created_by=current_user["user_id"]
    )
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return success({"id": tag.id, "name": tag.name, "color": tag.color})


@router.delete("/{tag_id}")
async def delete_tag(
    tag_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """删除标签"""
    tag = db.query(DocumentTag).filter(DocumentTag.id == tag_id).first()
    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="标签不存在"
        )
    # 删除关联
    db.query(DocumentTagLink).filter(DocumentTagLink.tag_id == tag_id).delete()
    db.delete(tag)
    db.commit()
    return success({"message": "标签已删除"})


@router.post("/{document_id}/tags")
async def set_document_tags(
    document_id: int,
    tag_ids: List[int],
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """为文档设置标签（替换）"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    # 删除旧关联
    db.query(DocumentTagLink).filter(DocumentTagLink.document_id == document_id).delete()

    # 创建新关联
    for tag_id in tag_ids:
        tag = db.query(DocumentTag).filter(DocumentTag.id == tag_id).first()
        if tag:
            db.add(DocumentTagLink(document_id=document_id, tag_id=tag_id))

    db.commit()
    return success({"message": "标签已更新", "document_id": document_id, "tag_ids": tag_ids})


@router.get("/{document_id}/tags")
async def get_document_tags(
    document_id: int,
    db: Session = Depends(get_db)
):
    """获取文档的标签"""
    links = db.query(DocumentTagLink).filter(
        DocumentTagLink.document_id == document_id
    ).all()
    tag_ids = [link.tag_id for link in links]
    tags = db.query(DocumentTag).filter(DocumentTag.id.in_(tag_ids)).all() if tag_ids else []
    return success([
        {"id": t.id, "name": t.name, "color": t.color}
        for t in tags
    ])
