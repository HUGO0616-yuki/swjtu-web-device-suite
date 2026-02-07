"""
认证相关API
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, Role, UserRole, LoginLog
from app.schemas.auth import UserRegister, UserLogin, LoginResponse, RefreshTokenRequest, TokenResponse, UserInfo
from app.core.security import verify_password, create_access_token, create_refresh_token, verify_token
from app.api.deps import get_current_active_user
from app.config import settings

router = APIRouter(prefix="/auth", tags=["认证"])


def get_user_info(user: User, db: Session) -> UserInfo:
    """获取用户信息（包含角色）"""
    roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == user.id
    ).all()

    return UserInfo(
        id=str(user.id),  # 转换为字符串
        username=user.username,
        nickname=user.nickname,
        email=user.email,
        phone=user.phone,
        avatar=user.avatar,
        status=user.status,
        roles=[
            {
                "id": str(role.id),
                "name": role.name,
                "code": role.code
            }
            for role in roles
        ]
    )


def create_login_log(
    db: Session,
    user_id: Optional[int],
    username: str,
    login_type: str,
    login_result: int,
    failure_reason: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None
):
    """创建登录日志"""
    log = LoginLog(
        user_id=user_id,
        username=username,
        login_type=login_type,
        login_result=login_result,
        failure_reason=failure_reason,
        ip_address=ip_address,
        user_agent=user_agent,
        login_at=datetime.utcnow()
    )
    db.add(log)
    db.commit()


@router.post("/register", response_model=UserInfo, summary="用户注册")
async def register(
    user_in: UserRegister,
    db: Session = Depends(get_db)
):
    """
    用户注册

    - **username**: 用户名（3-50字符）
    - **password**: 密码（至少6字符）
    - **email**: 邮箱（可选）
    - **phone**: 手机号（可选）
    - **nickname**: 昵称（可选）
    """
    # 检查用户名是否存在
    existing_user = db.query(User).filter(User.username == user_in.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )

    # 检查邮箱是否存在
    if user_in.email:
        existing_email = db.query(User).filter(User.email == user_in.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被使用"
            )

    # 检查手机号是否存在
    if user_in.phone:
        existing_phone = db.query(User).filter(User.phone == user_in.phone).first()
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="手机号已被使用"
            )

    # 创建用户
    from app.core.security import get_password_hash

    new_user = User(
        username=user_in.username,
        password_hash=get_password_hash(user_in.password),
        email=user_in.email,
        phone=user_in.phone,
        nickname=user_in.nickname or user_in.username,
        status=1
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # 分配默认角色（查看者）
    viewer_role = db.query(Role).filter(Role.code == "viewer").first()
    if viewer_role:
        user_role = UserRole(user_id=new_user.id, role_id=viewer_role.id)
        db.add(user_role)
        db.commit()

    return get_user_info(new_user, db)


@router.post("/login", response_model=LoginResponse, summary="用户登录")
async def login(
    user_in: UserLogin,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    用户登录

    - **username**: 用户名/邮箱/手机号
    - **password**: 密码

    返回访问Token和刷新Token
    """
    # 获取客户端信息
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    # 查找用户（支持用户名/邮箱/手机号登录）
    from sqlalchemy import or_

    user = db.query(User).filter(
        or_(
            User.username == user_in.username,
            User.email == user_in.username,
            User.phone == user_in.username
        )
    ).first()

    # 验证用户
    if not user:
        create_login_log(
            db, None, user_in.username, "password", 0,
            failure_reason="用户不存在", ip_address=client_ip, user_agent=user_agent
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    if not verify_password(user_in.password, user.password_hash):
        create_login_log(
            db, user.id, user.username, "password", 0,
            failure_reason="密码错误", ip_address=client_ip, user_agent=user_agent
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    if user.status != 1:
        create_login_log(
            db, user.id, user.username, "password", 0,
            failure_reason="用户已被禁用", ip_address=client_ip, user_agent=user_agent
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用"
        )

    # 生成Token
    access_token = create_access_token(data={"sub": user.username})
    refresh_token = create_refresh_token(data={"sub": user.username})

    # 更新最后登录信息
    user.last_login_at = datetime.utcnow()
    user.last_login_ip = client_ip
    db.commit()

    # 记录登录日志
    create_login_log(
        db, user.id, user.username, "password", 1,
        ip_address=client_ip, user_agent=user_agent
    )

    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=get_user_info(user, db)
    )


@router.post("/refresh", response_model=TokenResponse, summary="刷新Token")
async def refresh_token(
    token_in: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """
    刷新访问Token

    - **refresh_token**: 刷新Token
    """
    # 验证刷新Token
    payload = verify_token(token_in.refresh_token, token_type="refresh")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的刷新Token"
        )

    username: str = payload.get("sub")
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的刷新Token"
        )

    # 验证用户是否存在且有效
    user = db.query(User).filter(User.username == username).first()
    if user is None or user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用"
        )

    # 生成新的访问Token
    access_token = create_access_token(data={"sub": user.username})

    return TokenResponse(
        access_token=access_token,
        refresh_token=token_in.refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.get("/me", response_model=UserInfo, summary="获取当前用户信息")
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取当前登录用户的信息

    需要Bearer Token认证
    """
    return get_user_info(current_user, db)
