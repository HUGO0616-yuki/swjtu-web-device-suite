"""
Redis 客户端模块
"""
import redis
from typing import Optional
from app.config import settings

# 创建 Redis 连接池
redis_pool = redis.ConnectionPool.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    max_connections=50
)

# 创建 Redis 客户端
redis_client = redis.Redis(connection_pool=redis_pool)


def get_redis() -> redis.Redis:
    """
    获取 Redis 客户端（依赖注入）

    用法:
        @app.get("/cache")
        def get_cache(r: redis.Redis = Depends(get_redis)):
            return r.get("key")
    """
    return redis_client


def init_redis():
    """初始化 Redis 连接"""
    try:
        redis_client.ping()
        print("[SUCCESS] Redis 连接成功")
    except Exception as e:
        print(f"[ERROR] Redis 连接失败: {e}")
