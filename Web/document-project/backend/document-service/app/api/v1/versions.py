"""
版本管理API
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime

from app.database import get_db
from app.core.deps import get_current_user_id
from app.models.document import Document, DocumentVersion

router = APIRouter()


@router.get("/{document_id}/versions", response_model=List[dict])
async def get_document_versions(
    document_id: int,
    db: Session = Depends(get_db)
):
    """获取文档版本列表"""
    versions = db.query(DocumentVersion).filter(
        DocumentVersion.document_id == document_id
    ).order_by(DocumentVersion.created_at.desc()).all()

    return [
        {
            "id": v.id,
            "version": v.version,
            "file_path": v.file_path,
            "file_size": v.file_size,
            "change_log": v.change_log,
            "created_by": v.created_by,
            "created_at": v.created_at
        }
        for v in versions
    ]


@router.post("/{document_id}/versions")
async def create_document_version(
    document_id: int,
    file_path: str,
    file_size: int,
    change_log: str = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """创建新版本"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="文档不存在")

    # 获取当前最新版本号
    latest_version = db.query(DocumentVersion).filter(
        DocumentVersion.document_id == document_id
    ).order_by(DocumentVersion.created_at.desc()).first()

    if latest_version:
        # 简单的版本号递增逻辑
        version_parts = latest_version.version.split('.')
        version_parts[-1] = str(int(version_parts[-1]) + 1)
        new_version = ".".join(version_parts)
    else:
        new_version = "1.1"

    version = DocumentVersion(
        document_id=document_id,
        version=new_version,
        file_path=file_path,
        file_size=file_size,
        change_log=change_log,
        created_by=current_user_id
    )

    db.add(version)

    # 更新文档当前版本
    document.version = new_version

    db.commit()
    db.refresh(version)

    return {
        "id": version.id,
        "version": version.version,
        "created_at": version.created_at
    }
