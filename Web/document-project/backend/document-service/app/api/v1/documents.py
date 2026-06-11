"""
文档CRUD API
"""
import logging
import io
import zipfile
from datetime import datetime

from fastapi import APIRouter, Depends, Query, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional, List
from pydantic import BaseModel
import os

from app.database import get_db
from app.core.request_context import get_request_context
from app.core.deps import (
    auth_client,
    get_current_user,
    require_project_access,
    is_super_admin,
    is_project_admin,
)
from app.models import (
    Document,
    DocumentFavorite,
    DocumentDownload,
    ProjectMember,
    DocumentFieldValue,
    TemplateField,
    Project,
    DocumentTemplate,
    ApprovalRecord,
    DocumentView,
    StorageDisk,
)
from app.schemas import DocumentResponse
from app.services.notification import NotificationService
from app.services import (
    adjust_disk_usage_in_session,
    adjust_folder_counts,
    finalize_staged_file,
    invalidate_statistics_cache,
    restore_staged_file,
    stage_file_for_removal,
)
from app.services.audit import write_operation_log
from app.core.response import success, error, paginated, ErrorCode


logger = logging.getLogger(__name__)

router = APIRouter()


class DocumentUpdatePayload(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category_id: Optional[int] = None
    project_id: Optional[int] = None
    cloud_url: Optional[str] = None


def _normalize_status_filter(status_filter: Optional[str]) -> Optional[str]:
    return status_filter


def _prefetch_lookups(documents: list[Document], db: Session) -> dict:
    """Batch-prefetch related entities to avoid N+1 queries."""
    project_ids = {d.project_id for d in documents if d.project_id}
    template_ids = {d.template_id for d in documents if d.template_id}
    disk_ids = {d.backup_disk_id for d in documents if d.backup_disk_id}

    projects = db.query(Project.id, Project.name).filter(Project.id.in_(project_ids)).all() if project_ids else []
    templates = db.query(DocumentTemplate.id, DocumentTemplate.name).filter(DocumentTemplate.id.in_(template_ids)).all() if template_ids else []
    disks = db.query(StorageDisk.id, StorageDisk.name).filter(StorageDisk.id.in_(disk_ids)).all() if disk_ids else []

    return {
        "projects": {r[0]: r[1] for r in projects},
        "templates": {r[0]: r[1] for r in templates},
        "disks": {r[0]: r[1] for r in disks},
    }


def _serialize_document(document: Document, db: Session, lookups: dict | None = None) -> dict:
    payload = DocumentResponse.model_validate(document).model_dump()

    if lookups is not None:
        project_name = lookups["projects"].get(document.project_id) if document.project_id else None
        template_name = lookups["templates"].get(document.template_id) if document.template_id else None
        backup_disk_name = lookups["disks"].get(document.backup_disk_id) if document.backup_disk_id else None
    else:
        project_name = None
        if document.project_id:
            project = db.query(Project).filter(Project.id == document.project_id).first()
            project_name = project.name if project else None

        template_name = None
        if document.template_id:
            template = db.query(DocumentTemplate).filter(DocumentTemplate.id == document.template_id).first()
            template_name = template.name if template else None

        backup_disk_name = None
        if document.backup_disk_id:
            backup_disk = db.query(StorageDisk).filter(StorageDisk.id == document.backup_disk_id).first()
            backup_disk_name = backup_disk.name if backup_disk else None

    payload.update({
        "project_name": project_name,
        "template_name": template_name,
        "backup_disk_name": backup_disk_name,
        "upload_time": document.created_at.isoformat() if document.created_at else None,
    })

    return payload


def _get_admin_project_ids(user_id: int, db: Session) -> set[int]:
    rows = db.query(ProjectMember.project_id).filter(
        ProjectMember.user_id == user_id,
        ProjectMember.role == "admin"
    ).all()
    return {project_id for project_id, in rows}


def _can_manage_project_documents(current_user: dict, user_id: int, project_id: Optional[int], db: Session) -> bool:
    if is_super_admin(current_user):
        return True
    if not project_id:
        return False
    return is_project_admin(user_id, project_id, db)


def _can_view_document(document: Document, current_user: dict, db: Session) -> bool:
    user_id = current_user["user_id"]

    if is_super_admin(current_user):
        return True

    if document.created_by == user_id:
        return True

    if document.project_id and is_project_admin(user_id, document.project_id, db):
        return True

    return document.status == "approved"


@router.get("/my")
async def get_my_documents(
    project_id: Optional[int] = Query(None, description="项目ID过滤"),
    status_filter: Optional[str] = Query(None, alias="status", description="状态过滤"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取当前用户上传的文档"""
    user_id = current_user["user_id"]
    query = db.query(Document).filter(Document.created_by == user_id)

    if project_id:
        query = query.filter(Document.project_id == project_id)
    if status_filter:
        query = query.filter(Document.status == status_filter)
    if keyword:
        query = query.filter(
            or_(Document.title.contains(keyword), Document.description.contains(keyword))
        )

    total = query.count()
    docs = query.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    lookups = _prefetch_lookups(docs, db)
    items = [_serialize_document(d, db, lookups) for d in docs]
    return paginated(items, total, page, page_size)


@router.get("")
async def get_documents(
    project_id: Optional[int] = Query(None, description="项目ID过滤"),
    folder_id: Optional[int] = Query(None, description="文件夹ID过滤"),
    category_id: Optional[int] = Query(None, description="分类ID过滤"),
    status_filter: Optional[str] = Query(None, alias="status", description="状态过滤 (draft/pending_approval/approved/rejected)"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    file_type: Optional[str] = Query(None, description="文件类型过滤 (pdf/doc/xls/img/zip/other)"),
    uploader: Optional[str] = Query(None, description="上传者用户名"),
    date_from: Optional[str] = Query(None, description="起始日期 (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    sort_by: Optional[str] = Query("created_at", description="排序字段 (created_at/title/file_size/download_count)"),
    sort_order: Optional[str] = Query("desc", description="排序方向 (asc/desc)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取文档列表

    可见性规则:
    - 超级管理员：可以看到所有文档
    - 项目管理员：可以看到项目内所有状态的文档
    - 普通成员：只能看到已审批(approved)的文档
    """
    user_id = current_user["user_id"]
    status_filter = _normalize_status_filter(status_filter)
    query = db.query(Document)

    # 项目过滤
    if project_id:
        # 检查项目访问权限
        require_project_access(user_id, project_id, db, current_user)
        query = query.filter(Document.project_id == project_id)

        if not _can_manage_project_documents(current_user, user_id, project_id, db):
            query = query.filter(
                or_(
                    Document.status == "approved",
                    Document.created_by == user_id
                )
            )
    else:
        # 非超级管理员只能看到自己参与项目的文档
        if not is_super_admin(current_user):
            member_project_ids = db.query(ProjectMember.project_id).filter(
                ProjectMember.user_id == user_id
            ).subquery()
            query = query.filter(Document.project_id.in_(member_project_ids))

            admin_project_ids = _get_admin_project_ids(user_id, db)
            if admin_project_ids:
                query = query.filter(
                    or_(
                        Document.project_id.in_(admin_project_ids),
                        Document.status == "approved",
                        Document.created_by == user_id
                    )
                )
            else:
                query = query.filter(
                    or_(
                        Document.status == "approved",
                        Document.created_by == user_id
                    )
                )

    # 文件夹过滤
    if folder_id:
        query = query.filter(Document.folder_id == folder_id)

    # 分类过滤
    if category_id:
        query = query.filter(Document.category_id == category_id)

    # 状态过滤
    if status_filter:
        query = query.filter(Document.status == status_filter)

    # 关键词搜索
    if keyword:
        query = query.filter(
            or_(
                Document.title.contains(keyword),
                Document.description.contains(keyword),
            )
        )

    # 文件类型过滤
    if file_type:
        type_map = {
            "pdf": [".pdf"],
            "doc": [".doc", ".docx"],
            "xls": [".xls", ".xlsx"],
            "ppt": [".ppt", ".pptx"],
            "img": [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp"],
            "zip": [".zip", ".rar", ".7z", ".tar", ".gz"],
            "video": [".mp4", ".mov", ".avi", ".mkv", ".webm"],
            "cad": [".dwg", ".dxf", ".step", ".stp"],
        }
        exts = type_map.get(file_type, [f".{file_type}"])
        conditions = [Document.file_name.endswith(ext) for ext in exts]
        query = query.filter(or_(*conditions))

    # 上传者过滤（通过 created_by 用户ID匹配）
    if uploader:
        try:
            uploader_id = int(uploader)
            query = query.filter(Document.created_by == uploader_id)
        except (ValueError, TypeError):
            pass

    # 日期范围过滤
    if date_from:
        try:
            from_dt = datetime.strptime(date_from, "%Y-%m-%d")
            query = query.filter(Document.created_at >= from_dt)
        except ValueError:
            pass
    if date_to:
        try:
            to_dt = datetime.strptime(date_to, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            query = query.filter(Document.created_at <= to_dt)
        except ValueError:
            pass

    # 统计总数
    total = query.count()

    # 排序
    sort_field_map = {
        "created_at": Document.created_at,
        "title": Document.title,
        "file_size": Document.file_size,
        "download_count": Document.download_count,
    }
    sort_field = sort_field_map.get(sort_by, Document.created_at)
    if sort_order == "asc":
        query = query.order_by(sort_field.asc())
    else:
        query = query.order_by(sort_field.desc())

    # 分页
    documents = query.offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    lookups = _prefetch_lookups(documents, db)

    items = [_serialize_document(document, db, lookups) for document in documents]
    return paginated(items, total, page, page_size)


class BatchDownloadRequest(BaseModel):
    document_ids: List[int]


@router.post("/batch-download")
async def batch_download_documents(
    payload: BatchDownloadRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    批量下载文档（ZIP打包）

    需要：超级管理员或项目成员权限
    """
    user_id = current_user["user_id"]
    document_ids = payload.document_ids

    if not document_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请选择至少一个文档"
        )

    if len(document_ids) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="单次最多下载100个文档"
        )

    documents = db.query(Document).filter(Document.id.in_(document_ids)).all()
    if not documents:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到指定文档"
        )

    # 权限检查：验证每个文档的访问权限
    for doc in documents:
        if doc.project_id:
            require_project_access(user_id, doc.project_id, db, current_user)
        elif not is_super_admin(current_user) and doc.created_by != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无权下载文档: {doc.title}"
            )

    # 创建 ZIP 文件
    memory_buffer = io.BytesIO()
    with zipfile.ZipFile(memory_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for doc in documents:
            if doc.file_path and os.path.exists(doc.file_path):
                safe_name = os.path.basename(doc.file_name or doc.file_path)
                # 处理重名文件
                arcname = safe_name
                counter = 1
                while arcname in zf.namelist():
                    name, ext = os.path.splitext(safe_name)
                    arcname = f"{name}_{counter}{ext}"
                    counter += 1
                zf.write(doc.file_path, arcname)

    memory_buffer.seek(0)

    write_operation_log(
        db,
        operation="document_batch_download",
        current_user=current_user,
        resource_type="document",
        resource_id=0,
        resource_name=f"批量下载{len(documents)}个文档",
        details={"document_ids": document_ids, "count": len(documents)},
        status_code=status.HTTP_200_OK,
    )

    return StreamingResponse(
        memory_buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition": "attachment; filename=documents_batch.zip"
        }
    )


@router.get("/{document_id:int}")
async def get_document(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取文档详情

    需要：超级管理员或项目成员权限
    """
    user_id = current_user["user_id"]

    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查项目访问权限
    if document.project_id:
        require_project_access(user_id, document.project_id, db, current_user)
    elif not is_super_admin(current_user) and document.created_by != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    if not _can_view_document(document, current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    # 获取模板字段值
    field_values = []
    if document.project_id:
        field_values = db.query(DocumentFieldValue).filter(
            DocumentFieldValue.document_id == document_id
        ).all()

        # Batch-load template fields to avoid N+1
        if field_values:
            field_ids = [fv.field_id for fv in field_values]
            fields = db.query(TemplateField).filter(
                TemplateField.id.in_(field_ids)
            ).all()
            field_map = {f.id: f for f in fields}
            for fv in field_values:
                field = field_map.get(fv.field_id)
                if field:
                    fv.field_name = field.field_name
                    fv.field_type = field.field_type

    uploader_name = None
    uploader_info = await auth_client.get_user(document.created_by)
    if uploader_info:
        uploader_name = uploader_info.get("nickname") or uploader_info.get("username")
    request_context = get_request_context()

    db.add(DocumentView(
        document_id=document.id,
        user_id=user_id,
        ip_address=request_context.get("ip_address"),
    ))
    db.commit()
    write_operation_log(
        db,
        operation="document_view",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={"file_name": document.file_name},
        status_code=status.HTTP_200_OK,
    )

    return success({
        **_serialize_document(document, db),
        "can_approve": _can_manage_project_documents(current_user, user_id, document.project_id, db),
        "uploader_name": uploader_name,
        "field_values": [
            {
                "field_id": fv.field_id,
                "field_name": getattr(fv, 'field_name', ''),
                "field_type": getattr(fv, 'field_type', ''),
                "value": fv.value
            }
            for fv in field_values
        ]
    })


@router.get("/{document_id:int}/download")
async def download_document(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    下载文档

    需要：超级管理员或项目成员权限
    """
    from fastapi.responses import FileResponse
    from pathlib import Path

    user_id = current_user["user_id"]

    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查项目访问权限
    if document.project_id:
        require_project_access(user_id, document.project_id, db, current_user)
    elif not is_super_admin(current_user) and document.created_by != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    if not _can_view_document(document, current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    # 检查文件是否存在
    if not os.path.exists(document.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在"
        )
    request_context = get_request_context()

    db.add(DocumentDownload(
        document_id=document.id,
        user_id=user_id,
        ip_address=request_context.get("ip_address"),
        user_agent=request_context.get("user_agent"),
    ))
    db.commit()
    write_operation_log(
        db,
        operation="document_download",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={"file_name": document.file_name},
        status_code=status.HTTP_200_OK,
    )

    # 清理文件名：移除路径分隔符、空字节等危险字符，防止路径遍历
    safe_filename = Path(document.file_name).name.replace("\x00", "")

    return FileResponse(
        path=document.file_path,
        filename=safe_filename,
        media_type="application/octet-stream"
    )


@router.put("/{document_id:int}")
async def update_document(
    document_id: int,
    payload: DocumentUpdatePayload,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新文档元信息
    """
    user_id = current_user["user_id"]

    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    can_update = is_super_admin(current_user) or document.created_by == user_id
    if not can_update:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    if payload.project_id is not None:
        require_project_access(user_id, payload.project_id, db, current_user)
        document.project_id = payload.project_id

    if payload.title is not None:
        document.title = payload.title
    if payload.description is not None:
        document.description = payload.description
    if payload.category_id is not None:
        document.category_id = payload.category_id
    if payload.cloud_url is not None:
        document.cloud_url = payload.cloud_url

    db.commit()
    db.refresh(document)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="document_update",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details=payload.model_dump(exclude_none=True),
        status_code=status.HTTP_200_OK,
    )

    return success(DocumentResponse.model_validate(document).model_dump())


@router.post("/{document_id:int}/submit")
async def submit_document_for_approval(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    提交文档审批
    """
    user_id = current_user["user_id"]
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    can_submit = is_super_admin(current_user) or document.created_by == user_id
    if not can_submit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    if document.status == "pending_approval":
        return success({"message": "文档已处于待审批状态", "document_id": document_id})

    if document.status not in {"draft", "rejected"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    if not document.project_id or not document.folder_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文档未分配项目或文件夹，无法提交审批"
        )

    require_project_access(user_id, document.project_id, db, current_user)

    action = "resubmit" if document.status == "rejected" else "submit"
    document.status = "pending_approval"
    db.add(ApprovalRecord(
        document_id=document_id,
        approver_id=user_id,
        action=action
    ))

    db.commit()
    invalidate_statistics_cache()

    admin_ids = [
        member.user_id for member in db.query(ProjectMember).filter(
            ProjectMember.project_id == document.project_id,
            ProjectMember.role == "admin"
        ).all()
        if member.user_id != user_id
    ]
    if admin_ids:
        await NotificationService.send_submit_notification(
            db,
            admin_ids,
            document_id=document.id,
            document_title=document.title,
            submitter_name=current_user.get("nickname") or current_user.get("username", "用户")
        )

    write_operation_log(
        db,
        operation="document_submit",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={"action": action},
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "文档已提交审批",
        "document_id": document_id,
        "status": document.status
    })


@router.delete("/{document_id:int}")
async def delete_document(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    删除文档

    权限：
    - 超级管理员：可删除任意文档
    - 项目管理员：可删除自己管理项目中的文档
    - 上传者：可删除自己的文档
    """
    user_id = current_user["user_id"]

    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    can_delete = (
        is_super_admin(current_user) or
        (document.created_by == user_id and document.status == "draft") or
        (document.project_id is not None and is_project_admin(user_id, document.project_id, db))
    )
    if not can_delete:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    # 删除文件
    file_size = document.file_size or 0
    project_id = document.project_id
    file_path = document.file_path
    folder_id = document.folder_id
    was_approved = document.status == "approved"
    document_title = document.title
    document_file_name = document.file_name
    backup_records = list(document.backup_records)
    staged_files: list[tuple[str, str]] = []

    try:
        staged_primary = stage_file_for_removal(file_path)
        if staged_primary:
            staged_files.append((file_path, staged_primary))

        for record in backup_records:
            staged_backup = stage_file_for_removal(record.backup_path)
            if staged_backup:
                staged_files.append((record.backup_path, staged_backup))

        if project_id:
            project = db.query(Project).filter(Project.id == project_id).first()
            if project:
                adjust_disk_usage_in_session(db, project.storage_disk_id, -file_size)

        adjust_folder_counts(
            db,
            folder_id,
            total_delta=-1,
            approved_delta=-1 if was_approved else 0
        )

        for record in backup_records:
            adjust_disk_usage_in_session(db, record.backup_disk_id, -(record.file_size or 0))

        db.delete(document)
        db.commit()
        invalidate_statistics_cache()
    except Exception as exc:
        db.rollback()
        for original_path, staged_path in reversed(staged_files):
            restore_staged_file(original_path, staged_path)
        logger.error(f"删除文档失败 [document_id={document_id}]: {str(exc)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="删除文档失败，请稍后重试"
        ) from exc

    for _, staged_path in staged_files:
        finalize_staged_file(staged_path)

    write_operation_log(
        db,
        operation="document_delete",
        current_user=current_user,
        project_id=project_id,
        resource_type="document",
        resource_id=document_id,
        resource_name=document_title,
        details={
            "file_name": document_file_name,
            "file_size": file_size,
            "backup_records_removed": len(backup_records),
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "文档已删除",
        "document_id": document_id
    })


@router.delete("/{document_id:int}/favorite")
async def unfavorite_document(
    document_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    取消收藏文档
    """
    favorite = db.query(DocumentFavorite).filter(
        DocumentFavorite.document_id == document_id,
        DocumentFavorite.user_id == current_user["user_id"]
    ).first()

    if not favorite:
        return success({
            "message": "收藏不存在",
            "is_favorite": False
        })

    db.delete(favorite)
    db.commit()

    return success({
        "message": "已取消收藏",
        "is_favorite": False
    })
