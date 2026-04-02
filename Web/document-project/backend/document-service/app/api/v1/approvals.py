"""
审批流程 API
支持文档提交、审批、驳回、重新提交等完整审批生命周期
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, ConfigDict
from datetime import datetime, timezone

from app.database import get_db
from app.core.deps import (
    get_current_user,
    get_current_user_id,
    require_super_admin,
    require_project_admin,
    require_project_admin_or_super,
    is_project_admin_or_higher,
    is_super_admin_or_higher,
    require_project_access,
)
from app.models import Document, Folder, ApprovalRecord, Project, ProjectMember
from app.services.notification import NotificationService
from app.services import adjust_folder_counts, invalidate_statistics_cache, transition_document_status
from app.services.audit import write_operation_log

router = APIRouter()


# =====================================================
# Pydantic Schemas
# =====================================================

class SubmitRequest(BaseModel):
    """提交审批请求"""
    folder_id: int
    description: Optional[str] = None


class ApproveRequest(BaseModel):
    """审批通过请求"""
    reason: Optional[str] = None


class RejectRequest(BaseModel):
    """驳回请求"""
    reason: str


class ResubmitRequest(BaseModel):
    """重新提交请求"""
    reason: Optional[str] = None


class ApprovalRecordResponse(BaseModel):
    """审批记录响应"""
    id: int
    document_id: int
    approver_id: int
    action: str
    reason: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentApprovalStatusResponse(BaseModel):
    """文档审批状态响应"""
    id: int
    title: str
    status: str
    folder_id: Optional[int]
    folder_name: Optional[str]
    project_id: Optional[int]
    project_name: Optional[str]
    created_by: int
    created_at: datetime
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    current_version: str


# =====================================================
# 提交审批 API
# =====================================================

@router.post("/documents/{document_id}/submit", status_code=status.HTTP_200_OK)
async def submit_document_for_approval(
    document_id: int,
    request: SubmitRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    提交文档进行审批

    Args:
        document_id: 文档ID
        request: 提交请求，包含folder_id
        db: 数据库会话
        current_user: 当前用户

    Returns:
        成功消息
    """
    user_id = current_user.get("user_id")

    # 获取文档
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    # 检查文档所有权
    if document.created_by != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只能提交自己创建的文档"
        )

    # 检查文档当前状态
    if document.status not in ["draft", "rejected"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文档当前状态为 {document.status}，无法提交审批"
        )

    # 验证文件夹存在且属于正确项目
    folder = db.query(Folder).filter(Folder.id == request.folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 检查用户对项目的访问权限
    require_project_access(user_id, folder.project_id, db, current_user)

    # 检查文件夹容量
    if folder.current_total_count >= folder.cap_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件夹已达到容量上限"
        )

    # 更新文档
    original_status = document.status
    original_folder_id = document.folder_id
    document.folder_id = request.folder_id
    document.project_id = folder.project_id
    transition_document_status(db, document, "pending_approval")

    # 创建审批记录
    approval_record = ApprovalRecord(
        document_id=document_id,
        approver_id=user_id,
        action="submit" if original_status == "draft" else "resubmit",
        reason=request.description
    )
    db.add(approval_record)

    # 更新文件夹统计（仅在首次绑定或切换文件夹时调整）
    if original_folder_id != request.folder_id:
        adjust_folder_counts(db, original_folder_id, total_delta=-1 if original_folder_id else 0)
        adjust_folder_counts(db, request.folder_id, total_delta=1)

    db.commit()
    invalidate_statistics_cache()

    admin_ids = [
        member.user_id for member in db.query(ProjectMember).filter(
            ProjectMember.project_id == folder.project_id,
            ProjectMember.role == "admin"
        ).all()
        if member.user_id != user_id
    ]
    if admin_ids:
        await NotificationService.send_submit_notification(
            db,
            admin_ids,
            document_id=document_id,
            document_title=document.title,
            submitter_name=current_user.get("nickname") or current_user.get("username", "用户")
        )

    write_operation_log(
        db,
        operation="document_submit",
        current_user=current_user,
        project_id=folder.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={
            "folder_id": request.folder_id,
            "action": "submit" if original_status == "draft" else "resubmit",
        },
        status_code=status.HTTP_200_OK,
    )

    return {
        "message": "文档已提交审批",
        "document_id": document_id,
        "status": "pending_approval"
    }


