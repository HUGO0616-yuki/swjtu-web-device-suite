"""
文档预览 API
支持 PDF、图片、Markdown 直接预览
支持 Word 转 PDF 后预览 (需安装 LibreOffice)
支持 CAD 文件转图片预览 (需安装 DWGDirect/libredwg)
"""
import logging
import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, is_project_admin, is_project_member, is_super_admin
from app.core.response import success
from app.database import get_db
from app.models import Document
from app.services.audit import write_operation_log
from app.services.preview import preview_service

router = APIRouter()
logger = logging.getLogger(__name__)


def _can_preview_document(document: Document, current_user: dict, db: Session) -> bool:
    user_id = current_user["user_id"]

    if is_super_admin(current_user):
        return True

    if document.created_by == user_id:
        return True

    if document.project_id and is_project_admin(user_id, document.project_id, db):
        return True

    return document.status == "approved"


def _ensure_preview_access(document: Document, current_user: dict, db: Session) -> None:
    if document.project_id:
        if not is_project_member(current_user["user_id"], document.project_id, db) and not is_super_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此文档"
            )
    elif not is_super_admin(current_user) and document.created_by != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此文档"
        )

    if not _can_preview_document(document, current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权预览此文档"
        )


def _increment_view_count(document: Document, db: Session) -> None:
    document.view_count = (document.view_count or 0) + 1
    db.commit()


def _record_preview_access(
    document: Document,
    db: Session,
    current_user: dict,
    preview_kind: str,
) -> None:
    _increment_view_count(document, db)
    write_operation_log(
        db,
        operation="document_preview",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={
            "file_name": document.file_name,
            "preview_kind": preview_kind,
        },
        status_code=status.HTTP_200_OK,
    )


@router.get("/{document_id}/info")
async def get_preview_info(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取文档预览信息

    返回文档是否可以预览， 以及预览类型
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    _ensure_preview_access(document, current_user, db)

    # 检查文件是否存在
    if not document.file_path or not os.path.exists(document.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在"
        )

    mime_type = document.file_type or "application/octet-stream"
    preview_type = preview_service.get_preview_type(document.file_path, mime_type)

    return success({
        "document_id": document_id,
        "title": document.title,
        "file_name": document.file_name,
        "file_type": mime_type,
        "file_size": document.file_size,
        "preview_type": preview_type,
        "can_preview": preview_type is not None
    })


@router.get("/{document_id}/content")
async def get_preview_content(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取文档预览内容

    对于 PDF 和图片，直接返回文件流
    对于 Markdown,返回文本内容
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    _ensure_preview_access(document, current_user, db)

    # 检查文件是否存在
    if not document.file_path or not os.path.exists(document.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在"
        )

    mime_type = document.file_type or "application/octet-stream"

    # Markdown 文件 - 返回纯文本内容
    if mime_type in ["text/markdown", "text/x-markdown"] or document.file_name.endswith('.md'):
        with open(document.file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        _record_preview_access(document, db, current_user, "markdown")
        return PlainTextResponse(content=content, media_type="text/markdown")

    # 纯文本文件 - 返回文本内容
    if preview_service.is_text_file(document.file_path, mime_type):
        with open(document.file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        _record_preview_access(document, db, current_user, "text")
        return PlainTextResponse(content=content, media_type="text/plain")

    # 直接预览的文件类型
    if preview_service.can_preview_direct(mime_type):
        file_size = os.path.getsize(document.file_path)
        _record_preview_access(document, db, current_user, "direct")

        def iterfile():
            with open(document.file_path, mode="rb") as file_like:
                yield from file_like

        return StreamingResponse(
            content=iterfile(),
            media_type=mime_type,
            headers={"Content-Length": str(file_size)}
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="此文件类型不支持预览"
    )


@router.get("/{document_id}/convert")
async def get_converted_preview(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取转换后的预览内容

    将 Word 转换为 PDF, CAD 转换为图片
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    _ensure_preview_access(document, current_user, db)

    # 检查文件是否存在
    if not document.file_path or not os.path.exists(document.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在"
        )

    mime_type = document.file_type or "application/octet-stream"

    # Word 文档转 PDF
    if preview_service.is_word_document(mime_type):
        converted_path = await preview_service.convert_word_to_pdf(document.file_path)
        if converted_path and os.path.exists(converted_path):
            file_size = os.path.getsize(converted_path)
            _record_preview_access(document, db, current_user, "word")

            def iterfile():
                with open(converted_path, mode="rb") as file_like:
                    yield from file_like

            return StreamingResponse(
                content=iterfile(),
                media_type="application/pdf",
                headers={"Content-Length": str(file_size)}
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Word转PDF功能暂不可用， 请安装LibreOffice"
            )

    # CAD 文件转图片
    if preview_service.is_cad_file(document.file_path):
        converted_path = await preview_service.convert_cad_to_image(document.file_path)
        if converted_path and os.path.exists(converted_path):
            file_size = os.path.getsize(converted_path)
            _record_preview_access(document, db, current_user, "cad")

            def iterfile():
                with open(converted_path, mode="rb") as file_like:
                    yield from file_like

            return StreamingResponse(
                content=iterfile(),
                media_type="image/png",
                headers={"Content-Length": str(file_size)}
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="CAD预览功能暂不可用， 请安装DWGDirect或libredwg"
            )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="此文件类型不支持转换预览"
    )
