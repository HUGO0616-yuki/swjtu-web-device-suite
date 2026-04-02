"""
Shared Backend - 配置管理
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional
import json
from urllib.parse import urlparse

DEFAULT_SECRET_KEY = "your-secret-key-change-in-production-min-32-chars"
LOCAL_ORIGIN_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}


def _is_local_origin(origin: str) -> bool:
    normalized = (origin or "").strip()
    if not normalized:
        return False
    if normalized == "*":
        return True
    parsed = urlparse(normalized if "://" in normalized else f"http://{normalized}")
    return (parsed.hostname or "").lower() in LOCAL_ORIGIN_HOSTS


class Settings(BaseSettings):
    """应用配置"""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore"
    )

    # 服务配置
    SERVICE_NAME: str = "shared"
    SERVICE_PORT: int = 8011
    APP_ENV: str = "development"
    DEBUG: bool = True
    TESTING: bool = False

    # 数据库配置
    DATABASE_URL: str = "mysql+pymysql://document_shared_user:document_shared_password@localhost:3308/document_shared_db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10
    ENABLE_STARTUP_COMPAT_REPAIR: bool = False
    REQUIRED_SCHEMA_VERSION: str = "007"

    # Redis配置
    REDIS_URL: str = "redis://localhost:6381/0"
    REDIS_PASSWORD: str = ""  # Redis密码（可选）
    REDIS_PREFIX: str = "shared:"
    REDIS_CACHE_TTL: int = 3600  # 1小时

    def get_redis_url_with_password(self) -> str:
        """获取带密码的 Redis URL"""
        if self.REDIS_PASSWORD:
            # 在 URL 中插入密码
            from urllib.parse import urlparse, urlunparse
            parsed = urlparse(self.REDIS_URL)
            # 格式: redis://:password@host:port/db
            netloc = f":{self.REDIS_PASSWORD}@{parsed.hostname}"
            if parsed.port:
                netloc += f":{parsed.port}"
            return urlunparse(parsed._replace(netloc=netloc))
        return self.REDIS_URL

    # JWT配置 - SECRET_KEY 必须通过环境变量配置
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # 初始化管理员账号（生产环境建议显式配置）
    BOOTSTRAP_ADMIN_USERNAME: Optional[str] = None
    BOOTSTRAP_ADMIN_PASSWORD: Optional[str] = None
    BOOTSTRAP_ADMIN_EMAIL: Optional[str] = None
    BOOTSTRAP_ADMIN_NICKNAME: Optional[str] = None
    BOOTSTRAP_ROOT_USERNAME: Optional[str] = None
    BOOTSTRAP_ROOT_PASSWORD: Optional[str] = None
    BOOTSTRAP_ROOT_EMAIL: Optional[str] = None
    BOOTSTRAP_ROOT_NICKNAME: Optional[str] = None

    # CORS配置 - 使用 Optional 并在 validator 中解析
    CORS_ORIGINS: Optional[str] = None

    # 内部API密钥（服务间通信认证）
    INTERNAL_API_KEY: str = ""  # 生产环境必须配置，用于 /internal/* 端点鉴权

    # 日志配置
    LOG_LEVEL: str = "INFO"

    # SMS配置 (阿里云短信服务)
    SMS_ACCESS_KEY_ID: str = ""
    SMS_ACCESS_KEY_SECRET: str = ""
    SMS_SIGN_NAME: str = ""  # 短信签名
    SMS_TEMPLATE_CODE: str = ""  # 短信模板ID
    SMS_REGION_ID: str = "cn-hangzhou"  # 阿里云区域
    SMS_ENABLED: bool = False  # 是否启用短信服务
    SMS_CODE_TTL: int = 300  # 短信验证码有效期(秒)
    ALLOW_DEV_VERIFICATION_CODE_EXPOSURE: bool = False
    ALLOW_IN_MEMORY_CACHE_FALLBACK: bool = False
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 15

    def get_cors_origins(self) -> List[str]:
        """获取 CORS origins 列表"""
        if self.CORS_ORIGINS:
            try:
                return json.loads(self.CORS_ORIGINS)
            except json.JSONDecodeError:
                # 如果不是 JSON，尝试按逗号分割
                return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
        return [
            "http://localhost:5173",
            "http://localhost:3001",
            "http://localhost:3002",
            "http://localhost:80",
            "http://localhost"
        ]

    def is_production_like(self) -> bool:
        return self.APP_ENV.lower() not in {"development", "dev", "local", "test"}

    def allow_in_memory_cache_fallback(self) -> bool:
        return self.ALLOW_IN_MEMORY_CACHE_FALLBACK or not self.is_production_like()

    def should_expose_dev_verification_codes(self) -> bool:
        return self.DEBUG and (self.ALLOW_DEV_VERIFICATION_CODE_EXPOSURE or not self.is_production_like())

    def validate_runtime_security(self) -> None:
        if self.TESTING:
            return

        secret_key = (self.SECRET_KEY or "").strip()
        cors_origins = self.get_cors_origins()
        if self.is_production_like():
            if secret_key == DEFAULT_SECRET_KEY or len(secret_key) < 32:
                raise RuntimeError("SECRET_KEY 未配置为安全值，拒绝在生产环境启动")
            if self.DEBUG:
                raise RuntimeError("DEBUG=true 不允许在生产环境启动")
            if not cors_origins:
                raise RuntimeError("CORS_ORIGINS 未配置，拒绝在生产环境启动")
            if any(_is_local_origin(origin) for origin in cors_origins):
                raise RuntimeError("生产环境禁止使用 localhost/127.0.0.1/* 作为 CORS_ORIGINS")
            if self.ALLOW_DEV_VERIFICATION_CODE_EXPOSURE:
                raise RuntimeError("生产环境禁止开启开发验证码暴露")
            if self.ALLOW_IN_MEMORY_CACHE_FALLBACK:
                raise RuntimeError("生产环境禁止开启 Redis 内存回退缓存")
            if not self.INTERNAL_API_KEY or len(self.INTERNAL_API_KEY) < 32:
                raise RuntimeError("INTERNAL_API_KEY 未配置或过短（至少32字符），拒绝在生产环境启动")


# 全局配置实例
settings = Settings()