# =====================================================
# 审批文档 API
# =====================================================

@router.post("/documents/{document_id}/approve", status_code=status.HTTP_200_OK)
async def approve_document(
    document_id: int,
    request: ApproveRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    审批通过文档

    需要项目管理员或更高权限
    """
    user_id = current_user.get("user_id")

    # 获取文档
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    # 检查文档状态
    if document.status != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文档不在待审批状态"
        )

    # 检查权限：项目管理员及以上才能审批
    if document.project_id:
        require_project_admin_or_super(user_id, document.project_id, db, current_user)
    else:
        # 没有项目的文档需要超级管理员审批
        if not is_super_admin_or_higher(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要超级管理员权限"
            )

    # 更新文档状态
    transition_document_status(db, document, "approved")
    document.approved_by = user_id
    document.approved_at = datetime.now(timezone.utc)

    # 创建审批记录
    approval_record = ApprovalRecord(
        document_id=document_id,
        approver_id=user_id,
        action="approve",
        reason=request.reason
    )
    db.add(approval_record)

    db.commit()
    invalidate_statistics_cache()

    await NotificationService.send_approval_notification(
        db,
        user_id=document.created_by,
        document_id=document.id,
        document_title=document.title,
        action="approve",
        reason=request.reason,
        approver_name=current_user.get("nickname") or current_user.get("username")
    )

    write_operation_log(
        db,
        operation="document_approve",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={"reason": request.reason},
        status_code=status.HTTP_200_OK,
    )

    return {
        "message": "文档审批通过",
        "document_id": document_id,
        "status": "approved",
        "approved_at": document.approved_at.isoformat()
    }


@router.post("/documents/{document_id}/reject", status_code=status.HTTP_200_OK)
async def reject_document(
    document_id: int,
    request: RejectRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    驳回文档

    需要项目管理员或更高权限，必须提供驳回原因
    """
    user_id = current_user.get("user_id")

    # 获取文档
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    # 检查文档状态
    if document.status != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文档不在待审批状态"
        )

    # 检查权限
    if document.project_id:
        require_project_admin_or_super(user_id, document.project_id, db, current_user)
    else:
        if not is_super_admin_or_higher(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要超级管理员权限"
            )

    # 更新文档状态
    transition_document_status(db, document, "rejected")

    # 创建审批记录
    approval_record = ApprovalRecord(
        document_id=document_id,
        approver_id=user_id,
        action="reject",
        reason=request.reason
    )
    db.add(approval_record)

    db.commit()
    invalidate_statistics_cache()

    await NotificationService.send_approval_notification(
        db,
        user_id=document.created_by,
        document_id=document.id,
        document_title=document.title,
        action="reject",
        reason=request.reason,
        approver_name=current_user.get("nickname") or current_user.get("username")
    )

    write_operation_log(
        db,
        operation="document_reject",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={"reason": request.reason},
        status_code=status.HTTP_200_OK,
    )

    return {
        "message": "文档已驳回",
        "document_id": document_id,
        "status": "rejected"
    }


# =====================================================
# 重新提交 API
# =====================================================

@router.post("/documents/{document_id}/resubmit", status_code=status.HTTP_200_OK)
async def resubmit_document(
    document_id: int,
    request: ResubmitRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    重新提交被驳回的文档

    只有文档创建者可以重新提交
    """
    user_id = current_user.get("user_id")

    # 获取文档
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    # 检查文档所有权
    if document.created_by != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只能重新提交自己创建的文档"
        )

    # 检查文档状态
    if document.status != "rejected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="只能重新提交被驳回的文档"
        )

    if not document.project_id or not document.folder_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文档未绑定项目或文件夹，无法重新提交"
        )

    require_project_access(user_id, document.project_id, db, current_user)

    # 更新文档状态
    transition_document_status(db, document, "pending_approval")

    # 创建审批记录
    approval_record = ApprovalRecord(
        document_id=document_id,
        approver_id=user_id,
        action="resubmit",
        reason=request.reason
    )
    db.add(approval_record)

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="document_resubmit",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={"reason": request.reason},
        status_code=status.HTTP_200_OK,
    )

    return {
        "message": "文档已重新提交",
        "document_id": document_id,
        "status": "pending_approval"
    }


# =====================================================
# 审批历史 API
# =====================================================

@router.get("/documents/{document_id}/history", response_model=List[ApprovalRecordResponse])
async def get_approval_history(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取文档审批历史

    有项目访问权限的用户可以查看
    """
    user_id = current_user.get("user_id")

    # 获取文档
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )

    # 检查项目访问权限
    if document.project_id:
        require_project_access(user_id, document.project_id, db, current_user)

    # 获取审批记录
    records = db.query(ApprovalRecord).filter(
        ApprovalRecord.document_id == document_id
    ).order_by(ApprovalRecord.created_at.desc(), ApprovalRecord.id.desc()).all()

    return [ApprovalRecordResponse.from_orm(r) for r in records]


