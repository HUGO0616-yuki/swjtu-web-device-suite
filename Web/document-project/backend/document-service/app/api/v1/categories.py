"""
文档分类API
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.category import DocumentCategory
from app.schemas.category import DocumentCategoryCreate, DocumentCategoryResponse
from app.core.response import success, paginated

router = APIRouter()


@router.get("")
async def get_categories(
    parent_id: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """获取分类列表"""
    query = db.query(DocumentCategory)
    if parent_id is not None:
        query = query.filter(DocumentCategory.parent_id == parent_id)
    categories = query.all()
    return success(categories)


@router.post("")
async def create_category(
    category_data: DocumentCategoryCreate,
    current_user: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """创建分类"""
    category = DocumentCategory(**category_data.model_dump(), created_by=current_user["user_id"])
    db.add(category)
    db.commit()
    db.refresh(category)
    return success(category)
