"""测试配置和共享 fixture。"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from agenthub.database import Base


@pytest.fixture
def temp_dir():
    """创建临时目录。"""
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest_asyncio.fixture
async def db_engine():
    """创建测试用 SQLite 异步引擎。"""
    db_path = os.path.join(tempfile.gettempdir(), "agenthub_test.db")
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest_asyncio.fixture
async def db_session(db_engine):
    """创建测试用数据库会话。"""
    factory = async_sessionmaker(
        db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with factory() as session:
        yield session
        await session.rollback()
