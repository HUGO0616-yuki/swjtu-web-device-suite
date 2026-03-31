"""路径工具函数。

处理 WSL/Windows 路径转换和环境检测。
"""

from __future__ import annotations

import os
import platform
import re
from pathlib import Path, PurePosixPath, PureWindowsPath


def is_wsl() -> bool:
    """检测当前是否运行在 WSL 环境中。"""
    if platform.system() != "Linux":
        return False
    try:
        with open("/proc/version", "r") as f:
            return "microsoft" in f.read().lower()
    except (FileNotFoundError, PermissionError):
        return False


def is_windows() -> bool:
    """检测当前是否运行在 Windows 环境中。"""
    return platform.system() == "Windows"


def wsl_to_windows_path(wsl_path: str) -> str:
    """将 WSL 路径转换为 Windows 路径。

    示例: /home/user/project -> \\\\wsl$\\Ubuntu\\home\\user\\project
    """
    if not wsl_path.startswith("/"):
        return wsl_path

    # 尝试使用 wslpath 命令
    if is_wsl():
        try:
            import subprocess
            result = subprocess.run(
                ["wslpath", "-w", wsl_path],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

    # 回退: 简单转换
    distro = _detect_wsl_distro()
    return f"\\\\wsl$\\{distro}{wsl_path}"


def windows_to_wsl_path(win_path: str) -> str:
    """将 Windows 路径转换为 WSL 路径。

    示例: C:\\Users\\test -> /mnt/c/Users/test
    """
    if is_wsl():
        try:
            import subprocess
            result = subprocess.run(
                ["wslpath", "-u", win_path],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

    # 回退: C:\... -> /mnt/c/...
    match = re.match(r"^([A-Za-z]):[/\\](.*)", win_path)
    if match:
        drive = match.group(1).lower()
        rest = match.group(2).replace("\\", "/")
        return f"/mnt/{drive}/{rest}"

    return win_path


def ensure_dir(path: str | Path) -> Path:
    """确保目录存在，不存在则创建。"""
    p = Path(os.path.expanduser(str(path)))
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_default_data_dir() -> Path:
    """获取默认数据目录。"""
    if is_windows():
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path.home()

    data_dir = base / ".agenthub"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def resolve_project_path(path: str) -> str:
    """解析项目路径，处理相对路径和用户目录。"""
    expanded = os.path.expanduser(path)
    return os.path.abspath(expanded)


def _detect_wsl_distro() -> str:
    """检测 WSL 发行版名称。"""
    try:
        with open("/etc/os-release", "r") as f:
            for line in f:
                if line.startswith("NAME="):
                    name = line.split("=", 1)[1].strip().strip('"')
                    return name.replace(" ", "")
    except (FileNotFoundError, PermissionError):
        pass
    return "Ubuntu"
