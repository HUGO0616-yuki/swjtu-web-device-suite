"""
用户管理API
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, Role
from app.schemas.user import (
    UserDetailResponse, UserListResponse, UserCreate, UserUpdate,
    UserStatusUpdate, UserPasswordUpdate, RoleAssignRequest,
    RoleResponse, RoleListResponse, RoleCreate, RoleUpdate,
    UserRoleResponse
)
from app.crud.user import get_user_crud, get_role_crud, get_user_role_crud
from app.core.security import get_password_hash, verify_password
from app.api.deps import get_current_active_user
from app.api.v1.operation_logs import log_operation

router = APIRouter(prefix="/users", tags=["用户管理"])


# ==================== 权限检查 ====================

def check_admin_permission(current_user: User) -> None:
    """检查管理员权限"""
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        user_role_crud = get_user_role_crud()
        role_codes = user_role_crud.get_user_role_codes(db, current_user.id)
        # 检查是否有管理员权限（admin 或 super_admin）
        admin_roles = {"admin", "super_admin"}
        if not admin_roles.intersection(role_codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要管理员权限"
            )
    finally:
        db.close()


def get_current_user_with_admin_check(
    current_user: User = Depends(get_current_active_user)
) -> User:
    """获取当前用户并检查管理员权限"""
    check_admin_permission(current_user)
    return current_user


# ==================== 用户管理 ====================

@router.get("", response_model=UserListResponse, summary="获取用户列表")
async def list_users(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    status: Optional[int] = Query(None, ge=0, le=1, description="状态筛选"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    order_by: Optional[str] = Query(None, description="排序字段，-开头表示倒序"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    获取用户列表

    需要管理员权限
    """
    user_crud = get_user_crud()
    user_role_crud = get_user_role_crud()

    skip = (page - 1) * page_size

    # 获取用户列表
    users = user_crud.list(
        db, skip=skip, limit=page_size,
        status=status, keyword=keyword, order_by=order_by
    )

    # 获取总数
    total = user_crud.count(db, status=status, keyword=keyword)

    # 构建响应数据
    items = []
    for user in users:
        roles = user_role_crud.get_user_role_codes(db, user.id)
        items.append(UserDetailResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            phone=user.phone,
            nickname=user.nickname,
            avatar=user.avatar,
            status=user.status,
            last_login_at=user.last_login_at,
            last_login_ip=user.last_login_ip,
            created_at=user.created_at,
            roles=roles
        ))

    return UserListResponse(total=total, items=items)


@router.get("/{user_id}", response_model=UserDetailResponse, summary="获取用户详情")
async def get_user_detail(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    获取用户详情

    需要管理员权限
    """
    user_crud = get_user_crud()
    user_role_crud = get_user_role_crud()

    user = user_crud.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    roles = user_role_crud.get_user_role_codes(db, user.id)

    return UserDetailResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        phone=user.phone,
        nickname=user.nickname,
        avatar=user.avatar,
        status=user.status,
        last_login_at=user.last_login_at,
        last_login_ip=user.last_login_ip,
        created_at=user.created_at,
        roles=roles
    )


@router.post("", response_model=UserDetailResponse, summary="创建用户")
@log_operation(operation="create", module="user", description="创建用户")
async def create_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    创建新用户

    需要管理员权限
    """
    user_crud = get_user_crud()

    # 检查用户名是否存在
    existing_user = user_crud.get_by_username(db, user_in.username)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )

    # 检查邮箱是否存在
    if user_in.email:
        existing_email = user_crud.get_by_email(db, user_in.email)
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被使用"
            )

    # 检查手机号是否存在
    if user_in.phone:
        existing_phone = user_crud.get_by_phone(db, user_in.phone)
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="手机号已被使用"
            )

    # 创建用户
    new_user = user_crud.create(db, user_in)

    # 分配默认角色（查看者）
    user_role_crud = get_user_role_crud()
    viewer_role = db.query(Role).filter(Role.code == "viewer").first()
    if viewer_role:
        user_role_crud.assign_role(db, new_user.id, viewer_role.id, current_user.id)

    roles = user_role_crud.get_user_role_codes(db, new_user.id)

    return UserDetailResponse(
        id=new_user.id,
        username=new_user.username,
        email=new_user.email,
        phone=new_user.phone,
        nickname=new_user.nickname,
        avatar=new_user.avatar,
        status=new_user.status,
        last_login_at=new_user.last_login_at,
        last_login_ip=new_user.last_login_ip,
        created_at=new_user.created_at,
        roles=roles
    )


