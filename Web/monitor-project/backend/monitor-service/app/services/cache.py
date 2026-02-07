"""
Redis缓存服务
用于缓存分类列表、文档列表等常用数据
"""
from typing import Optional, Any, List
from json import dumps, loads
from datetime import timedelta

from app.redis_client import redis_client
from app.config import settings


class CacheService:
    """Redis缓存服务"""

    # 缓存键前缀
    KEY_PREFIX = "monitor:"

    # 缓存过期时间（秒）
    TTL = {
        "categories": 3600,      # 分类列表：1小时
        "documents": 300,        # 文档列表：5分钟
        "document_detail": 600,  # 文档详情：10分钟
        "permissions": 1800,     # 权限数据：30分钟
        "user_info": 7200,       # 用户信息：2小时
    }

    @staticmethod
    def _make_key(key: str) -> str:
        """生成完整的缓存键"""
        return f"{CacheService.KEY_PREFIX}{key}"

    @staticmethod
    def get(key: str) -> Optional[Any]:
        """
        获取缓存数据

        Args:
            key: 缓存键

        Returns:
            缓存的数据，如果不存在返回None
        """
        try:
            full_key = CacheService._make_key(key)
            data = redis_client.get(full_key)
            if data:
                return loads(data)
            return None
        except Exception as e:
            print(f"Cache get error: {e}")
            return None

    @staticmethod
    def set(key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存数据

        Args:
            key: 缓存键
            value: 缓存的数据
            ttl: 过期时间（秒），默认使用预设值

        Returns:
            是否设置成功
        """
        try:
            full_key = CacheService._make_key(key)
            data = dumps(value, ensure_ascii=False)

            if ttl is None:
                # 尝试从TTL字典中获取
                for cache_type, seconds in CacheService.TTL.items():
                    if cache_type in key:
                        ttl = seconds
                        break

            if ttl:
                return redis_client.setex(full_key, ttl, data)
            else:
                return redis_client.set(full_key, data)
        except Exception as e:
            print(f"Cache set error: {e}")
            return False

    @staticmethod
    def delete(key: str) -> bool:
        """
        删除缓存

        Args:
            key: 缓存键

        Returns:
            是否删除成功
        """
        try:
            full_key = CacheService._make_key(key)
            return redis_client.delete(full_key)
        except Exception as e:
            print(f"Cache delete error: {e}")
            return False

    @staticmethod
    def delete_pattern(pattern: str) -> int:
        """
        批量删除匹配模式的缓存

        Args:
            pattern: 匹配模式（例如："documents:*"）

        Returns:
            删除的键数量
        """
        try:
            full_pattern = CacheService._make_key(pattern)
            keys = redis_client.keys(full_pattern)
            if keys:
                return redis_client.delete(*keys)
            return 0
        except Exception as e:
            print(f"Cache delete pattern error: {e}")
            return 0

    @staticmethod
    def clear_all() -> bool:
        """
        清空所有缓存

        Returns:
            是否清空成功
        """
        try:
            # 删除所有带前缀的键
            pattern = f"{CacheService.KEY_PREFIX}*"
            keys = redis_client.keys(pattern)
            if keys:
                return redis_client.delete(*keys)
            return True
        except Exception as e:
            print(f"Cache clear all error: {e}")
            return False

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
            full_key = CacheService._make_key(key)
            return redis_client.exists(full_key)
        except Exception as e:
            print(f"Cache exists error: {e}")
            return False


# ============================================
# 特定业务的缓存辅助函数
# ============================================

class CategoryCache:
    """分类缓存管理"""

    PREFIX = "categories"

    @staticmethod
    def get_accessible_cache_key(user_id: int) -> str:
        """获取可访问分类的缓存键"""
        return f"{CategoryCache.PREFIX}:accessible:{user_id}"

    @staticmethod
    def get_tree_cache_key() -> str:
        """获取分类树的缓存键"""
        return f"{CategoryCache.PREFIX}:tree"

    @staticmethod
    def get_accessible(user_id: int) -> Optional[List]:
        """获取用户可访问的分类缓存"""
        key = CategoryCache.get_accessible_cache_key(user_id)
        return CacheService.get(key)

    @staticmethod
    def set_accessible(user_id: int, categories: List) -> bool:
        """设置用户可访问的分类缓存"""
        key = CategoryCache.get_accessible_cache_key(user_id)
        return CacheService.set(key, categories)

    @staticmethod
    def get_tree() -> Optional[List]:
        """获取分类树缓存"""
        key = CategoryCache.get_tree_cache_key()
        return CacheService.get(key)

    @staticmethod
    def set_tree(categories: List) -> bool:
        """设置分类树缓存"""
        key = CategoryCache.get_tree_cache_key()
        return CacheService.set(key, categories)

    @staticmethod
    def invalidate() -> int:
        """清除所有分类相关缓存"""
        return CacheService.delete_pattern(f"{CategoryCache.PREFIX}:*")


class DocumentCache:
    """文档缓存管理"""

    PREFIX = "documents"

    @staticmethod
    def get_list_cache_key(category_id: Optional[int], page: int, page_size: int) -> str:
        """获取文档列表的缓存键"""
        category_str = f"cat{category_id}" if category_id else "all"
        return f"{DocumentCache.PREFIX}:list:{category_str}:{page}:{page_size}"

    @staticmethod
    def get_detail_cache_key(document_id: int) -> str:
        """获取文档详情的缓存键"""
        return f"{DocumentCache.PREFIX}:detail:{document_id}"

    @staticmethod
    def get_my_docs_cache_key(user_id: int, status: Optional[str] = None) -> str:
        """获取我的文档缓存键"""
        status_str = status if status else "all"
        return f"{DocumentCache.PREFIX}:my:{user_id}:{status_str}"

    @staticmethod
    def get_list(category_id: Optional[int], page: int, page_size: int) -> Optional[dict]:
        """获取文档列表缓存"""
        key = DocumentCache.get_list_cache_key(category_id, page, page_size)
        return CacheService.get(key)

    @staticmethod
    def set_list(category_id: Optional[int], page: int, page_size: int, data: dict) -> bool:
        """设置文档列表缓存"""
        key = DocumentCache.get_list_cache_key(category_id, page, page_size)
        return CacheService.set(key, data)

    @staticmethod
    def get_detail(document_id: int) -> Optional[dict]:
        """获取文档详情缓存"""
        key = DocumentCache.get_detail_cache_key(document_id)
        return CacheService.get(key)

    @staticmethod
    def set_detail(document_id: int, data: dict) -> bool:
        """设置文档详情缓存"""
        key = DocumentCache.get_detail_cache_key(document_id)
        return CacheService.set(key, data)

    @staticmethod
    def delete_detail(document_id: int) -> bool:
        """删除文档详情缓存"""
        key = DocumentCache.get_detail_cache_key(document_id)
        return CacheService.delete(key)

    @staticmethod
    def invalidate_list() -> int:
        """清除所有文档列表缓存"""
        return CacheService.delete_pattern(f"{DocumentCache.PREFIX}:list:*")

    @staticmethod
    def invalidate_my_docs(user_id: int) -> int:
        """清除用户的文档缓存"""
        return CacheService.delete_pattern(f"{DocumentCache.PREFIX}:my:{user_id}:*")


class PermissionCache:
    """权限缓存管理"""

    PREFIX = "permissions"

    @staticmethod
    def get_check_cache_key(user_id: int, category_id: int, permission_type: str) -> str:
        """获取权限检查的缓存键"""
        return f"{PermissionCache.PREFIX}:check:{user_id}:{category_id}:{permission_type}"

    @staticmethod
    def get_my_permissions_cache_key(user_id: int) -> str:
        """获取我的权限缓存键"""
        return f"{PermissionCache.PREFIX}:my:{user_id}"

    @staticmethod
    def get_check(user_id: int, category_id: int, permission_type: str) -> Optional[bool]:
        """获取权限检查缓存"""
        key = PermissionCache.get_check_cache_key(user_id, category_id, permission_type)
        return CacheService.get(key)

    @staticmethod
    def set_check(user_id: int, category_id: int, permission_type: str, has_permission: bool) -> bool:
        """设置权限检查缓存"""
        key = PermissionCache.get_check_cache_key(user_id, category_id, permission_type)
        return CacheService.set(key, has_permission)

    @staticmethod
    def get_my_permissions(user_id: int) -> Optional[List]:
        """获取我的权限缓存"""
        key = PermissionCache.get_my_permissions_cache_key(user_id)
        return CacheService.get(key)

    @staticmethod
    def set_my_permissions(user_id: int, permissions: List) -> bool:
        """设置我的权限缓存"""
        key = PermissionCache.get_my_permissions_cache_key(user_id)
        return CacheService.set(key, permissions)

    @staticmethod
    def invalidate_user(user_id: int) -> int:
        """清除用户的所有权限缓存"""
        return CacheService.delete_pattern(f"{PermissionCache.PREFIX}:*:{user_id}*")

    @staticmethod
    def invalidate_category(category_id: int) -> int:
        """清除分类的所有权限缓存"""
        return CacheService.delete_pattern(f"{PermissionCache.PREFIX}:check:*:{category_id}*")
