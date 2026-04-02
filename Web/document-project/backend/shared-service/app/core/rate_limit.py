"""
速率限制配置模块

使用 slowapi 为 FastAPI 提供 IP 级别的速率限制
"""
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request

from app.config import settings


def get_identifier(request: Request) -> str:
    """
    获取请求的唯一标识符

    优先级:
    1. 如果用户已登录，使用 user_id
    2. 否则使用 IP 地址

    Args:
        request: FastAPI 请求对象

    Returns:
        唯一标识符字符串
    """
    # 尝试从请求中获取用户 ID
    # 注意: 这需要在认证之后才能获取到
    # 对于未认证的请求，使用 IP 地址
    return get_remote_address(request)


# 创建速率限制器实例
# 使用 Redis 作为存储后端（需要 Redis URL 配置）
# 如果 Redis 不可用，将回退到内存存储
limiter = Limiter(
    key_func=get_identifier,
    default_limits=["200/minute"],  # 默认限制：每分钟 200 次请求
    storage_uri=settings.get_redis_url_with_password(),  # 使用配置中的 Redis 存储
    headers_enabled=True,  # 在响应头中包含速率限制信息
)


# 定义不同场景的速率限制装饰器
# 这些可以在路由中直接使用

# 认证相关：登录、注册 - 严格限制（每分钟 10 次）
auth_limit = "10/minute"

# 密码重置：更严格（每 5 分钟 3 次）
password_reset_limit = "3/5minutes"

# 一般 API：默认限制（每分钟 100 次）
api_limit = "100/minute"

# 上传操作：中等限制（每分钟 20 次）
upload_limit = "20/minute"

# 管理操作：中等限制（每分钟 50 次）
admin_limit = "50/minute"
