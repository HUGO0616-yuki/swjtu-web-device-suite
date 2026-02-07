"""
文件上传API
"""
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.orm import Session
import os
from datetime import datetime

from app.database import get_db
from app.core.deps import get_current_user, get_current_user_id
from app.models.document import Document
from app.config import settings

router = APIRouter()


@router.post("/local")
async def upload_document(
    title: str,
    category_id: int,
    file: UploadFile = File(...),
    description: str = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """上传本地文件"""
    # 验证文件大小
    file_content = await file.read()
    file_size = len(file_content)

    if file_size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件大小超过限制({settings.MAX_FILE_SIZE}字节)"
        )

    # 生成文件路径
    today = datetime.now().strftime("%Y/%m/%d")
    upload_dir = os.path.join(settings.UPLOAD_DIR, today)
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, f"{datetime.now().timestamp()}_{file.filename}")

    # 保存文件
    with open(file_path, "wb") as f:
        f.write(file_content)

    # 创建文档记录
    document = Document(
        title=title,
        category_id=category_id,
        description=description,
        file_name=file.filename,
        file_path=file_path,
        file_size=file_size,
        file_type=file.content_type,
        created_by=current_user_id,
        status="pending_approval"
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    return {
        "id": document.id,
        "title": document.title,
        "file_name": document.file_name,
        "status": document.status
    }