# =====================================================
# 待审批列表 API
# =====================================================

@router.get("/pending")
async def get_pending_approvals(
    project_id: Optional[int] = None,
    folder_id: Optional[int] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取待审批文档列表

    项目管理员/超级管理员可以查看
    """
    user_id = current_user.get("user_id")

    # 构建基础查询
    query = db.query(Document).filter(Document.status == "pending_approval")

    # 按项目过滤
    if project_id:
        query = query.filter(Document.project_id == project_id)
        require_project_access(user_id, project_id, db, current_user)

    # 按文件夹过滤
    if folder_id:
        query = query.filter(Document.folder_id == folder_id)

    # 权限过滤：项目管理员看自己项目的，超级管理员看全部
    if not is_super_admin_or_higher(current_user):
        # 获取用户作为管理员的项目列表
        admin_project_ids = [
            m.project_id for m in db.query(ProjectMember).filter(
                ProjectMember.user_id == user_id,
                ProjectMember.role == "admin"
            ).all()
        ]
        if admin_project_ids:
            query = query.filter(Document.project_id.in_(admin_project_ids))
        else:
            # 如果不是任何项目管理员，返回空
            return {"items": [], "total": 0, "page": page, "page_size": page_size}

    # 排序和分页
    total = query.count()
    documents = query.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    # 构建响应
    items = []
    for doc in documents:
        folder_name = None
        if doc.folder_id:
            folder = db.query(Folder).filter(Folder.id == doc.folder_id).first()
            folder_name = folder.name if folder else None

        project_name = None
        if doc.project_id:
            project = db.query(Project).filter(Project.id == doc.project_id).first()
            project_name = project.name if project else None

        items.append({
            "id": doc.id,
            "title": doc.title,
            "status": doc.status,
            "folder_id": doc.folder_id,
            "folder_name": folder_name,
            "project_id": doc.project_id,
            "project_name": project_name,
            "created_by": doc.created_by,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
            "file_name": doc.file_name,
            "file_type": doc.file_type
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }


# =====================================================
# 我提交的文档 API
# =====================================================

@router.get("/my-submissions")
async def get_my_submissions(
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取当前用户提交的文档列表

    可按状态过滤
    """
    user_id = current_user.get("user_id")

    # 构建查询
    query = db.query(Document).filter(Document.created_by == user_id)

    # 状态过滤
    if status_filter:
        valid_statuses = ["draft", "pending_approval", "approved", "rejected"]
        if status_filter not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无效的状态值，有效值: {valid_statuses}"
            )
        query = query.filter(Document.status == status_filter)

    # 排序和分页
    total = query.count()
    documents = query.order_by(Document.updated_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    # 构建响应
    items = []
    for doc in documents:
        folder_name = None
        if doc.folder_id:
            folder = db.query(Folder).filter(Folder.id == doc.folder_id).first()
            folder_name = folder.name if folder else None

        project_name = None
        if doc.project_id:
            project = db.query(Project).filter(Project.id == doc.project_id).first()
            project_name = project.name if project else None

        items.append({
            "id": doc.id,
            "title": doc.title,
            "status": doc.status,
            "folder_id": doc.folder_id,
            "folder_name": folder_name,
            "project_id": doc.project_id,
            "project_name": project_name,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
            "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
            "approved_at": doc.approved_at.isoformat() if doc.approved_at else None,
            "file_name": doc.file_name
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }
