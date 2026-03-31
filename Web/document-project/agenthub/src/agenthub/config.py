"""配置管理模块。

支持 TOML 配置文件，环境变量覆盖，中文注释配置。
"""

from __future__ import annotations

import os
try:
    import tomllib
except ImportError:
    import tomli as tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_CONFIG_NAME = "agenthub.toml"


@dataclass(frozen=True)
class DatabaseConfig:
    """数据库配置。"""

    type: str = "sqlite"
    path: str = "{data_dir}/agenthub.db"


@dataclass(frozen=True)
class AgentConfig:
    """单个 Agent 配置。"""

    cli_path: str = ""
    timeout: int = 600
    max_sessions: int = 5


@dataclass(frozen=True)
class AgentsConfig:
    """Agent 全局配置。"""

    default: str = "claude_code"
    agents: dict[str, AgentConfig] = field(default_factory=lambda: {
        "claude_code": AgentConfig(max_sessions=5),
        "gemini_cli": AgentConfig(max_sessions=3),
        "codex": AgentConfig(max_sessions=3),
    })


@dataclass(frozen=True)
class GitConfig:
    """Git 配置。"""

    worktree_base_dir: str = ""
    branch_prefix: str = "agenthub/"
    auto_cleanup: bool = True


@dataclass(frozen=True)
class NotificationConfig:
    """通知配置。"""

    enabled: bool = False
    webhook_url: str = ""
    level: str = "important"
    templates: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class TUIConfig:
    """TUI 配置。"""

    theme: str = "dark"
    refresh_interval: int = 2


@dataclass(frozen=True)
class APIConfig:
    """Web API 配置。"""

    port: int = 8888
    websocket_enabled: bool = True


@dataclass(frozen=True)
class LoggingConfig:
    """日志配置。"""

    level: str = "INFO"
    file: str = "{data_dir}/logs/agenthub.log"
    retention_days: int = 30


@dataclass(frozen=True)
class AppConfig:
    """应用总配置。"""

    name: str = "智能体码头"
    language: str = "zh-CN"
    data_dir: str = "~/.agenthub"
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    agents: AgentsConfig = field(default_factory=AgentsConfig)
    git: GitConfig = field(default_factory=GitConfig)
    notification: NotificationConfig = field(default_factory=NotificationConfig)
    tui: TUIConfig = field(default_factory=TUIConfig)
    api: APIConfig = field(default_factory=APIConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)


class ConfigManager:
    """配置管理器，负责加载、解析和管理配置。"""

    def __init__(self, config_path: str | None = None) -> None:
        self._config_path = self._resolve_config_path(config_path)
        self._config: AppConfig | None = None

    @property
    def config_path(self) -> Path:
        return self._config_path

    @property
    def data_dir(self) -> Path:
        raw = self.load().data_dir
        return Path(os.path.expanduser(raw)).resolve()

    def load(self) -> AppConfig:
        """加载配置，支持缓存。"""
        if self._config is not None:
            return self._config

        if not self._config_path.exists():
            self._config = AppConfig()
            return self._config

        with open(self._config_path, "rb") as f:
            raw = tomllib.load(f)

        self._config = self._parse_config(raw)
        return self._config

    def initialize(self) -> None:
        """初始化配置目录和默认配置。"""
        data_dir = Path(os.path.expanduser("~/.agenthub"))
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / "logs").mkdir(exist_ok=True)

        if not self._config_path.exists():
            # 复制默认配置
            default_config = Path(__file__).parent.parent.parent / "config" / DEFAULT_CONFIG_NAME
            if default_config.exists():
                import shutil
                shutil.copy2(default_config, self._config_path)
            else:
                self._config_path.parent.mkdir(parents=True, exist_ok=True)
                self._config_path.write_text(
                    "# AgentHub 配置文件\n[app]\nname = '智能体码头'\n"
                )

    def _resolve_config_path(self, config_path: str | None) -> Path:
        if config_path:
            return Path(config_path).resolve()

        # 按优先级查找配置文件
        candidates = [
            Path.cwd() / DEFAULT_CONFIG_NAME,
            Path(os.path.expanduser("~/.agenthub")) / DEFAULT_CONFIG_NAME,
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate

        return candidates[-1]

    def _parse_config(self, raw: dict[str, Any]) -> AppConfig:
        """解析 TOML 配置为数据类。"""
        app_raw = raw.get("app", {})
        data_dir = app_raw.get("data_dir", "~/.agenthub")

        return AppConfig(
            name=app_raw.get("name", "智能体码头"),
            language=app_raw.get("language", "zh-CN"),
            data_dir=data_dir,
            database=self._parse_database(raw.get("database", {}), data_dir),
            agents=self._parse_agents(raw.get("agents", {})),
            git=self._parse_git(raw.get("git", {})),
            notification=self._parse_notification(raw.get("notification", {})),
            tui=self._parse_tui(raw.get("tui", {})),
            api=self._parse_api(raw.get("api", {})),
            logging=self._parse_logging(raw.get("logging", {}), data_dir),
        )

    @staticmethod
    def _expand_path(template: str, data_dir: str) -> str:
        return template.replace("{data_dir}", os.path.expanduser(data_dir))

    def _parse_database(self, raw: dict[str, Any], data_dir: str) -> DatabaseConfig:
        return DatabaseConfig(
            type=raw.get("type", "sqlite"),
            path=self._expand_path(raw.get("path", "{data_dir}/agenthub.db"), data_dir),
        )

    def _parse_agents(self, raw: dict[str, Any]) -> AgentsConfig:
        default = raw.get("default", "claude_code")
        agents: dict[str, AgentConfig] = {}
        for key, value in raw.items():
            if isinstance(value, dict):
                agents[key] = AgentConfig(
                    cli_path=value.get("cli_path", ""),
                    timeout=value.get("timeout", 600),
                    max_sessions=value.get("max_sessions", 5),
                )
        return AgentsConfig(default=default, agents=agents)

    @staticmethod
    def _parse_git(raw: dict[str, Any]) -> GitConfig:
        return GitConfig(
            worktree_base_dir=raw.get("worktree_base_dir", ""),
            branch_prefix=raw.get("branch_prefix", "agenthub/"),
            auto_cleanup=raw.get("auto_cleanup", True),
        )

    @staticmethod
    def _parse_notification(raw: dict[str, Any]) -> NotificationConfig:
        return NotificationConfig(
            enabled=raw.get("enabled", False),
            webhook_url=raw.get("webhook_url", ""),
            level=raw.get("level", "important"),
            templates=raw.get("templates", {}),
        )

    @staticmethod
    def _parse_tui(raw: dict[str, Any]) -> TUIConfig:
        return TUIConfig(
            theme=raw.get("theme", "dark"),
            refresh_interval=raw.get("refresh_interval", 2),
        )

    @staticmethod
    def _parse_api(raw: dict[str, Any]) -> APIConfig:
        return APIConfig(
            port=raw.get("port", 8888),
            websocket_enabled=raw.get("websocket_enabled", True),
        )

    def _parse_logging(self, raw: dict[str, Any], data_dir: str) -> LoggingConfig:
        return LoggingConfig(
            level=raw.get("level", "INFO"),
            file=self._expand_path(raw.get("file", "{data_dir}/logs/agenthub.log"), data_dir),
            retention_days=raw.get("retention_days", 30),
        )
