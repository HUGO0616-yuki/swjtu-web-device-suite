"""
Document Backend - 配置管理
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """应用配置"""

    # 服务配置
    SERVICE_NAME: str = "document"
    SERVICE_PORT: int = 8003
    APP_ENV: str = "development"
    DEBUG: bool = True

    # 数据库配置
    DATABASE_URL: str = "mysql+pymysql://document_user:document_password@localhost:3308/document_db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    # Redis配置
    REDIS_URL: str = "redis://localhost:6381/2"
    REDIS_PREFIX: str = "document:"
    REDIS_CACHE_TTL: int = 3600  # 1小时

    # Shared Backend服务
    SHARED_SERVICE_URL: str = "http://localhost:8011/internal"

    # 文件上传配置
    UPLOAD_DIR: str = "/app/uploads"
    MAX_FILE_SIZE: int = 52428800  # 50MB
    ALLOWED_FILE_TYPES: List[str] = [
        ".pdf", ".doc", ".docx", ".xls", ".xlsx",
        ".txt", ".png", ".jpg", ".jpeg", ".gif"
    ]

    # CORS配置
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3002",
        "http://localhost:80",
        "http://localhost"
    ]

    # 日志配置
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = True


# 全局配置实例
settings = Settings()
