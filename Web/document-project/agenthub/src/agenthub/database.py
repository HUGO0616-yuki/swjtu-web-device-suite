"""数据库连接管理。

基于 SQLAlchemy 2.0 async 引擎，支持 SQLite 和 PostgreSQL。
"""

from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from agenthub.config import ConfigManager


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类。"""

    pass


_engine = None
_session_factory = None


async def init_db(config_path: str | None = None) -> None:
    """初始化数据库引擎和表结构。"""
    global _engine, _session_factory

    config = ConfigManager(config_path).load()
    db_config = config.database

    db_path = Path(db_config.path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    url = f"sqlite+aiosqlite:///{db_path}"

    _engine = create_async_engine(
        url,
        echo=False,
        pool_pre_ping=True,
    )

    _session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """获取异步数据库会话。"""
    if _session_factory is None:
        await init_db()

    async with _session_factory() as session:
        yield session


async def close_db() -> None:
    """关闭数据库引擎。"""
    global _engine, _session_factory

    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
