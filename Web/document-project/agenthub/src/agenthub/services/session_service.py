"""会话服务。

管理 Agent 会话的完整生命周期: 创建、运行、停止、删除。
"""

from __future__ import annotations

from datetime import datetime
from typing import AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.adapters.base import AdapterType, SessionConfig
from agenthub.adapters.factory import create_adapter
from agenthub.database import get_session
from agenthub.models.session import Session, SessionStatus
from agenthub.services.git_service import GitService


class SessionService:
    """会话管理服务。"""

    def __init__(self) -> None:
        self._git_service = GitService()
        self._adapters: dict[str, object] = {}

    async def create_session(
        self,
        project_path: str,
        adapter_type: str = "claude_code",
        prompt: str | None = None,
        use_worktree: bool = True,
        db_session: AsyncSession | None = None,
    ) -> Session:
        """创建新的 Agent 会话。

        参数:
            project_path: 项目路径
            adapter_type: Agent 类型
            prompt: 初始提示
            use_worktree: 是否创建 worktree
            db_session: 数据库会话

        返回:
            创建的 Session 对象
        """
        session = Session(
            project_path=project_path,
            adapter_type=adapter_type,
            status=SessionStatus.CREATING,
            prompt=prompt,
        )

        db = db_session or await self._get_db()
        if db_session is None:
            async with db as d:
                return await self._do_create_session(
                    d, session, project_path, adapter_type, prompt, use_worktree,
                )
        return await self._do_create_session(
            db, session, project_path, adapter_type, prompt, use_worktree,
        )

    async def _do_create_session(
        self,
        db: AsyncSession,
        session: Session,
        project_path: str,
        adapter_type: str,
        prompt: str | None,
        use_worktree: bool,
    ) -> Session:
        """执行会话创建。"""
        # 创建 worktree
        worktree_info = None
        if use_worktree:
            worktree_info = await self._git_service.create_session_worktree(project_path)
            if worktree_info:
                session.worktree_path = worktree_info.path
                session.branch_name = worktree_info.branch

        # 获取适配器并启动
        adapter = create_adapter(adapter_type)
        config = SessionConfig(
            project_path=project_path,
            worktree_path=session.worktree_path,
            branch_name=session.branch_name,
            prompt=prompt,
        )

        try:
            info = await adapter.start_session(config)
            session.pid = info.pid
            session.status = SessionStatus.RUNNING
        except Exception as exc:
            session.status = SessionStatus.FAILED
            session.error_message = str(exc)
            # 清理可能创建的 worktree
            if worktree_info:
                await self._git_service.remove_session_worktree(
                    project_path, worktree_info.path,
                )

        db.add(session)
        await db.commit()
        await db.refresh(session)

        return session

    async def stop_session(
        self,
        session_id: str,
        db: AsyncSession | None = None,
    ) -> Session | None:
        """停止会话。"""
        db = db_session or await self._get_db()
        async for d in ([db] if db_session else self._iter_db(db)):
            session = await d.get(Session, session_id)
            if not session:
                return None

            adapter = create_adapter(session.adapter_type)
            await adapter.stop_session(session_id)

            session.status = SessionStatus.STOPPED
            session.finished_at = datetime.now()
            await d.commit()
            await d.refresh(session)
            return session

        return None

    async def get_session(
        self,
        session_id: str,
        db: AsyncSession | None = None,
    ) -> Session | None:
        """获取会话详情。"""
        db = db_session or await self._get_db()
        async for d in ([db] if db_session else self._iter_db(db)):
            return await d.get(Session, session_id)
        return None

    async def list_sessions(
        self,
        status: SessionStatus | None = None,
        db: AsyncSession | None = None,
    ) -> list[Session]:
        """列出会话。"""
        db = db_session or await self._get_db()
        async for d in ([db] if db_session else self._iter_db(db)):
            stmt = select(Session).order_by(Session.created_at.desc())
            if status:
                stmt = stmt.where(Session.status == status)
            result = await d.execute(stmt)
            return list(result.scalars().all())
        return []

    async def delete_session(
        self,
        session_id: str,
        db: AsyncSession | None = None,
    ) -> bool:
        """删除会话及其 worktree。"""
        db = db_session or await self._get_db()
        async for d in ([db] if db_session else self._iter_db(db)):
            session = await d.get(Session, session_id)
            if not session:
                return False

            # 清理 worktree
            if session.worktree_path:
                await self._git_service.remove_session_worktree(
                    session.project_path, session.worktree_path,
                )

            await d.delete(session)
            await d.commit()
            return True
        return False

    async def _get_db(self) -> AsyncGenerator[AsyncSession, None]:
        """获取数据库会话。"""
        async for session in get_session():
            yield session

    async def _iter_db(self, gen: AsyncGenerator[AsyncSession, None]):
        """辅助迭代数据库会话。"""
        async for d in gen:
            yield d
