"""
Redis缓存策略模块

提供通用的缓存装饰器和缓存管理功能
"""
import json
import logging
from functools import wraps
from typing import Optional, Any, Callable, TypeVar, Tuple
from datetime import timedelta
import redis
import hashlib

from app.redis_client import redis_client

logger = logging.getLogger(__name__)

T = TypeVar('T')


# ==================== 缓存配置 ====================

# 缓存过期时间配置（秒）
CACHE_TTL = {
    'device_list': 300,        # 设备列表：5分钟
    'device_detail': 600,      # 设备详情：10分钟
    'device_state': 60,        # 设备状态：1分钟
    'process_list': 300,       # 进程列表：5分钟
    'process_state': 60,       # 进程状态：1分钟
    'user_info': 1800,         # 用户信息：30分钟
    'user_roles': 1800,        # 用户角色：30分钟
    'alert_rules': 600,        # 告警规则：10分钟
    'alert_stats': 120,        # 告警统计：2分钟
    'dashboard_stats': 180,    # 仪表板统计：3分钟
    'data_stats': 300,         # 数据统计：5分钟
}


# ==================== 缓存键生成 ====================

def build_cache_key(prefix: str, *args, **kwargs) -> str:
    """
    构建缓存键

    Args:
        prefix: 键前缀
        *args: 位置参数
        **kwargs: 关键字参数

    Returns:
        缓存键
    """
    # 如果有参数，哈希处理
    if args or kwargs:
        # 将参数转换为字符串并排序
        params_str = json.dumps([args, sorted(kwargs.items())], sort_keys=True, default=str)
        # 使用SHA256哈希
        params_hash = hashlib.sha256(params_str.encode()).hexdigest()[:16]
        return f"{prefix}:{params_hash}"
    return prefix


def get_device_key(device_id: str) -> str:
    """获取设备缓存键"""
    return f"device:{device_id}"


def get_device_list_key(page: int = 1, page_size: int = 20, **filters) -> str:
    """获取设备列表缓存键"""
    return build_cache_key("device:list", page, page_size, **filters)


def get_user_key(user_id: int) -> str:
    """获取用户缓存键"""
    return f"user:{user_id}"


def get_user_roles_key(user_id: int) -> str:
    """获取用户角色缓存键"""
    return f"user:{user_id}:roles"


def get_device_state_key(device_id: str) -> str:
    """获取设备状态缓存键"""
    return f"device:{device_id}:state"


def get_process_state_key(device_id: str, process_name: str) -> str:
    """获取进程状态缓存键"""
    return f"process:{device_id}:{process_name}"


def get_alert_stats_key() -> str:
    """获取告警统计缓存键"""
    return "alert:stats"


def get_dashboard_stats_key() -> str:
    """获取仪表板统计缓存键"""
    return "dashboard:stats"


# ==================== 缓存装饰器 ====================

