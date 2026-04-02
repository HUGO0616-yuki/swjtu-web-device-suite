"""
权限管理API
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.core.deps import auth_client, get_current_user, require_admin
from app.models.category import CategoryPermission, DocumentCategory
from app.schemas import DocumentCategoryResponse

router = APIRouter()


@router.get("/my", response_model=List[dict])
async def get_my_permissions(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取我的权限列表"""
    user_id = current_user["user_id"]

    permissions = db.query(CategoryPermission).filter(
        CategoryPermission.target_id == user_id,
        CategoryPermission.permission_type == "user"
    ).all()

    result = []
    for perm in permissions:
        category = db.query(DocumentCategory).filter(
            DocumentCategory.id == perm.category_id
        ).first()
        if category:
            result.append({
                "category_id": perm.category_id,
                "category_name": category.name,
                "can_view": perm.can_view,
                "can_upload": perm.can_upload,
                "can_download": perm.can_download
            })

    return result


@router.get("/categories/accessible", response_model=List[DocumentCategoryResponse])
async def get_accessible_categories(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取用户可访问的分类列表"""
    user_id = current_user["user_id"]
    user_roles = current_user.get("roles", [])

    # 超级管理员访问所有分类
    if any(role in user_roles for role in {"root_super_admin", "super_admin", "admin"}):
        return db.query(DocumentCategory).all()

    # 获取有权限的分类
    accessible_ids = []

    # 用户级权限
    user_perms = db.query(CategoryPermission).filter(
        CategoryPermission.target_id == user_id,
        CategoryPermission.permission_type == "user",
        CategoryPermission.can_view == 1
    ).all()
    accessible_ids.extend([p.category_id for p in user_perms])

    # 角色级权限
    role_details = await auth_client.get_user_role_details(user_id)
    role_id_list = [role["id"] for role in role_details if role.get("id") is not None]

    if role_id_list:
        role_perms = db.query(CategoryPermission).filter(
            CategoryPermission.permission_type == "role",
            CategoryPermission.target_id.in_(role_id_list),
            CategoryPermission.can_view == 1
        ).all()
        accessible_ids.extend([p.category_id for p in role_perms])

    # 去重并查询
    accessible_ids = list(set(accessible_ids))

    return db.query(DocumentCategory).filter(
        DocumentCategory.id.in_(accessible_ids)
    ).all()


@router.post("")
async def add_permission(
    category_id: int,
    permission_type: str,  # role or user
    target_id: int,
    can_view: bool = False,
    can_upload: bool = False,
    can_download: bool = False,
    current_user: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """添加权限"""
    perm = CategoryPermission(
        category_id=category_id,
        permission_type=permission_type,
        target_id=target_id,
        can_view=int(can_view),
        can_upload=int(can_upload),
        can_download=int(can_download),
        created_by=current_user["user_id"]
    )

    db.add(perm)
    db.commit()
    db.refresh(perm)

    return {"message": "Permission added successfully", "id": perm.id}
