"""
内部认证API（供其他服务调用）
"""
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.core.deps import verify_internal_api_key
from app.core.security import verify_token as verify_access_token
from app.models.user import User, Role, UserRole

router = APIRouter(dependencies=[Depends(verify_internal_api_key)])


class TokenVerifyRequest(BaseModel):
    """Token验证请求"""
    token: str


class TokenVerifyResponse(BaseModel):
    """Token验证响应"""
    user_id: int
    username: str
    email: str = None
    status: int
    roles: list


@router.post("/auth/verify", response_model=TokenVerifyResponse)
async def verify_token(
    request_data: TokenVerifyRequest,
    db: Session = Depends(get_db)
):
    """
    验证Token并返回用户信息

    供Monitor和Document服务调用的内部API

    Args:
        request_data: 包含token的请求
        db: 数据库会话

    Returns:
        TokenVerifyResponse: 用户信息

    Raises:
        HTTPException: Token无效
    """
    # 解码Token
    payload = verify_access_token(request_data.token, token_type="access")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

    # 获取用户信息
    username = payload.get("sub")
    user = db.query(User).filter(User.username == username).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    # 检查用户状态
    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is disabled"
        )

    # 获取用户角色
    user_roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == user.id
    ).all()
    role_codes = [role.code for role in user_roles]

    return TokenVerifyResponse(
        user_id=user.id,
        username=user.username,
        email=user.email,
        status=user.status,
        roles=role_codes
    )


@router.get("/users/{user_id}")
async def get_user_info(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    获取用户信息

    供Monitor和Document服务调用

    Args:
        user_id: 用户ID
        db: 数据库会话

    Returns:
        用户信息
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "phone": user.phone,
        "nickname": user.nickname,
        "status": user.status
    }


@router.get("/users/{user_id}/roles")
async def get_user_roles(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    获取用户角色列表

    供Monitor和Document服务调用

    Args:
        user_id: 用户ID
        db: 数据库会话

    Returns:
        角色列表
    """
    # 验证用户存在
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # 查询角色
    user_roles = db.query(Role).join(UserRole, UserRole.role_id == Role.id).filter(
        UserRole.user_id == user_id
    ).all()

    roles = [
        {"id": role.id, "name": role.name, "code": role.code}
        for role in user_roles
    ]

    return {"roles": roles}
