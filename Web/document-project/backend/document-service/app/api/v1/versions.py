"""
版本管理API
"""
import difflib
import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.database import get_db
from app.core.deps import get_current_user_id, get_current_user, is_super_admin
from app.models.document import Document, DocumentVersion
from app.core.response import success, ErrorCode

router = APIRouter()

# 可进行文本对比的扩展名
TEXT_DIFF_EXTENSIONS = {
    '.txt', '.csv', '.json', '.xml', '.log', '.ini', '.cfg',
    '.yaml', '.yml', '.toml', '.md', '.py', '.js', '.ts',
    '.html', '.css', '.java', '.c', '.cpp', '.h', '.sh',
    '.sql', '.env', '.conf', '.properties',
}


def _can_read_version(document: Document, current_user: dict, db: Session) -> bool:
    """检查用户是否有权查看文档版本"""
    if is_super_admin(current_user):
        return True
    if document.created_by == current_user["user_id"]:
        return True
    return document.status == "approved"


@router.get("/{document_id}/versions/compare")
async def compare_versions(
    document_id: int,
    source_version_id: int,
    target_version_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    对比两个版本的差异

    支持纯文本文件的行级差异对比。返回 unified diff 格式。
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    if not _can_read_version(document, current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    source = db.query(DocumentVersion).filter(
        DocumentVersion.id == source_version_id,
        DocumentVersion.document_id == document_id
    ).first()
    target = db.query(DocumentVersion).filter(
        DocumentVersion.id == target_version_id,
        DocumentVersion.document_id == document_id
    ).first()

    if not source or not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="版本不存在"
        )

    # 检查文件是否存在
    if not source.file_path or not os.path.exists(source.file_path):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"源版本 v{source.version} 的文件不存在"
        )
    if not target.file_path or not os.path.exists(target.file_path):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"目标版本 v{target.version} 的文件不存在"
        )

    # 检查文件类型是否支持文本对比
    source_ext = Path(source.file_path).suffix.lower()
    target_ext = Path(target.file_path).suffix.lower()
    if source_ext not in TEXT_DIFF_EXTENSIONS or target_ext not in TEXT_DIFF_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="仅支持纯文本文件的版本对比"
        )

    try:
        with open(source.file_path, 'r', encoding='utf-8', errors='replace') as f:
            source_lines = f.readlines()
        with open(target.file_path, 'r', encoding='utf-8', errors='replace') as f:
            target_lines = f.readlines()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"读取文件失败: {str(e)}"
        )

    # 生成 unified diff
    diff = list(difflib.unified_diff(
        source_lines,
        target_lines,
        fromfile=f"v{source.version}",
        tofile=f"v{target.version}",
        lineterm=''
    ))

    added = sum(1 for line in diff if line.startswith('+') and not line.startswith('+++'))
    removed = sum(1 for line in diff if line.startswith('-') and not line.startswith('---'))

    return success({
        "document_id": document_id,
        "source_version": {"id": source.id, "version": source.version},
        "target_version": {"id": target.id, "version": target.version},
        "diff_lines": diff,
        "summary": {
            "total_changes": added + removed,
            "added": added,
            "removed": removed,
            "is_identical": len(diff) == 0
        }
    })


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


@router.post("/{document_id}/versions/{version_id}/restore")
async def restore_document_version(
    document_id: int,
    version_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    恢复到指定版本

    将指定版本的文件恢复为当前版本，并创建新的版本记录。
    需要：文档上传者、项目管理员或超级管理员权限。
    """
    user_id = current_user["user_id"]

    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    version = db.query(DocumentVersion).filter(
        DocumentVersion.id == version_id,
        DocumentVersion.document_id == document_id
    ).first()
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="版本不存在"
        )

    # 权限检查
    can_restore = (
        is_super_admin(current_user) or
        document.created_by == user_id
    )
    if not can_restore:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    # 验证版本文件存在
    if not version.file_path or not os.path.exists(version.file_path):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="版本文件不存在，无法恢复"
        )

    # 计算新版本号
    latest_version = db.query(DocumentVersion).filter(
        DocumentVersion.document_id == document_id
    ).order_by(DocumentVersion.created_at.desc()).first()

    if latest_version:
        version_parts = latest_version.version.split('.')
        version_parts[-1] = str(int(version_parts[-1]) + 1)
        new_version = ".".join(version_parts)
    else:
        new_version = "1.1"

    # 创建恢复版本记录
    restore_version = DocumentVersion(
        document_id=document_id,
        version=new_version,
        file_path=version.file_path,
        file_size=version.file_size,
        change_log=f"恢复到版本 {version.version}",
        created_by=user_id
    )
    db.add(restore_version)

    # 更新文档主记录
    document.version = new_version
    document.file_path = version.file_path
    document.file_size = version.file_size
    document.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(restore_version)

    return success({
        "message": f"已恢复到版本 {version.version}",
        "new_version": new_version,
        "version_id": restore_version.id
    })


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
