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


@router.post("")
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


@router.get("/my", response_model=List[dict])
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


@router.get("", response_model=List[dict])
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


@router.put("/{application_id}")
async def process_application(
    application_id: int,
    status: str,  # approved or rejected
    comment: str = None,
    current_user: dict = Depends(require_admin),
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
    application.approver_id = current_user["user_id"]
    application.approval_comment = comment

    db.commit()

    return {"message": f"Application {status} successfully"}


@router.delete("/{application_id}")
async def delete_application(
    application_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """撤销分类申请"""
    application = db.query(CategoryApplication).filter(
        CategoryApplication.id == application_id
    ).first()

    if not application:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="申请不存在")

    is_admin = "super_admin" in current_user.get("roles", []) or "admin" in current_user.get("roles", [])
    is_owner = application.applicant_id == current_user["user_id"]

    if not is_owner and not is_admin:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="无权限操作此申请")

    if application.status != "pending" and not is_admin:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="仅待审批申请可撤销")

    db.delete(application)
    db.commit()

    return {"message": "Application deleted successfully", "application_id": application_id}
