"""Git 工具函数。

提供 Git 操作的封装，包括 worktree 管理。
"""

from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Any

from agenthub.utils.process_helper import run_command


async def is_git_repo(path: str) -> bool:
    """检查路径是否为 Git 仓库。"""
    returncode, _, _ = await run_command(
        ["git", "rev-parse", "--git-dir"],
        cwd=path,
        timeout=5,
    )
    return returncode == 0


async def get_current_branch(path: str) -> str | None:
    """获取当前分支名。"""
    returncode, stdout, _ = await run_command(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=path,
        timeout=5,
    )
    return stdout.strip() if returncode == 0 else None


async def get_repo_root(path: str) -> str | None:
    """获取仓库根目录。"""
    returncode, stdout, _ = await run_command(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=path,
        timeout=5,
    )
    return stdout.strip() if returncode == 0 else None


async def list_worktrees(path: str) -> list[dict[str, str]]:
    """列出仓库的所有 worktree。"""
    returncode, stdout, _ = await run_command(
        ["git", "worktree", "list", "--porcelain"],
        cwd=path,
        timeout=10,
    )
    if returncode != 0:
        return []

    worktrees: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in stdout.strip().split("\n"):
        if not line:
            if current:
                worktrees.append(current)
                current = {}
            continue

        parts = line.split(" ", 1)
        if parts[0] == "worktree":
            current["path"] = parts[1]
        elif parts[0] == "HEAD":
            current["head"] = parts[1]
        elif parts[0] == "branch":
            current["branch"] = parts[1]

    if current:
        worktrees.append(current)

    return worktrees


async def create_worktree(
    repo_path: str,
    branch_name: str,
    target_dir: str | None = None,
    base_ref: str | None = None,
) -> dict[str, str]:
    """创建 Git worktree。

    参数:
        repo_path: 仓库路径
        branch_name: 新分支名
        target_dir: 目标目录 (留空自动生成)
        base_ref: 基于的引用 (默认当前 HEAD)

    返回:
        包含 path, branch 的字典

    异常:
        RuntimeError: worktree 创建失败
    """
    if not target_dir:
        # 自动生成 worktree 路径
        unique_id = uuid.uuid4().hex[:8]
        repo_name = Path(repo_path).name
        parent_dir = Path(repo_path).parent
        target_dir = str(parent_dir / f".worktrees/{repo_name}-{unique_id}")

    cmd = ["git", "worktree", "add", "-b", branch_name]

    if base_ref:
        cmd.append(base_ref)

    cmd.extend([target_dir])

    returncode, stdout, stderr = await run_command(
        cmd,
        cwd=repo_path,
        timeout=30,
    )

    if returncode != 0:
        raise RuntimeError(f"创建 worktree 失败: {stderr}")

    return {
        "path": target_dir,
        "branch": branch_name,
    }


async def remove_worktree(
    repo_path: str,
    worktree_path: str,
    force: bool = False,
) -> bool:
    """移除 Git worktree。"""
    cmd = ["git", "worktree", "remove", worktree_path]
    if force:
        cmd.append("--force")

    returncode, _, stderr = await run_command(
        cmd,
        cwd=repo_path,
        timeout=15,
    )
    return returncode == 0


async def generate_branch_name(prefix: str = "agenthub/") -> str:
    """生成唯一的分支名。"""
    unique_id = uuid.uuid4().hex[:8]
    return f"{prefix}session-{unique_id}"


async def get_git_status(path: str) -> dict[str, Any]:
    """获取 Git 状态信息。"""
    returncode, stdout, _ = await run_command(
        ["git", "status", "--porcelain=v1", "--branch"],
        cwd=path,
        timeout=10,
    )
    if returncode != 0:
        return {"clean": False, "branch": None, "files": []}

    lines = stdout.strip().split("\n")
    branch = None
    files: list[dict[str, str]] = []

    for line in lines:
        if line.startswith("## "):
            branch = line[3:].split("...")[0]
        elif len(line) >= 3:
            files.append({
                "status": line[:2].strip(),
                "path": line[3:],
            })

    return {
        "clean": len(files) == 0,
        "branch": branch,
        "files": files,
    }
