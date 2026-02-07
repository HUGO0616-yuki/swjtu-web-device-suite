"""
审批流程API
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.core.deps import get_current_user, get_current_user_id, require_admin
from app.models.document import Document, DocumentApproval
from app.models.category import DocumentCategory

router = APIRouter()


@router.get("/pending", response_model=List[dict])
async def get_pending_approvals(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取待审批列表"""
    query = db.query(DocumentApproval).filter(
        DocumentApproval.status == "pending"
    ).order_by(DocumentApproval.created_at.desc())

    total = query.count()
    approvals = query.offset((page - 1) * page_size).limit(page_size).all()

    results = []
    for approval in approvals:
        doc = db.query(Document).filter(Document.id == approval.document_id).first()
        if doc:
            results.append({
                "id": approval.id,
                "document_id": doc.id,
                "document_title": doc.title,
                "applicant_id": approval.applicant_id,
                "submitted_at": approval.created_at,
                "category_id": doc.category_id
            })

    return results


@router.post("/{approval_id}/approve")
async def approve_document(
    approval_id: int,
    comment: str = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """批准文档"""
    approval = db.query(DocumentApproval).filter(
        DocumentApproval.id == approval_id,
        DocumentApproval.status == "pending"
    ).first()

    if not approval:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="审批记录不存在")

    # 更新审批状态
    approval.status = "approved"
    approval.approver_id = current_user_id
    approval.comment = comment

    # 更新文档状态
    document = db.query(Document).filter(Document.id == approval.document_id).first()
    if document:
        document.status = "published"
        document.approved_by = current_user_id

    db.commit()

    return {"message": "Document approved successfully", "document_id": document.id}


@router.post("/{approval_id}/reject")
async def reject_document(
    approval_id: int,
    comment: str = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """驳回文档"""
    approval = db.query(DocumentApproval).filter(
        DocumentApproval.id == approval_id,
        DocumentApproval.status == "pending"
    ).first()

    if not approval:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="审批记录不存在")

    approval.status = "rejected"
    approval.approver_id = current_user_id
    approval.comment = comment

    # 更新文档状态
    document = db.query(Document).filter(Document.id == approval.document_id).first()
    if document:
        document.status = "rejected"

    db.commit()

    return {"message": "Document rejected successfully"}
