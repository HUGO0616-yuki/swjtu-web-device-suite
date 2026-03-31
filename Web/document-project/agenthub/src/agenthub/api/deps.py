"""API 依赖注入。"""

from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.database import get_session


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """获取数据库会话。"""
    async for session in get_session():
        yield session
