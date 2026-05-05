"""
User and role management APIs.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_admin
from app.core.response import ErrorCode, paginated, success
from app.database import get_db
from app.models.user import Role, User, UserRole
from app.schemas.user import UserRoleAssign

router = APIRouter()

ROLE_CODE_ALIASES = {
    "project_admin": ("project_admin", "projects_admin"),
    "projects_admin": ("projects_admin", "project_admin"),
}

LEGACY_PROJECT_ADMIN_ROLE_CODES = {"projects_admin", "project_admin"}


class RoleMutationRequest(BaseModel):
    user_id: int
    role: str


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value,
        )
    return user


def _get_role_codes(db: Session, user_id: int) -> list[str]:
    roles = db.query(Role).join(
        UserRole, UserRole.role_id == Role.id
    ).filter(
        UserRole.user_id == user_id
    ).all()
    return [role.code for role in roles]


def _get_role_code_candidates(role_code: str) -> tuple[str, ...]:
    return ROLE_CODE_ALIASES.get(role_code, (role_code,))


def _get_role_by_code_or_404(db: Session, role_code: str) -> Role:
    role = db.query(Role).filter(Role.code == role_code).first()
    if role is None:
        candidates = [candidate for candidate in _get_role_code_candidates(role_code) if candidate != role_code]
        if candidates:
            role = db.query(Role).filter(Role.code.in_(candidates)).first()
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value,
        )
    return role


def _ensure_role_grant_allowed(current_role_codes: list[str], role_code: str) -> None:
    is_root = "root_super_admin" in current_role_codes
    is_super = "super_admin" in current_role_codes or is_root

    if set(_get_role_code_candidates(role_code)) & LEGACY_PROJECT_ADMIN_ROLE_CODES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="项目管理员属于项目内权限，请在项目成员管理中设置，不支持在全局角色管理中授予",
        )

    if role_code == "root_super_admin" and not is_root:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有 root_super_admin 可以授予 root_super_admin 角色",
        )
    if set(_get_role_code_candidates(role_code)) & {"projects_admin", "project_admin", "super_admin"} and not is_super:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="当前用户无权授予该角色",
        )


def _ensure_role_revoke_allowed(current_user_id: int, current_role_codes: list[str], user_id: int, role_code: str) -> None:
    is_root = "root_super_admin" in current_role_codes

    if user_id == current_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能撤销自己的角色",
        )
    if role_code == "root_super_admin" and not is_root:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有 root_super_admin 可以撤销 root_super_admin 角色",
        )


@router.get("/roles")
async def get_roles(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    del current_user

    roles = db.query(Role).order_by(Role.level.desc(), Role.id.asc()).all()
    return success([
        {
            "id": role.id,
            "name": role.name,
            "code": role.code,
            "description": role.description,
            "level": role.level,
            "is_system": role.is_system,
            "created_at": role.created_at,
        }
        for role in roles
    ])


@router.get("/")
async def get_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    username: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    user_status: Optional[int] = Query(None, alias="status"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    del current_user

    query = db.query(User)
    search_keyword = keyword or username

    if search_keyword:
        like_value = f"%{search_keyword}%"
        query = query.filter((User.username.like(like_value)) | (User.email.like(like_value)))
    if user_status is not None:
        query = query.filter(User.status == user_status)

    total = query.count()
    users = query.order_by(User.id.asc()).offset((page - 1) * page_size).limit(page_size).all()

    # 批量获取所有用户的角色，避免 N+1 查询
    user_ids = [user.id for user in users]
    user_roles_map = {}
    if user_ids:
        role_query = db.query(UserRole.user_id, Role.code).join(
            Role, UserRole.role_id == Role.id
        ).filter(UserRole.user_id.in_(user_ids)).all()
        for user_id, role_code in role_query:
            if user_id not in user_roles_map:
                user_roles_map[user_id] = []
            user_roles_map[user_id].append(role_code)

    items = []
    for user in users:
        items.append({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "nickname": user.nickname,
            "avatar": user.avatar,
            "status": user.status,
            "roles": user_roles_map.get(user.id, []),
            "created_at": user.created_at,
            "updated_at": user.updated_at,
            "last_login_at": user.last_login_at,
        })

    return paginated(items, total, page, page_size)


@router.get("/me")
async def get_my_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return success({
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "phone": current_user.phone,
        "nickname": current_user.nickname,
        "avatar": current_user.avatar,
        "status": current_user.status,
        "roles": _get_role_codes(db, current_user.id),
        "created_at": current_user.created_at,
        "updated_at": current_user.updated_at,
        "last_login_at": current_user.last_login_at,
    })


class ProfileUpdateRequest(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    nickname: Optional[str] = None


@router.put("/me")
async def update_my_profile(
    data: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新当前用户的个人信息"""
    if data.email is not None:
        # 检查邮箱唯一性
        existing = db.query(User).filter(
            User.email == data.email.lower(),
            User.id != current_user.id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="该邮箱已被其他用户使用",
            )
        current_user.email = data.email.lower()

    if data.phone is not None:
        existing = db.query(User).filter(
            User.phone == data.phone,
            User.id != current_user.id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="该手机号已被其他用户使用",
            )
        current_user.phone = data.phone

    if data.nickname is not None:
        current_user.nickname = data.nickname

    db.commit()
    db.refresh(current_user)

    return success({
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "phone": current_user.phone,
        "nickname": current_user.nickname,
        "avatar": current_user.avatar,
    })


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    del current_user

    user = _get_user_or_404(db, user_id)
    return success({
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "nickname": user.nickname,
        "avatar": user.avatar,
        "status": user.status,
        "roles": _get_role_codes(db, user.id),
        "created_at": user.created_at,
        "updated_at": user.updated_at,
        "last_login_at": user.last_login_at,
    })


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除自己",
        )

    user = _get_user_or_404(db, user_id)
    db.delete(user)
    db.commit()

    return success({
        "message": "用户已删除",
        "user_id": user_id,
    })


