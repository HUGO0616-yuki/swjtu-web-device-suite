# -*- coding: utf-8 -*-
"""
Document Backend - Configuration Management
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
    """Application configuration"""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore"
    )

    # Service configuration
    SERVICE_NAME: str = "document"
    SERVICE_PORT: int = 8003
    APP_ENV: str = "development"

    # Database configuration
    DATABASE_URL: str = "mysql+pymysql://root:password@localhost:3306/document_db"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 10
    ENABLE_STARTUP_COMPAT_REPAIR: bool = False
    REQUIRED_SCHEMA_VERSION: str = "007"

    # Debug mode
    DEBUG: bool = False
    TESTING: bool = False

    # Redis configuration
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_PASSWORD: str = ""  # Redis密码（可选）
    REDIS_PREFIX: str = "document:"
    REDIS_CACHE_TTL: int = 3600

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

    # Shared Backend service
    SHARED_SERVICE_URL: str = "http://localhost:8011"

    # 内部API密钥（服务间通信认证，需与 shared-service 保持一致）
    INTERNAL_API_KEY: str = ""

    # JWT配置 - 用于内部验证，需与 shared-service 保持一致
    SECRET_KEY: str

    # File upload configuration
    UPLOAD_DIR: str = "/app/uploads"
    MAX_FILE_SIZE: int = 52428800  # 50MB (deprecated, use MAX_UPLOAD_SIZE_MB)
    MAX_UPLOAD_SIZE_MB: int = 0  # 0 表示不限制上传大小；仅受磁盘剩余空间约束
    CHUNK_SIZE: int = 1024 * 1024  # 1MB chunks for streaming upload

    # List type configurations - stored as string, parsed at runtime
    ALLOWED_FILE_TYPES: Optional[str] = None
    ALLOWED_MIME_TYPES: Optional[str] = None
    CORS_ORIGINS: Optional[str] = None

    # Log configuration
    LOG_LEVEL: str = "INFO"
    ALLOW_IN_MEMORY_CACHE_FALLBACK: bool = False

    def _parse_list(self, value: Optional[str], default: List[str]) -> List[str]:
        """Parse a JSON or comma-separated string into a list"""
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return [item.strip() for item in value.split(",")]
        return default

    def get_allowed_file_types(self) -> List[str]:
        """Get allowed file types list"""
        return self._parse_list(self.ALLOWED_FILE_TYPES, [
            # Documents
            ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".rtf", ".odt",
            # Images
            ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp", ".tiff",
            # Archives
            ".zip", ".rar", ".7z", ".tar", ".gz",
            # Video formats
            ".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv",
            # Audio formats
            ".mp3", ".wav", ".flac", ".aac",
            # CAD/Engineering
            ".dwg", ".dxf", ".step", ".stp", ".igs", ".iges",
            # Code/Data
            ".json", ".xml", ".csv", ".md"
        ])

    def get_allowed_mime_types(self) -> List[str]:
        """Get allowed MIME types list"""
        return self._parse_list(self.ALLOWED_MIME_TYPES, [
            # Documents
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.ms-powerpoint",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "text/plain",
            "text/csv",
            "text/markdown",
            "application/json",
            "application/xml",
            "text/xml",
            # Images
            "image/png",
            "image/jpeg",
            "image/gif",
            "image/svg+xml",
            "image/bmp",
            "image/webp",
            "image/tiff",
            # Archives
            "application/zip",
            "application/x-rar-compressed",
            "application/x-7z-compressed",
            "application/x-tar",
            "application/gzip",
            # Video
            "video/mp4",
            "video/quicktime",
            "video/x-msvideo",
            "video/x-matroska",
            "video/webm",
            "video/x-flv",
            "video/x-ms-wmv",
            # Audio
            "audio/mpeg",
            "audio/wav",
            "audio/flac",
            "audio/aac",
            # CAD (often application/octet-stream)
            "application/acad",
            "application/x-acad",
            "application/autocad_dwg",
            "image/vnd.dxf",
            "application/dxf",
            # Generic binary
            "application/octet-stream",
        ])

    def get_cors_origins(self) -> List[str]:
        """Get CORS origins list"""
        return self._parse_list(self.CORS_ORIGINS, [
            "http://localhost:5173",
            "http://localhost:3002",
            "http://localhost:80",
            "http://localhost"
        ])

    def is_production_like(self) -> bool:
        return self.APP_ENV.lower() not in {"development", "dev", "local", "test"}

    def allow_in_memory_cache_fallback(self) -> bool:
        return self.ALLOW_IN_MEMORY_CACHE_FALLBACK or not self.is_production_like()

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
            if self.ALLOW_IN_MEMORY_CACHE_FALLBACK:
                raise RuntimeError("生产环境禁止开启 Redis 内存回退缓存")
            if not self.INTERNAL_API_KEY or len(self.INTERNAL_API_KEY) < 32:
                raise RuntimeError("INTERNAL_API_KEY 未配置或过短（至少32字符），拒绝在生产环境启动")


# Global configuration instance
settings = Settings()
