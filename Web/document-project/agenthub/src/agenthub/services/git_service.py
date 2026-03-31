"""Git 服务。

管理 Git Worktree 的创建、移除和分支操作。
支持并发 worktree 操作。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from agenthub.config import ConfigManager
from agenthub.utils.git_helper import (
    create_worktree,
    generate_branch_name,
    is_git_repo,
    remove_worktree,
)
from agenthub.utils.path_helper import resolve_project_path


@dataclass(frozen=True)
class WorktreeInfo:
    """Worktree 信息 (不可变)。"""

    path: str
    branch: str


class GitService:
    """Git 服务，管理 Worktree 生命周期。

    支持并发操作，每个 worktree 有唯一分支名。
    """

    def __init__(self, config_path: str | None = None) -> None:
        config = ConfigManager(config_path).load()
        self._worktree_base = config.git.worktree_base_dir
        self._branch_prefix = config.git.branch_prefix
        self._auto_cleanup = config.git.auto_cleanup
        self._lock = asyncio.Lock()

    async def create_session_worktree(
        self,
        project_path: str,
        base_ref: str | None = None,
    ) -> WorktreeInfo | None:
        """为会话创建 worktree。

        参数:
            project_path: 项目路径
            base_ref: 基础引用 (默认 HEAD)

        返回:
            WorktreeInfo 或 None (如果不是 Git 仓库)
        """
        resolved = resolve_project_path(project_path)
        if not await is_git_repo(resolved):
            return None

        async with self._lock:
            branch = await generate_branch_name(self._branch_prefix)

        target_dir = self._resolve_target_dir(resolved)

        result = await create_worktree(
            repo_path=resolved,
            branch_name=branch,
            target_dir=target_dir,
            base_ref=base_ref,
        )

        return WorktreeInfo(
            path=result["path"],
            branch=result["branch"],
        )

    async def remove_session_worktree(
        self,
        project_path: str,
        worktree_path: str,
    ) -> bool:
        """移除会话的 worktree。"""
        if not self._auto_cleanup:
            return True

        resolved = resolve_project_path(project_path)
        return await remove_worktree(resolved, worktree_path, force=True)

    def _resolve_target_dir(self, project_path: str) -> str | None:
        """解析 worktree 目标目录。"""
        if not self._worktree_base:
            return None
        from pathlib import Path
        import uuid
        base = Path(self._worktree_base).expanduser()
        repo_name = Path(project_path).name
        unique_id = uuid.uuid4().hex[:8]
        return str(base / f"{repo_name}-{unique_id}")
