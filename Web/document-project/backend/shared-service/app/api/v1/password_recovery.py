"""
Password recovery APIs.
"""
from datetime import datetime, timezone
import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session, object_session

from app.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import limiter, password_reset_limit
from app.core.response import ErrorCode, success
from app.core.security import get_password_hash, verify_password
from app.database import get_db
from app.models.user import Role, User, UserRole
from app.redis_client import cache_delete, cache_get, cache_set
from app.services.audit import write_operation_log

router = APIRouter()
logger = logging.getLogger(__name__)

VERIFICATION_CODE_LENGTH = 6
VERIFICATION_CODE_TTL = 15 * 60
ADMIN_CODE_TTL = 5 * 60
MAX_ATTEMPTS = 5
ATTEMPT_TTL = 60 * 60
ADMIN_ROLE_CODES = {"super_admin", "root_super_admin", "projects_admin", "project_admin"}


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyCodeRequest(BaseModel):
    email: EmailStr
    code: str


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


def generate_verification_code(length: int = VERIFICATION_CODE_LENGTH) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(length))


def get_code_cache_key(email: str) -> str:
    return f"password_reset:code:{email.lower()}"


def get_attempts_cache_key(email: str) -> str:
    return f"password_reset:attempts:{email.lower()}"


def is_admin_user(user: User) -> bool:
    for role in getattr(user, "roles", []) or []:
        if getattr(role, "code", None) in ADMIN_ROLE_CODES:
            return True

    for user_role in getattr(user, "user_roles", []) or []:
        role = getattr(user_role, "role", None)
        if getattr(role, "code", None) in ADMIN_ROLE_CODES:
            return True

    session = object_session(user)
    if session is None or user.id is None:
        return False

    role_rows = session.query(Role.code).join(
        UserRole, UserRole.role_id == Role.id
    ).filter(
        UserRole.user_id == user.id
    ).all()

    return any(role_code in ADMIN_ROLE_CODES for role_code, in role_rows)


@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == request.email.lower()).first()
    if not user:
        return success({
            "message": "如果邮箱存在，验证码已发送",
            "email": request.email
        })

    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    attempts_key = get_attempts_cache_key(request.email)
    attempts = int(cache_get(attempts_key) or 0)
    if attempts >= MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="请求过于频繁，请稍后再试"
        )

    code = generate_verification_code()
    ttl = ADMIN_CODE_TTL if is_admin_user(user) else VERIFICATION_CODE_TTL

    cache_set(get_code_cache_key(request.email), code, ttl=ttl)
    cache_set(attempts_key, attempts + 1, ttl=ATTEMPT_TTL)

    logger.info(
        "Password reset code for %s generated (ttl=%s, admin=%s)",
        request.email,
        ttl,
        is_admin_user(user),
    )

    # 尝试通过邮件发送验证码
    email_sent = False
    smtp_failure: str | None = None
    if user.email and settings.SMTP_ENABLED:
        from app.services.email import email_service

        ttl_minutes = (ADMIN_CODE_TTL if is_admin_user(user) else VERIFICATION_CODE_TTL) // 60
        email_result = await email_service.send_verification_code(
            user.email, code, ttl_minutes=max(ttl_minutes, 1)
        )
        email_sent = email_result.get("success", False)
        if not email_sent:
            smtp_failure = email_result.get("message", "邮件发送失败")

    # 管理员用户额外尝试短信
    sms_sent = False
    sms_code = None
    if is_admin_user(user) and user.phone and settings.SMS_ENABLED:
        from app.services.sms import sms_service

        sms_result = await sms_service.send_verification_code(user.phone, code)
        sms_sent = sms_result.get("success", False)
        sms_code = sms_result.get("_dev_code")

    # SMTP 配置已启用但发送失败 → 明确告知用户，否则用户会一直等永远不会到的邮件。
    # 短信发送成功（管理员路径）不在此限。
    if smtp_failure and not sms_sent:
        # 失败也要消费一次 attempts，避免被用来探测 SMTP 故障状态。
        write_operation_log(
            db,
            operation="password_reset_smtp_failed",
            current_user=user,
            resource_type="user",
            resource_id=user.id,
            resource_name=user.username,
            details={"smtp_failure": smtp_failure},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"邮件发送失败，请联系管理员或稍后重试（{smtp_failure}）"
        )

    response_data = {
        "message": "如果邮箱存在，验证码已发送",
        "email": request.email
    }
    if settings.should_expose_dev_verification_codes():
        response_data["_dev_code"] = code
        if sms_sent and sms_code:
            response_data["_dev_sms_code"] = sms_code

    write_operation_log(
        db,
        operation="password_reset_requested",
        current_user=user,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        details={
            "admin_user": is_admin_user(user),
            "email_sent": email_sent,
            "sms_sent": sms_sent,
        },
        status_code=status.HTTP_200_OK,
    )

    return success(response_data)


@router.post("/verify-code")
@limiter.limit(password_reset_limit)
async def verify_code(
    request: Request,
    body: VerifyCodeRequest,
    db: Session = Depends(get_db)
):
    del db

    cached_code = cache_get(get_code_cache_key(body.email))
    if not cached_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码已过期或不存在"
        )

    # 常量时间比较，防侧信道计时攻击
    if not secrets.compare_digest(str(cached_code), str(body.code)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码错误"
        )

    return success({
        "message": "验证码验证成功",
        "email": body.email,
        "verified": True
    })


@router.post("/reset-password")
@limiter.limit(password_reset_limit)
async def reset_password(
    request: Request,
    body: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    cached_code = cache_get(get_code_cache_key(body.email))
    if not cached_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码已过期或不存在"
        )

    # 常量时间比较，防侧信道计时攻击
    if not secrets.compare_digest(str(cached_code), str(body.code)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码错误"
        )

    user = db.query(User).filter(User.email == request.email.lower()).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    if len(request.new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="密码长度至少8位"
        )

    user.password_hash = get_password_hash(request.new_password)
    user.updated_at = datetime.now(timezone.utc)
    cache_delete(get_code_cache_key(request.email))
    cache_delete(get_attempts_cache_key(request.email))
    db.commit()

    write_operation_log(
        db,
        operation="password_reset_completed",
        current_user=user,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        status_code=status.HTTP_200_OK,
    )

    logger.info("Password reset successful for user %s", user.id)

    return success({
        "message": "密码重置成功",
        "user_id": user.id
    })


@router.post("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not verify_password(request.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="旧密码错误"
        )

    if len(request.new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="密码长度至少8位"
        )

    if verify_password(request.new_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能与旧密码相同"
        )

    current_user.password_hash = get_password_hash(request.new_password)
    current_user.updated_at = datetime.now(timezone.utc)
    db.commit()

    write_operation_log(
        db,
        operation="password_change_completed",
        current_user=current_user,
        resource_type="user",
        resource_id=current_user.id,
        resource_name=current_user.username,
        status_code=status.HTTP_200_OK,
    )

    logger.info("Password changed for user %s", current_user.id)

    return success({
        "message": "密码修改成功",
        "user_id": current_user.id
    })
