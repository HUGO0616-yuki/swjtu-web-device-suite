"""
安全功能：JWT认证和密码哈希
"""
from datetime import datetime, timedelta, timezone
import hashlib
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.exc import InvalidTokenError, UnknownHashError

from app.config import settings
from app.redis_client import cache_get, cache_set

# 密码哈希上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _get_revoked_token_key(token: str) -> str:
    return f"auth:revoked:{hashlib.sha256(token.encode('utf-8')).hexdigest()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    验证密码

    Args:
        plain_password: 明文密码
        hashed_password: 哈希密码

    Returns:
        bool: 是否匹配
    """
    if not plain_password or not hashed_password:
        return False

    if not isinstance(plain_password, str) or not isinstance(hashed_password, str):
        return False

    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (UnknownHashError, InvalidTokenError, TypeError, ValueError):
        return False


def _get_jwt_config() -> tuple[str, str]:
    secret_key = getattr(settings, "SECRET_KEY", None)
    algorithm = getattr(settings, "ALGORITHM", "HS256")

    if not isinstance(secret_key, str) or not secret_key:
        raise RuntimeError("SECRET_KEY 未配置")
    if not isinstance(algorithm, str) or not algorithm:
        algorithm = "HS256"

    return secret_key, algorithm


def get_password_hash(password: str) -> str:
    """
    生成密码哈希

    Args:
        password: 明文密码

    Returns:
        str: 哈希密码
    """
    return pwd_context.hash(password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    创建访问Token

    Args:
        data: Token数据（通常包含sub: user_id）
        expires_delta: 过期时间增量

    Returns:
        str: JWT Token
    """
    to_encode = data.copy()

    # 设置过期时间
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": expire,
        "iat": now,
        "type": "access"
    })

    # 生成Token
    secret_key, algorithm = _get_jwt_config()
    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=algorithm)
    return encoded_jwt


def create_refresh_token(data: Dict[str, Any]) -> str:
    """
    创建刷新Token

    Args:
        data: Token数据

    Returns:
        str: JWT Token
    """
    to_encode = data.copy()

    # 刷新Token有效期更长
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode.update({
        "exp": expire,
        "iat": now,
        "type": "refresh"
    })

    secret_key, algorithm = _get_jwt_config()
    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=algorithm)
    return encoded_jwt


def verify_token(token: str, token_type: str = "access") -> Optional[Dict[str, Any]]:
    """
    验证Token

    Args:
        token: JWT Token
        token_type: Token类型（access或refresh）

    Returns:
        Token payload，验证失败返回None
    """
    try:
        if cache_get(_get_revoked_token_key(token)):
            return None

        secret_key, algorithm = _get_jwt_config()
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])

        # 检查Token类型
        if payload.get("type") != token_type:
            return None

        return payload
    except JWTError:
        return None


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    解码Token（不验证类型）

    Args:
        token: JWT Token

    Returns:
        Token payload，解码失败返回None
    """
    try:
        secret_key, algorithm = _get_jwt_config()
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        return payload
    except JWTError:
        return None


def revoke_token(token: str, payload: Optional[Dict[str, Any]] = None) -> bool:
    """Revoke a token until its expiration time."""
    if payload is None:
        payload = decode_token(token)
    if payload is None:
        return False

    exp = payload.get("exp")
    if exp is None:
        return False

    ttl = max(int(exp - datetime.now(timezone.utc).timestamp()), 1)
    return cache_set(_get_revoked_token_key(token), "1", ttl=ttl)