@router.put("/{user_id}", response_model=UserDetailResponse, summary="更新用户信息")
async def update_user(
    user_id: int,
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    更新用户信息

    需要管理员权限
    """
    user_crud = get_user_crud()
    user_role_crud = get_user_role_crud()

    user = user_crud.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    # 检查邮箱是否被其他用户使用
    if user_in.email:
        existing_email = db.query(User).filter(
            User.email == user_in.email,
            User.id != user_id
        ).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被其他用户使用"
            )

    # 检查手机号是否被其他用户使用
    if user_in.phone:
        existing_phone = db.query(User).filter(
            User.phone == user_in.phone,
            User.id != user_id
        ).first()
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="手机号已被其他用户使用"
            )

    # 更新用户
    updated_user = user_crud.update(db, user, user_in)

    roles = user_role_crud.get_user_role_codes(db, user_id)

    return UserDetailResponse(
        id=updated_user.id,
        username=updated_user.username,
        email=updated_user.email,
        phone=updated_user.phone,
        nickname=updated_user.nickname,
        avatar=updated_user.avatar,
        status=updated_user.status,
        last_login_at=updated_user.last_login_at,
        last_login_ip=updated_user.last_login_ip,
        created_at=updated_user.created_at,
        roles=roles
    )


@router.patch("/{user_id}/status", response_model=UserDetailResponse, summary="更新用户状态")
async def update_user_status(
    user_id: int,
    status_in: UserStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    更新用户状态（启用/禁用）

    需要管理员权限
    """
    user_crud = get_user_crud()
    user_role_crud = get_user_role_crud()

    user = user_crud.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    # 不能禁用自己
    if user_id == current_user.id and status_in.status == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能禁用自己"
        )

    updated_user = user_crud.update_status(db, user, status_in.status)

    roles = user_role_crud.get_user_role_codes(db, user_id)

    return UserDetailResponse(
        id=updated_user.id,
        username=updated_user.username,
        email=updated_user.email,
        phone=updated_user.phone,
        nickname=updated_user.nickname,
        avatar=updated_user.avatar,
        status=updated_user.status,
        last_login_at=updated_user.last_login_at,
        last_login_ip=updated_user.last_login_ip,
        created_at=updated_user.created_at,
        roles=roles
    )


@router.put("/{user_id}/password", summary="重置用户密码")
async def reset_user_password(
    user_id: int,
    password_in: UserPasswordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    重置用户密码

    需要管理员权限
    """
    user_crud = get_user_crud()

    user = user_crud.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    new_password_hash = get_password_hash(password_in.new_password)
    user_crud.update_password(db, user, new_password_hash)

    return {"message": "密码已重置"}


@router.delete("/{user_id}", summary="删除用户")
async def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    删除用户（软删除）

    需要管理员权限
    """
    user_crud = get_user_crud()

    user = user_crud.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    # 不能删除自己
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除自己"
        )

    user_crud.soft_delete(db, user)

    return {"message": "用户已删除"}


