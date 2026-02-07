"""
认证授权API
"""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    verify_token
)
from app.core.deps import get_current_user, get_current_user_roles
from app.models.user import User, Role, UserRole
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse
)
from app.redis_client import cache_delete

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
async def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    """
    用户登录

    Args:
        login_data: 登录请求数据
        db: 数据库会话

    Returns:
        TokenResponse: 包含access_token和refresh_token
    """
    # 查询用户
    user = db.query(User).filter(User.username == login_data.username).first()

    # 验证用户和密码
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    # 检查用户状态
    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用"
        )

    # 更新最后登录时间
    user.last_login_at = datetime.utcnow()
    db.commit()

    # 获取用户角色
    user_roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == user.id
    ).all()
    role_codes = [role.code for role in user_roles]

    # 生成Token
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id, "roles": role_codes}
    )
    refresh_token = create_refresh_token(
        data={"sub": user.username, "user_id": user.id}
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=30 * 60  # 30分钟
    )


@router.post("/register", response_model=RegisterResponse)
async def register(
    register_data: RegisterRequest,
    db: Session = Depends(get_db)
):
    """
    用户注册

    Args:
        register_data: 注册请求数据
        db: 数据库会话

    Returns:
        RegisterResponse: 注册结果
    """
    # 检查用户名是否已存在
    existing_user = db.query(User).filter(User.username == register_data.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )

    # 检查邮箱是否已存在
    if register_data.email:
        existing_email = db.query(User).filter(User.email == register_data.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被注册"
            )

    # 创建新用户
    user = User(
        username=register_data.username,
        password_hash=get_password_hash(register_data.password),
        email=register_data.email
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return RegisterResponse(
        id=user.id,
        username=user.username,
        email=user.email
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    refresh_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """
    刷新Token

    Args:
        refresh_data: 刷新Token请求数据
        db: 数据库会话

    Returns:
        TokenResponse: 新的Token
    """
    # 验证refresh_token
    payload = verify_token(refresh_data.refresh_token, token_type="refresh")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的刷新Token"
        )

    username = payload.get("sub")
    user_id = payload.get("user_id")

    # 查询用户
    user = db.query(User).filter(User.username == username).first()
    if not user or user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在"
        )

    # 检查用户状态
    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用"
        )

    # 获取用户角色
    user_roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == user.id
    ).all()
    role_codes = [role.code for role in user_roles]

    # 生成新的Token
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id, "roles": role_codes}
    )
    new_refresh_token = create_refresh_token(
        data={"sub": user.username, "user_id": user.id}
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=30 * 60
    )


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user)
):
    """
    用户登出

    Args:
        current_user: 当前用户

    Returns:
        登出成功消息
    """
    # TODO: 将Token加入黑名单（Redis）
    # cache_delete(f"auth:token:{current_user.id}")

    return {"message": "Successfully logged out"}


@router.get("/me")
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户信息

    Args:
        current_user: 当前用户
        db: 数据库会话

    Returns:
        用户信息和角色
    """
    # 获取用户角色
    user_roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == current_user.id
    ).all()
    roles = [
        {"id": role.id, "name": role.name, "code": role.code}
        for role in user_roles
    ]

    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "phone": current_user.phone,
        "nickname": current_user.nickname,
        "avatar": current_user.avatar,
        "status": current_user.status,
        "roles": roles,
        "last_login_at": current_user.last_login_at,
        "created_at": current_user.created_at
    }
