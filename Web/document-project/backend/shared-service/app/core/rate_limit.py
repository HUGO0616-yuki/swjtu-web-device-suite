"""
Rate limiting configuration module.

Uses slowapi to provide IP-level rate limiting for FastAPI.
Falls back to in-memory storage when Redis is unavailable.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request

from app.config import settings


def get_identifier(request: Request) -> str:
    """Get unique identifier for the request (IP address)."""
    return get_remote_address(request)


def _get_storage_uri() -> str:
    """Get storage URI for rate limiter backend."""
    redis_url = settings.get_redis_url_with_password()
    try:
        import redis as _redis
        client = _redis.from_url(redis_url, socket_connect_timeout=2)
        client.ping()
        return redis_url
    except Exception:
        print("[INFO] Rate limiter: Redis unavailable, using in-memory storage")
        return "memory://"


_storage_uri = _get_storage_uri()

limiter = Limiter(
    key_func=get_identifier,
    default_limits=["200/minute"],
    storage_uri=_storage_uri,
    headers_enabled=True,
)


auth_limit = "10/minute"
password_reset_limit = "3/5minutes"
api_limit = "100/minute"
upload_limit = "20/minute"
admin_limit = "50/minute"
