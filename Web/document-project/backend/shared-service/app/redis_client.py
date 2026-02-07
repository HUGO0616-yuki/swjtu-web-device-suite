"""
Shared Backend - Redis客户端
"""
import redis
import json
from typing import Optional, Any
from app.config import settings

# 创建Redis客户端
redis_client = redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    encoding="utf-8"
)


def get_cache_key(key: str) -> str:
    """
    生成带前缀的缓存key

    Args:
        key: 原始key

    Returns:
        str: 带前缀的完整key
    """
    return f"{settings.REDIS_PREFIX}{key}"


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
        print(f"Redis set error: {e}")
        return False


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
            return None

        # 尝试解析JSON
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    except Exception as e:
        print(f"Redis get error: {e}")
        return None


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
        print(f"Redis delete error: {e}")
        return False


def cache_delete_pattern(pattern: str) -> int:
    """
    批量删除缓存（支持通配符）

    Args:
        pattern: 匹配模式（如 "user:info:*"）

    Returns:
        int: 删除的key数量
    """
    try:
        full_pattern = get_cache_key(pattern)
        keys = redis_client.keys(full_pattern)
        if keys:
            return redis_client.delete(*keys)
        return 0
    except Exception as e:
        print(f"Redis delete pattern error: {e}")
        return 0


def init_redis():
    """初始化Redis连接"""
    try:
        redis_client.ping()
        print(f"[SUCCESS] Redis连接成功: {settings.REDIS_URL}")
    except Exception as e:
        print(f"[ERROR] Redis连接失败: {e}")
