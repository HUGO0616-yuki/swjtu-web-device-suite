"""
Shared Backend - Redis客户端
"""
import redis
import json
import time
from typing import Optional, Any
from app.config import settings

# 创建Redis客户端
redis_client = redis.from_url(
    settings.get_redis_url_with_password(),
    decode_responses=True,
    encoding="utf-8"
)

_fallback_cache: dict[str, tuple[Any, float | None]] = {}


def get_cache_key(key: str) -> str:
    """
    生成带前缀的缓存key

    Args:
        key: 原始key

    Returns:
        str: 带前缀的完整key
    """
    return f"{settings.REDIS_PREFIX}{key}"


def _fallback_set(full_key: str, value: Any, ttl: Optional[int]) -> bool:
    expires_at = time.time() + ttl if ttl is not None else None
    _fallback_cache[full_key] = (value, expires_at)
    return True


def _fallback_get(full_key: str) -> Optional[Any]:
    entry = _fallback_cache.get(full_key)
    if entry is None:
        return None

    value, expires_at = entry
    if expires_at is not None and time.time() >= expires_at:
        _fallback_cache.pop(full_key, None)
        return None
    return value


def _fallback_delete(full_key: str) -> bool:
    return _fallback_cache.pop(full_key, None) is not None


def _can_use_fallback() -> bool:
    return settings.allow_in_memory_cache_fallback()


def _handle_cache_error(operation: str, error: Exception):
    if _can_use_fallback():
        print(f"Redis {operation} error: {error}")
        return
    raise RuntimeError(f"Redis unavailable during {operation}, in-memory fallback disabled") from error


def cache_set(key: str, value: Any, ttl: Optional[int] = None) -> bool:
    """
    设置缓存

    Args:
        key: 缓存key
        value: 缓存值（会自动序列化为JSON）
        ttl: 过期时间（秒），默认使用配置的TTL

    Returns:
        bool: 是否设置成功
    """
    try:
        full_key = get_cache_key(key)
        if ttl is None:
            ttl = settings.REDIS_CACHE_TTL

        if isinstance(value, (dict, list)):
            value = json.dumps(value)

        return redis_client.setex(full_key, ttl, value)
    except Exception as e:
        _handle_cache_error("set", e)
        return _fallback_set(full_key, value, ttl)


def cache_get(key: str) -> Optional[Any]:
    """
    获取缓存

    Args:
        key: 缓存key

    Returns:
        缓存值（自动反序列化JSON），如果不存在返回None
    """
    try:
        full_key = get_cache_key(key)
        value = redis_client.get(full_key)
        if value is None:
            return _fallback_get(full_key)

        # 尝试解析JSON
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    except Exception as e:
        _handle_cache_error("get", e)
        return _fallback_get(full_key)


def cache_delete(key: str) -> bool:
    """
    删除缓存

    Args:
        key: 缓存key

    Returns:
        bool: 是否删除成功
    """
    try:
        full_key = get_cache_key(key)
        return redis_client.delete(full_key) > 0
    except Exception as e:
        _handle_cache_error("delete", e)
        return _fallback_delete(full_key)


def cache_delete_pattern(pattern: str) -> int:
    """
    批量删除缓存（支持通配符）

    使用SCAN迭代代替KEYS命令，避免阻塞Redis单线程。

    Args:
        pattern: 匹配模式（如 "user:info:*"）

    Returns:
        int: 删除的key数量
    """
    try:
        full_pattern = get_cache_key(pattern)
        keys = []
        cursor = 0
        while True:
            cursor, batch = redis_client.scan(cursor, match=full_pattern, count=100)
            keys.extend(batch)
            if cursor == 0:
                break
        if keys:
            return redis_client.delete(*keys)
        return 0
    except Exception as e:
        _handle_cache_error("delete_pattern", e)
        prefix = full_pattern.replace("*", "")
        matched = [key for key in list(_fallback_cache.keys()) if prefix in key]
        for key in matched:
            _fallback_cache.pop(key, None)
        return len(matched)


def check_redis_connection() -> bool:
    try:
        return bool(redis_client.ping())
    except Exception:
        return False


def init_redis():
    """初始化Redis连接"""
    try:
        redis_client.ping()
        print(f"[SUCCESS] Redis连接成功: {settings.REDIS_URL}")
    except Exception as e:
        print(f"[ERROR] Redis连接失败: {e}")
        if not _can_use_fallback():
            raise
