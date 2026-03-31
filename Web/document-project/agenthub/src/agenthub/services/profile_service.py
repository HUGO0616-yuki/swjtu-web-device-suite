"""Profile 配置方案管理服务。

支持多配置方案:
- 创建/切换/删除配置方案
- 方案保存为 TOML 文件到 ~/.agenthub/profiles/
- 不同方案可配置不同的 agent、通知、Docker 参数
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProfileDefinition:
    """配置方案定义。"""

    id: str
    name: str
    description: str = ""
    agent_type: str = "claude_code"
    agent_timeout: int = 600
    max_sessions: int = 5
    git_branch_prefix: str = "agenthub/"
    notification_enabled: bool = False
    notification_level: str = "important"
    docker_enabled: bool = False
    docker_image: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "agent_type": self.agent_type,
            "agent_timeout": self.agent_timeout,
            "max_sessions": self.max_sessions,
            "git_branch_prefix": self.git_branch_prefix,
            "notification_enabled": self.notification_enabled,
            "notification_level": self.notification_level,
            "docker_enabled": self.docker_enabled,
            "docker_image": self.docker_image,
            "extra": self.extra,
        }

    def to_toml_string(self) -> str:
        """将配置方案序列化为 TOML 文本。"""
        lines = [
            f'id = "{self.id}"',
            f'name = "{self.name}"',
            f'description = "{self.description}"',
            "",
            "[agent]",
            f'agent_type = "{self.agent_type}"',
            f"agent_timeout = {self.agent_timeout}",
            f"max_sessions = {self.max_sessions}",
            "",
            "[notification]",
            f"enabled = {str(self.notification_enabled).lower()}",
            f'level = "{self.notification_level}"',
            "",
            "[docker]",
            f"enabled = {str(self.docker_enabled).lower()}",
            f'image = "{self.docker_image}"',
            "",
            "[git]",
            f'branch_prefix = "{self.git_branch_prefix}"',
        ]
        if self.extra:
            lines.append("")
            lines.append("[extra]")
            for k, v in self.extra.items():
                lines.append(f'{k} = {json.dumps(v, ensure_ascii=False)}')
        return "\n".join(lines) + "\n"


class ProfileService:
    """配置方案管理服务。"""

    def __init__(self, profiles_dir: str | None = None) -> None:
        self._profiles_dir = Path(profiles_dir or "~/.agenthub/profiles")
        self._profiles_dir = self._profiles_dir.expanduser().resolve()
        self._profiles_dir.mkdir(parents=True, exist_ok=True)
        self._active_id: str | None = None

    @property
    def active_id(self) -> str | None:
        return self._active_id

    def create(self, profile: ProfileDefinition) -> ProfileDefinition:
        """创建新的配置方案。"""
        path = self._profiles_dir / f"{profile.id}.toml"
        path.write_text(profile.to_toml_string(), encoding="utf-8")
        logger.info("Profile created: %s (%s)", profile.name, profile.id)
        return profile

    def create_default(self, name: str = "默认方案") -> ProfileDefinition:
        """创建默认配置方案。"""
        profile = ProfileDefinition(
            id=uuid.uuid4().hex[:12],
            name=name,
            description="默认配置方案",
        )
        return self.create(profile)

    def load(self, profile_id: str) -> ProfileDefinition | None:
        """加载配置方案。"""
        path = self._profiles_dir / f"{profile_id}.toml"
        if not path.exists():
            return None
        return self._parse_profile(path)

    def list_profiles(self) -> list[ProfileDefinition]:
        """列出所有配置方案。"""
        profiles = []
        for path in sorted(self._profiles_dir.glob("*.toml")):
            p = self._parse_profile(path)
            if p:
                profiles.append(p)
        return profiles

    def set_active(self, profile_id: str) -> bool:
        """激活指定配置方案。"""
        path = self._profiles_dir / f"{profile_id}.toml"
        if not path.exists():
            return False
        self._active_id = profile_id
        # 写入 active 标记文件
        active_file = self._profiles_dir / ".active"
        active_file.write_text(profile_id, encoding="utf-8")
        logger.info("Profile activated: %s", profile_id)
        return True

    def get_active(self) -> ProfileDefinition | None:
        """获取当前激活的配置方案。"""
        if self._active_id:
            return self.load(self._active_id)
        # 尝试从文件读取
        active_file = self._profiles_dir / ".active"
        if active_file.exists():
            pid = active_file.read_text(encoding="utf-8").strip()
            if pid:
                self._active_id = pid
                return self.load(pid)
        return None

    def delete(self, profile_id: str) -> bool:
        """删除配置方案。"""
        path = self._profiles_dir / f"{profile_id}.toml"
        if not path.exists():
            return False
        path.unlink()
        if self._active_id == profile_id:
            self._active_id = None
            active_file = self._profiles_dir / ".active"
            if active_file.exists():
                active_file.unlink()
        logger.info("Profile deleted: %s", profile_id)
        return True

    def _parse_profile(self, path: Path) -> ProfileDefinition | None:
        """解析 TOML 配置文件。"""
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib

        try:
            with open(path, "rb") as f:
                raw = tomllib.load(f)
        except Exception as exc:
            logger.warning("Failed to parse profile %s: %s", path, exc)
            return None

        agent = raw.get("agent", {})
        notification = raw.get("notification", {})
        docker = raw.get("docker", {})
        git = raw.get("git", {})
        extra = raw.get("extra", {})

        return ProfileDefinition(
            id=raw.get("id", path.stem),
            name=raw.get("name", path.stem),
            description=raw.get("description", ""),
            agent_type=agent.get("agent_type", "claude_code"),
            agent_timeout=agent.get("agent_timeout", 600),
            max_sessions=agent.get("max_sessions", 5),
            git_branch_prefix=git.get("branch_prefix", "agenthub/"),
            notification_enabled=notification.get("enabled", False),
            notification_level=notification.get("level", "important"),
            docker_enabled=docker.get("enabled", False),
            docker_image=docker.get("image", ""),
            extra=dict(extra) if extra else {},
        )