def cache_result(prefix: str, ttl: int = 300, key_builder: Optional[Callable] = None):
    """
    缓存函数结果装饰器

    Args:
        prefix: 缓存键前缀
        ttl: 过期时间（秒）
        key_builder: 自定义键生成函数

    Returns:
        装饰器函数
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            # 生成缓存键
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                cache_key = build_cache_key(prefix, *args, **kwargs)

            # 尝试从缓存获取
            try:
                cached_value = redis_client.get(cache_key)
                if cached_value is not None:
                    logger.debug(f"Cache hit: {cache_key}")
                    # 反序列化
                    return json.loads(cached_value)
            except Exception as e:
                logger.warning(f"Cache get error: {e}")

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 存入缓存
            try:
                # 序列化结果
                cached_value = json.dumps(result, default=str)
                redis_client.setex(cache_key, ttl, cached_value)
                logger.debug(f"Cache set: {cache_key}")
            except Exception as e:
                logger.warning(f"Cache set error: {e}")

            return result

        # 添加清除缓存方法
        def cache_clear(*args, **kwargs):
            """清除缓存"""
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                cache_key = build_cache_key(prefix, *args, **kwargs)
            try:
                redis_client.delete(cache_key)
                logger.debug(f"Cache cleared: {cache_key}")
            except Exception as e:
                logger.warning(f"Cache clear error: {e}")

        wrapper.cache_clear = cache_clear
        return wrapper

    return decorator


def cache_async_result(prefix: str, ttl: int = 300, key_builder: Optional[Callable] = None):
    """
    缓存异步函数结果装饰器

    Args:
        prefix: 缓存键前缀
        ttl: 过期时间（秒）
        key_builder: 自定义键生成函数

    Returns:
        装饰器函数
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            # 生成缓存键
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                cache_key = build_cache_key(prefix, *args, **kwargs)

            # 尝试从缓存获取
            try:
                cached_value = redis_client.get(cache_key)
                if cached_value is not None:
                    logger.debug(f"Cache hit: {cache_key}")
                    return json.loads(cached_value)
            except Exception as e:
                logger.warning(f"Cache get error: {e}")

            # 缓存未命中，执行原函数
            result = await func(*args, **kwargs)

            # 存入缓存
            try:
                cached_value = json.dumps(result, default=str)
                redis_client.setex(cache_key, ttl, cached_value)
                logger.debug(f"Cache set: {cache_key}")
            except Exception as e:
                logger.warning(f"Cache set error: {e}")

            return result

        # 添加清除缓存方法
        async def cache_clear(*args, **kwargs):
            """清除缓存"""
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                cache_key = build_cache_key(prefix, *args, **kwargs)
            try:
                redis_client.delete(cache_key)
                logger.debug(f"Cache cleared: {cache_key}")
            except Exception as e:
                logger.warning(f"Cache clear error: {e}")

        wrapper.cache_clear = cache_clear
        return wrapper

    return decorator


# ==================== 缓存管理 ====================

class CacheManager:
    """缓存管理器"""

    @staticmethod
    def get(key: str) -> Optional[Any]:
        """
        获取缓存

        Args:
            key: 缓存键

        Returns:
            缓存值，不存在返回None
        """
        try:
            value = redis_client.get(key)
            if value is not None:
                return json.loads(value)
        except Exception as e:
            logger.warning(f"Cache get error for key '{key}': {e}")
        return None

    @staticmethod
    def set(key: str, value: Any, ttl: int = 300) -> bool:
        """
        设置缓存

        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）

        Returns:
            是否成功
        """
        try:
            serialized = json.dumps(value, default=str)
            redis_client.setex(key, ttl, serialized)
            return True
        except Exception as e:
            logger.warning(f"Cache set error for key '{key}': {e}")
            return False

    @staticmethod
    def delete(key: str) -> bool:
        """
        删除缓存

        Args:
            key: 缓存键

        Returns:
            是否成功
        """
        try:
            redis_client.delete(key)
            return True
        except Exception as e:
            logger.warning(f"Cache delete error for key '{key}': {e}")
            return False

    @staticmethod
    def delete_pattern(pattern: str) -> int:
        """
        批量删除缓存（按模式）

        Args:
            pattern: 键模式（如 "device:*"）

        Returns:
            删除的键数量
        """
        try:
            keys = redis_client.keys(pattern)
            if keys:
                return redis_client.delete(*keys)
            return 0
        except Exception as e:
            logger.warning(f"Cache delete pattern error for '{pattern}': {e}")
            return 0

    @staticmethod
    def exists(key: str) -> bool:
        """
        检查缓存是否存在

        Args:
            key: 缓存键

        Returns:
            是否存在
        """
        try:
            return redis_client.exists(key) > 0
        except Exception as e:
            logger.warning(f"Cache exists error for key '{key}': {e}")
            return False

    @staticmethod
    def expire(key: str, ttl: int) -> bool:
        """
        设置缓存过期时间

        Args:
            key: 缓存键
            ttl: 过期时间（秒）

        Returns:
            是否成功
        """
        try:
            return redis_client.expire(key, ttl)
        except Exception as e:
            logger.warning(f"Cache expire error for key '{key}': {e}")
            return False

    @staticmethod
    def flush_all() -> bool:
        """
        清空所有缓存（谨慎使用）

        Returns:
            是否成功
        """
        try:
            redis_client.flushdb()
            logger.info("All cache flushed")
            return True
        except Exception as e:
            logger.warning(f"Cache flush all error: {e}")
            return False


