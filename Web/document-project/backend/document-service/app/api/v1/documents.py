"""
文档CRUD API
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional, List

from app.database import get_db
from app.core.deps import get_current_user
from app.models.document import Document
from app.schemas import DocumentResponse

router = APIRouter()


@router.get("/", response_model=list[DocumentResponse])
async def get_documents(
    category_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取文档列表"""
    query = db.query(Document)
    if category_id:
        query = query.filter(Document.category_id == category_id)

    total = query.count()
    documents = query.offset((page - 1) * page_size).limit(page_size).all()
    return documents


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    """获取文档详情"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="文档不存在")
    return document