@router.post("/{user_id}/roles")
async def assign_roles(
    user_id: int,
    assign_data: UserRoleAssign,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _get_user_or_404(db, user_id)
    current_role_codes = _get_role_codes(db, current_user.id)

    roles_to_assign: list[Role] = []
    for role_id in assign_data.role_ids:
        role = db.query(Role).filter(Role.id == role_id).first()
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"角色 ID {role_id} 不存在",
            )
        _ensure_role_grant_allowed(current_role_codes, role.code)
        roles_to_assign.append(role)

    db.query(UserRole).filter(UserRole.user_id == user_id).delete()

    for role in roles_to_assign:
        db.add(UserRole(user_id=user_id, role_id=role.id, assigned_by=current_user.id))

    db.commit()
    return success({
        "message": "角色已更新",
        "user_id": user_id,
        "role_ids": assign_data.role_ids,
    })


@router.post("/{user_id}/roles/{role_code}")
async def grant_role(
    user_id: int,
    role_code: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _get_user_or_404(db, user_id)
    current_role_codes = _get_role_codes(db, current_user.id)
    _ensure_role_grant_allowed(current_role_codes, role_code)

    role = _get_role_by_code_or_404(db, role_code)
    existing = db.query(UserRole).filter(
        UserRole.user_id == user_id,
        UserRole.role_id == role.id,
    ).first()
    if existing is not None:
        return success({
            "message": "用户已拥有该角色",
            "user_id": user_id,
            "role_code": role_code,
        })

    db.add(UserRole(user_id=user_id, role_id=role.id, assigned_by=current_user.id))
    db.commit()
    return success({
        "message": "角色授予成功",
        "user_id": user_id,
        "role_code": role_code,
    })


@router.delete("/{user_id}/roles/{role_code}")
async def revoke_role(
    user_id: int,
    role_code: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _get_user_or_404(db, user_id)
    current_role_codes = _get_role_codes(db, current_user.id)
    _ensure_role_revoke_allowed(current_user.id, current_role_codes, user_id, role_code)

    role = _get_role_by_code_or_404(db, role_code)
    user_role = db.query(UserRole).filter(
        UserRole.user_id == user_id,
        UserRole.role_id == role.id,
    ).first()
    if user_role is None:
        return success({
            "message": "用户没有该角色",
            "user_id": user_id,
            "role_code": role_code,
        })

    db.delete(user_role)
    db.commit()
    return success({
        "message": "角色撤销成功",
        "user_id": user_id,
        "role_code": role_code,
    })


@router.post("/grant-role")
async def grant_role_legacy(
    request: RoleMutationRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return await grant_role(request.user_id, request.role, current_user, db)


@router.post("/revoke-role")
async def revoke_role_legacy(
    request: RoleMutationRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return await revoke_role(request.user_id, request.role, current_user, db)


@router.post("/{user_id}/disable")
async def disable_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能禁用自己",
        )

    user = _get_user_or_404(db, user_id)
    user.status = 0
    db.commit()
    return success({
        "message": "用户已禁用",
        "user_id": user_id,
    })


@router.post("/{user_id}/enable")
async def enable_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    del current_user

    user = _get_user_or_404(db, user_id)
    user.status = 1
    db.commit()
    return success({
        "message": "用户已启用",
        "user_id": user_id,
    })