# ==================== 业务模块缓存 ====================

class DeviceCache:
    """设备缓存管理"""

    @staticmethod
    def get_device(device_id: str) -> Optional[dict]:
        """获取设备缓存"""
        key = get_device_key(device_id)
        return CacheManager.get(key)

    @staticmethod
    def set_device(device_id: str, device_data: dict) -> bool:
        """设置设备缓存"""
        key = get_device_key(device_id)
        return CacheManager.set(key, device_data, CACHE_TTL['device_detail'])

    @staticmethod
    def delete_device(device_id: str) -> bool:
        """删除设备缓存"""
        key = get_device_key(device_id)
        return CacheManager.delete(key)

    @staticmethod
    def get_device_state(device_id: str) -> Optional[dict]:
        """获取设备状态缓存"""
        key = get_device_state_key(device_id)
        return CacheManager.get(key)

    @staticmethod
    def set_device_state(device_id: str, state_data: dict) -> bool:
        """设置设备状态缓存"""
        key = get_device_state_key(device_id)
        return CacheManager.set(key, state_data, CACHE_TTL['device_state'])

    @staticmethod
    def invalidate_all_device_cache(device_id: str) -> int:
        """清除设备的所有相关缓存"""
        pattern = f"device:{device_id}*"
        return CacheManager.delete_pattern(pattern)


class UserCache:
    """用户缓存管理"""

    @staticmethod
    def get_user(user_id: int) -> Optional[dict]:
        """获取用户缓存"""
        key = get_user_key(user_id)
        return CacheManager.get(key)

    @staticmethod
    def set_user(user_id: int, user_data: dict) -> bool:
        """设置用户缓存"""
        key = get_user_key(user_id)
        return CacheManager.set(key, user_data, CACHE_TTL['user_info'])

    @staticmethod
    def delete_user(user_id: int) -> bool:
        """删除用户缓存"""
        key = get_user_key(user_id)
        return CacheManager.delete(key)

    @staticmethod
    def get_user_roles(user_id: int) -> Optional[list]:
        """获取用户角色缓存"""
        key = get_user_roles_key(user_id)
        return CacheManager.get(key)

    @staticmethod
    def set_user_roles(user_id: int, roles: list) -> bool:
        """设置用户角色缓存"""
        key = get_user_roles_key(user_id)
        return CacheManager.set(key, roles, CACHE_TTL['user_roles'])

    @staticmethod
    def delete_user_roles(user_id: int) -> bool:
        """删除用户角色缓存"""
        key = get_user_roles_key(user_id)
        return CacheManager.delete(key)

    @staticmethod
    def invalidate_all_user_cache(user_id: int) -> int:
        """清除用户的所有相关缓存"""
        pattern = f"user:{user_id}*"
        return CacheManager.delete_pattern(pattern)


class AlertCache:
    """告警缓存管理"""

    @staticmethod
    def get_alert_stats() -> Optional[dict]:
        """获取告警统计缓存"""
        key = get_alert_stats_key()
        return CacheManager.get(key)

    @staticmethod
    def set_alert_stats(stats: dict) -> bool:
        """设置告警统计缓存"""
        key = get_alert_stats_key()
        return CacheManager.set(key, stats, CACHE_TTL['alert_stats'])

    @staticmethod
    def delete_alert_stats() -> bool:
        """删除告警统计缓存"""
        key = get_alert_stats_key()
        return CacheManager.delete(key)


class DashboardCache:
    """仪表板缓存管理"""

    @staticmethod
    def get_dashboard_stats() -> Optional[dict]:
        """获取仪表板统计缓存"""
        key = get_dashboard_stats_key()
        return CacheManager.get(key)

    @staticmethod
    def set_dashboard_stats(stats: dict) -> bool:
        """设置仪表板统计缓存"""
        key = get_dashboard_stats_key()
        return CacheManager.set(key, stats, CACHE_TTL['dashboard_stats'])

    @staticmethod
    def delete_dashboard_stats() -> bool:
        """删除仪表板统计缓存"""
        key = get_dashboard_stats_key()
        return CacheManager.delete(key)
