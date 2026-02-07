"""
分类申请API
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.core.deps import get_current_user, get_current_user_id, require_admin
from app.models.category import CategoryApplication
from app.models.document import Document

router = APIRouter()


@router.post("/applications")
async def submit_application(
    category_name: str,
    category_code: str,
    parent_id: int = None,
    category_type: str = "department",
    description: str = None,
    reason: str = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """提交分类创建申请"""
    application = CategoryApplication(
        category_name=category_name,
        category_code=category_code,
        parent_id=parent_id,
        category_type=category_type,
        description=description,
        reason=reason,
        applicant_id=current_user_id
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    return {
        "id": application.id,
        "status": application.status,
        "created_at": application.created_at
    }


@router.get("/applications/my", response_model=List[dict])
async def get_my_applications(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取我的申请列表"""
    applications = db.query(CategoryApplication).filter(
        CategoryApplication.applicant_id == current_user["user_id"]
    ).order_by(CategoryApplication.created_at.desc()).all()

    return [
        {
            "id": app.id,
            "category_name": app.category_name,
            "category_code": app.category_code,
            "status": app.status,
            "reason": app.reason,
            "approval_comment": app.approval_comment,
            "created_at": app.created_at
        }
        for app in applications
    ]


@router.get("/applications", response_model=List[dict])
async def get_applications(
    status: str = None,
    current_user: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """获取所有申请（管理员）"""
    query = db.query(CategoryApplication)

    if status:
        query = query.filter(CategoryApplication.status == status)

    applications = query.order_by(CategoryApplication.created_at.desc()).all()

    return [
        {
            "id": app.id,
            "category_name": app.category_name,
            "category_code": app.category_code,
            "applicant_id": app.applicant_id,
            "status": app.status,
            "reason": app.reason,
            "approval_comment": app.approval_comment,
            "created_at": app.created_at
        }
        for app in applications
    ]


@router.put("/applications/{application_id}")
async def process_application(
    application_id: int,
    status: str,  # approved or rejected
    comment: str = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """处理申请（管理员）"""
    application = db.query(CategoryApplication).filter(
        CategoryApplication.id == application_id
    ).first()

    if not application:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="申请不存在")

    application.status = status
    application.approver_id = current_user_id
    application.approval_comment = comment

    db.commit()

    return {"message": f"Application {status} successfully"}