@router.put("/{user_id}/roles", response_model=UserDetailResponse, summary="设置用户角色")
async def set_user_roles(
    user_id: int,
    role_assign: RoleAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    设置用户的角色列表（替换现有角色）

    需要管理员权限
    """
    user_crud = get_user_crud()
    user_role_crud = get_user_role_crud()

    user = user_crud.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    # 验证所有角色存在
    for role_id in role_assign.role_ids:
        role = db.query(Role).filter(Role.id == role_id).first()
        if not role:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"角色ID {role_id} 不存在"
            )

    # 设置角色
    user_role_crud.set_user_roles(db, user_id, role_assign.role_ids, current_user.id)

    roles = user_role_crud.get_user_role_codes(db, user_id)

    return UserDetailResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        phone=user.phone,
        nickname=user.nickname,
        avatar=user.avatar,
        status=user.status,
        last_login_at=user.last_login_at,
        last_login_ip=user.last_login_ip,
        created_at=user.created_at,
        roles=roles
    )


# ==================== 角色管理 ====================

@router.get("/roles/list", response_model=RoleListResponse, summary="获取角色列表")
async def list_roles(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    获取角色列表

    需要管理员权限
    """
    role_crud = get_role_crud()

    skip = (page - 1) * page_size
    roles = role_crud.list(db, skip=skip, limit=page_size)
    total = role_crud.count(db)

    items = [
        RoleResponse(
            id=role.id,
            name=role.name,
            code=role.code,
            description=role.description,
            level=role.level,
            is_system=bool(role.is_system),
            created_at=role.created_at,
            updated_at=role.updated_at
        )
        for role in roles
    ]

    return RoleListResponse(total=total, items=items)


@router.get("/roles/{role_id}", response_model=RoleResponse, summary="获取角色详情")
async def get_role_detail(
    role_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    获取角色详情

    需要管理员权限
    """
    role_crud = get_role_crud()

    role = role_crud.get_by_id(db, role_id)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="角色不存在"
        )

    return RoleResponse(
        id=role.id,
        name=role.name,
        code=role.code,
        description=role.description,
        level=role.level,
        is_system=bool(role.is_system),
        created_at=role.created_at,
        updated_at=role.updated_at
    )


@router.post("/roles", response_model=RoleResponse, summary="创建角色")
async def create_role(
    role_in: RoleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    创建新角色

    需要管理员权限
    """
    role_crud = get_role_crud()

    # 检查角色代码是否存在
    existing_role = role_crud.get_by_code(db, role_in.code)
    if existing_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="角色代码已存在"
        )

    new_role = role_crud.create(
        db,
        name=role_in.name,
        code=role_in.code,
        description=role_in.description,
        level=role_in.level,
        is_system=role_in.is_system
    )

    return RoleResponse(
        id=new_role.id,
        name=new_role.name,
        code=new_role.code,
        description=new_role.description,
        level=new_role.level,
        is_system=bool(new_role.is_system),
        created_at=new_role.created_at,
        updated_at=new_role.updated_at
    )


@router.put("/roles/{role_id}", response_model=RoleResponse, summary="更新角色")
async def update_role(
    role_id: int,
    role_in: RoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    更新角色信息

    需要管理员权限
    """
    role_crud = get_role_crud()

    role = role_crud.get_by_id(db, role_id)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="角色不存在"
        )

    # 系统角色不允许修改
    if role.is_system:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="系统角色不允许修改"
        )

    updated_role = role_crud.update(
        db, role,
        name=role_in.name,
        description=role_in.description,
        level=role_in.level
    )

    return RoleResponse(
        id=updated_role.id,
        name=updated_role.name,
        code=updated_role.code,
        description=updated_role.description,
        level=updated_role.level,
        is_system=bool(updated_role.is_system),
        created_at=updated_role.created_at,
        updated_at=updated_role.updated_at
    )


@router.delete("/roles/{role_id}", summary="删除角色")
async def delete_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_with_admin_check)
):
    """
    删除角色

    需要管理员权限
    """
    role_crud = get_role_crud()
    from app.models.user import UserRole

    role = role_crud.get_by_id(db, role_id)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="角色不存在"
        )

    # 系统角色不允许删除
    if role.is_system:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="系统角色不允许删除"
        )

    # 检查是否有用户使用该角色
    user_count = db.query(UserRole).filter(UserRole.role_id == role_id).count()
    if user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"该角色正在被 {user_count} 个用户使用，无法删除"
        )

    role_crud.delete(db, role)

    return {"message": "角色已删除"}


# ==================== 当前用户信息 ====================

@router.get("/me/info", response_model=UserDetailResponse, summary="获取当前用户详细信息")
async def get_my_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取当前登录用户的详细信息

    需要登录
    """
    user_role_crud = get_user_role_crud()

    roles = user_role_crud.get_user_role_codes(db, current_user.id)

    return UserDetailResponse(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        phone=current_user.phone,
        nickname=current_user.nickname,
        avatar=current_user.avatar,
        status=current_user.status,
        last_login_at=current_user.last_login_at,
        last_login_ip=current_user.last_login_ip,
        created_at=current_user.created_at,
        roles=roles
    )


@router.put("/me/info", response_model=UserDetailResponse, summary="更新当前用户信息")
async def update_my_info(
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    更新当前用户的信息

    需要登录
    """
    user_crud = get_user_crud()
    user_role_crud = get_user_role_crud()

    # 检查邮箱是否被其他用户使用
    if user_in.email:
        existing_email = db.query(User).filter(
            User.email == user_in.email,
            User.id != current_user.id
        ).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被其他用户使用"
            )

    # 检查手机号是否被其他用户使用
    if user_in.phone:
        existing_phone = db.query(User).filter(
            User.phone == user_in.phone,
            User.id != current_user.id
        ).first()
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="手机号已被其他用户使用"
            )

    updated_user = user_crud.update(db, current_user, user_in)

    roles = user_role_crud.get_user_role_codes(db, current_user.id)

    return UserDetailResponse(
        id=updated_user.id,
        username=updated_user.username,
        email=updated_user.email,
        phone=updated_user.phone,
        nickname=updated_user.nickname,
        avatar=updated_user.avatar,
        status=updated_user.status,
        last_login_at=updated_user.last_login_at,
        last_login_ip=updated_user.last_login_ip,
        created_at=updated_user.created_at,
        roles=roles
    )


@router.put("/me/password", summary="修改当前用户密码")
async def change_my_password(
    password_in: UserPasswordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    修改当前用户的密码

    需要登录
    """
    user_crud = get_user_crud()

    # 验证旧密码
    if password_in.old_password and not verify_password(password_in.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="原密码错误"
        )

    new_password_hash = get_password_hash(password_in.new_password)
    user_crud.update_password(db, current_user, new_password_hash)

    return {"message": "密码已修改"}
