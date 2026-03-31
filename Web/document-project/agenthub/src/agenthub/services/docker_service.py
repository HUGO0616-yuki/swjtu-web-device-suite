"""Docker 沙箱服务。

提供 Docker 宣器化隔离运行环境:
- 检查 Docker 是否可用
- 创建/销毁沙箱容器
- 在沙箱内执行命令
- 粙碎/清理资源
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DockerSandboxConfig:
    """Docker 沙箱配置。"""

    image: str = "agenthub-sandbox:latest"
    workdir: str = "/workspace"
    memory_limit: str = "2g"
    cpu_limit: int = 2
    network_mode: str = "bridge"
    auto_remove: bool = True
    env: dict[str, str] | None = None
    volumes: dict[str, str] | None = None


@dataclass(frozen=True)
class DockerSandboxInfo:
    """Docker 沙箱运行信息。"""

    container_id: str
    name: str
    status: str
    image: str
    workdir_mount: str
    created_at: str


class DockerSandbox:
    """Docker 沙箱管理器。

    使用 Docker 容器隔离运行 Agent 任务:
    1. 为每个任务创建独立的容器
    2. 挂载项目目录到容器内
    3. 在容器内执行 Agent 命令
    4. 任务完成后自动清理容器
    """

    def __init__(self, config: DockerSandboxConfig | None = None) -> None:
        self._config = config or DockerSandboxConfig()
        self._containers: dict[str, DockerSandboxInfo] = {}

    async def is_available(self) -> bool:
        """检查 Docker 是否可用。"""
        try:
            proc = await asyncio.create_subprocess_exec(
                "docker", "info",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.wait()
            return proc.returncode == 0
        except FileNotFoundError:
            return False
        except Exception as exc:
            logger.warning("Docker check failed: %s", exc)
            return False

    async def create_sandbox(
        self,
        project_path: str,
        command: list[str],
        env: dict[str, str] | None = None,
    ) -> DockerSandboxInfo:
        """创建并启动沙箱容器。

        参数:
            project_path: 项目路径 (将挂载到容器)
            command: 容器内执行的命令
            env: 额外环境变量

        返回:
            DockerSandboxInfo
        """
        sandbox_id = uuid.uuid4().hex[:12]
        container_name = f"agenthub-sandbox-{sandbox_id}"

        workdir = f"{self._config.workdir}/{sandbox_id}"

        run_env: dict[str, str] = {
            **(self._config.env or {}),
            **(env or {}),
        }

        volumes_map = {
            project_path: {"bind": workdir, "mode": "rw"},
        }
        if self._config.volumes:
            volumes_map.update(self._config.volumes)

        cmd = [
            "docker", "run",
            "--name", container_name,
            "--rm" if self._config.auto_remove else "",
            "-m", self._config.memory_limit,
            "--cpus", str(self._config.cpu_limit),
            "--network", self._config.network_mode,
            "-w", f"{project_path}:{workdir}",
            "-e", f"AGENTHUB_SANDBOX=true",
        ]

        for key, val in run_env.items():
            cmd.extend(["-e", f"{key}={val}"])

        for src, dst in volumes_map.items():
            if isinstance(dst, dict):
                cmd.extend(["-v", f"{src}:{dst['bind']}"])
            else:
                cmd.extend(["-v", f"{src}:{dst}"])

        cmd.extend(["--", self._config.image])
        cmd.extend(command)

        # 过滤空字符串
        cmd = [c for c in cmd if c]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        info = DockerSandboxInfo(
            container_id=container_name,
            name=container_name,
            status="running",
            image=self._config.image,
            workdir_mount=workdir,
            created_at=_now_iso(),
        )
        self._containers[container_name] = info
        return info

    async def stop_sandbox(self, container_name: str) -> bool:
        """停止沙箱容器。"""
        if container_name in self._containers:
            del self._containers[container_name]

        try:
            proc = await asyncio.create_subprocess_exec(
                "docker", "stop", container_name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.wait()
            return proc.returncode == 0
        except Exception as exc:
            logger.warning("Failed to stop container %s: %s", container_name, exc)
            return False

    async def get_sandbox_status(self, container_name: str) -> str:
        """获取沙箱容器状态。"""
        try:
            proc = await asyncio.create_subprocess_exec(
                "docker", "inspect", "--format", "{{.State.Status}}",
                container_name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.wait()
            if proc.returncode == 0:
                return (await proc.stdout.read()).decode().strip()
        except Exception:
            pass
        return "unknown"

    async def cleanup_all(self) -> int:
        """清理所有沙箱容器。

        返回:
            int 清理的容器数量
        """
        count = 0
        for name in list(self._containers.keys()):
            if await self.stop_sandbox(name):
                count += 1
        return count

    async def execute_in_sandbox(
        self,
        container_name: str,
        command: list[str],
        timeout: int = 300,
    ) -> tuple[int, str]:
        """在沙箱容器内执行命令。

        返回:
            (return_code, output)
        """
        full_cmd = ["docker", "exec", container_name] + command
        try:
            proc = await asyncio.create_subprocess_exec(
                *full_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=timeout,
            )
            return proc.returncode or 0, stdout.decode(errors="ignore")
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except Exception:
                pass
            return -1, "timeout"
        except Exception as exc:
            return -1, str(exc)


def _now_iso() -> str:
    from datetime import datetime
    return datetime.now().isoformat()
