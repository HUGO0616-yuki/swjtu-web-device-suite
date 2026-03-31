"""进程管理工具。"""

from __future__ import annotations

import asyncio
import os
import signal
from typing import Any

import psutil


def find_processes_by_name(name: str) -> list[dict[str, Any]]:
    """根据进程名查找进程。

    返回:
        进程信息列表，每个包含 pid, name, cmdline, create_time
    """
    results: list[dict[str, Any]] = []
    for proc in psutil.process_iter(["pid", "name", "cmdline", "create_time"]):
        try:
            info = proc.info
            if name.lower() in (info.get("name") or "").lower():
                results.append({
                    "pid": info["pid"],
                    "name": info["name"],
                    "cmdline": info.get("cmdline", []),
                    "create_time": info.get("create_time"),
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return results


def kill_process_tree(pid: int, timeout: float = 5.0) -> bool:
    """终止进程树 (包括子进程)。

    参数:
        pid: 主进程 ID
        timeout: 等待超时 (秒)

    返回:
        是否成功终止
    """
    try:
        parent = psutil.Process(pid)
        children = parent.children(recursive=True)
    except psutil.NoSuchProcess:
        return True

    # 先终止子进程
    for child in children:
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass

    # 再终止主进程
    try:
        parent.terminate()
    except psutil.NoSuchProcess:
        return True

    # 等待退出
    gone, alive = psutil.wait_procs([parent] + children, timeout=timeout)

    # 强制杀死残留进程
    for proc in alive:
        try:
            proc.kill()
        except psutil.NoSuchProcess:
            pass

    return len(alive) == 0


def get_process_resource_usage(pid: int) -> dict[str, float] | None:
    """获取进程资源使用情况。

    返回:
        包含 cpu_percent, memory_mb, num_threads 的字典，或 None
    """
    try:
        proc = psutil.Process(pid)
        return {
            "cpu_percent": proc.cpu_percent(),
            "memory_mb": proc.memory_info().rss / 1024 / 1024,
            "num_threads": proc.num_threads(),
        }
    except psutil.NoSuchProcess:
        return None


async def run_command(
    cmd: list[str],
    cwd: str | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 60.0,
) -> tuple[int, str, str]:
    """异步执行命令并返回结果。

    返回:
        (return_code, stdout, stderr) 元组
    """
    process_env = {**os.environ}
    if env:
        process_env.update(env)

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
        env=process_env,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(),
            timeout=timeout,
        )
        return (
            proc.returncode or 0,
            stdout.decode(errors="replace"),
            stderr.decode(errors="replace"),
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return (-1, "", "命令执行超时")
