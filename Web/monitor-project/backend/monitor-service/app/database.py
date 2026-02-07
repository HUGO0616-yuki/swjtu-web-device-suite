"""
数据库连接模块
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator

from app.config import settings

# 创建数据库引擎（支持40台设备，约40-60并发连接）
engine = create_engine(
    settings.DATABASE_URL,
    # 连接池配置
    pool_size=15,              # 连接池大小（核心连接数）
    max_overflow=25,           # 最大溢出连接数（总共支持40个连接）
    pool_recycle=3600,         # 1小时回收连接，避免MySQL超时
    pool_pre_ping=True,        # 连接前检查有效性
    pool_timeout=30,           # 获取连接超时30秒

    # 字符集配置
    connect_args={"charset": "utf8mb4"},

    # 开发环境打印SQL
    echo=settings.DEBUG,
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基类
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    获取数据库会话（依赖注入）

    用法:
        @app.get("/users")
        def get_users(db: Session = Depends(get_db)):
            return db.query(User).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库表"""
    Base.metadata.create_all(bind=engine)
