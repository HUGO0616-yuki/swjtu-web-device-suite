"""
认证授权API
"""
from datetime import datetime, timedelta, timezone
import logging
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy.orm import Session
from slowapi import Limiter

from app.config import settings
from app.database import get_db
from app.core.rate_limit import limiter, auth_limit, password_reset_limit
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    verify_token,
    revoke_token,
)
from app.core.deps import get_current_user, get_current_user_roles
from app.models.user import User, Role, UserRole
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    UserInfo,
)
from app.redis_client import cache_delete
from app.core.response import success, error_from_code, ErrorCode
from app.services.audit import write_operation_log

router = APIRouter()
security = HTTPBearer()
logger = logging.getLogger(__name__)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def reset_login_security_state(user: User) -> None:
    user.failed_login_attempts = 0
    user.locked_until = None


def is_login_locked(user: User, *, now: datetime | None = None) -> bool:
    reference_time = now or _utc_now()
    return bool(user.locked_until and user.locked_until > reference_time)


def clear_expired_login_lock(user: User, *, now: datetime | None = None) -> bool:
    reference_time = now or _utc_now()
    if user.locked_until and user.locked_until <= reference_time:
        reset_login_security_state(user)
        return True
    return False


def register_failed_login_attempt(user: User, *, now: datetime | None = None) -> tuple[int, datetime | None]:
    reference_time = now or _utc_now()
    attempts = int(user.failed_login_attempts or 0) + 1
    user.failed_login_attempts = attempts
    locked_until = None
    if attempts >= settings.LOGIN_MAX_FAILURES:
        locked_until = reference_time + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
        user.locked_until = locked_until
    return attempts, locked_until


def build_login_lock_message(user: User, *, now: datetime | None = None) -> str:
    reference_time = now or _utc_now()
    if not user.locked_until:
        return "账户暂时锁定，请稍后再试"
    remaining_seconds = max(int((user.locked_until - reference_time).total_seconds()), 1)
    remaining_minutes = (remaining_seconds + 59) // 60
    return f"登录失败次数过多，账户已锁定，请约 {remaining_minutes} 分钟后再试"


@router.post("/login")
@limiter.limit(auth_limit)
async def login(
    login_data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """
    用户登录

    速率限制: 每分钟 10 次

    Args:
        login_data: 登录请求数据
        db: 数据库会话

    Returns:
        TokenResponse: 包含access_token和refresh_token
    """
    # 查询用户
    user = db.query(User).filter(User.username == login_data.username).first()
    now = _utc_now()

    if user and clear_expired_login_lock(user, now=now):
        db.commit()

    if user and is_login_locked(user, now=now):
        logger.warning("Locked user %s attempted login from %s", user.username, request.client.host if request.client else "unknown")
        write_operation_log(
            db,
            operation="auth_login_locked",
            current_user=user,
            resource_type="user",
            resource_id=user.id,
            resource_name=user.username,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_message="账户锁定中",
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=build_login_lock_message(user, now=now)
        )

    # 验证用户和密码
    if not user or not verify_password(login_data.password, user.password_hash):
        if user:
            attempts, locked_until = register_failed_login_attempt(user, now=now)
            db.commit()
            if locked_until:
                logger.warning("User %s locked until %s after %s failed login attempts", user.username, locked_until.isoformat(), attempts)
            write_operation_log(
                db,
                operation="auth_login_failed",
                current_user=user,
                resource_type="user",
                resource_id=user.id,
                resource_name=user.username,
                details={
                    "failed_attempts": attempts,
                    "locked_until": locked_until.isoformat() if locked_until else None,
                },
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_message="用户名或密码错误",
            )
        else:
            write_operation_log(
                db,
                operation="auth_login_failed",
                username=login_data.username,
                resource_type="user",
                resource_name=login_data.username,
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_message="用户名或密码错误",
            )
        logger.warning("Failed login for username=%s from ip=%s", login_data.username, request.client.host if request.client else "unknown")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorCode.INVALID_CREDENTIALS.value
        )

    # 检查用户状态
    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    # 更新最后登录时间
    reset_login_security_state(user)
    user.last_login_at = now
    user.last_login_ip = request.client.host if request.client else None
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

    # 构建用户信息
    user_info = UserInfo(
        id=user.id,
        username=user.username,
        email=user.email,
        nickname=user.nickname,
        avatar=user.avatar,
        status=user.status,
        roles=role_codes,
        created_at=user.created_at
    )

    write_operation_log(
        db,
        operation="auth_login_success",
        current_user=user,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        details={"roles": role_codes},
        status_code=status.HTTP_200_OK,
    )

    return success(TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=30 * 60,  # 30分钟
        user=user_info
    ))


@router.post("/register")
@limiter.limit(auth_limit)
async def register(
    register_data: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """
    用户注册

    速率限制: 每分钟 10 次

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
                detail="邮箱已存在"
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

    write_operation_log(
        db,
        operation="auth_register_success",
        current_user=user,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        status_code=status.HTTP_200_OK,
    )

    return success(RegisterResponse(
        id=user.id,
        username=user.username,
        email=user.email
    ))


@router.post("/refresh")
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
            detail=ErrorCode.TOKEN_INVALID.value
        )

    username = payload.get("sub")
    user_id = payload.get("user_id")

    # 查询用户
    user = db.query(User).filter(User.username == username).first()
    if not user or user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorCode.TOKEN_INVALID.value
        )

    # 检查用户状态
    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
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

    return success(TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=30 * 60
    ))


@router.post("/logout")
async def logout(
    logout_data: LogoutRequest | None = Body(default=None),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    用户登出

    Args:
        current_user: 当前用户

    Returns:
        登出成功消息
    """
    revoke_token(credentials.credentials)
    if logout_data and logout_data.refresh_token:
        revoke_token(logout_data.refresh_token)

    write_operation_log(
        db,
        operation="auth_logout",
        current_user=current_user,
        resource_type="user",
        resource_id=current_user.id,
        resource_name=current_user.username,
        status_code=status.HTTP_200_OK,
    )

    return success({"message": "已成功登出"})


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
    # 返回角色代码数组（与前端 UserInfo 接口一致）
    role_codes = [role.code for role in user_roles]

    return success({
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "nickname": current_user.nickname,
        "avatar": current_user.avatar,
        "status": current_user.status,
        "roles": role_codes,
        "created_at": current_user.created_at
    })
