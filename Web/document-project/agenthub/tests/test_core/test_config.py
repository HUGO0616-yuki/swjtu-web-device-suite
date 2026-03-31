# -*- coding: utf-8 -*-
"""Configuration management tests."""

from __future__ import annotations

import tempfile

import pytest

from agenthub.config import AppConfig, ConfigManager


TOML_CONTENT = """
[app]
name = "TestHub"
language = "zh-CN"
data_dir = "/tmp/test_data"

[database]
type = "sqlite"
path = "/tmp/test.db"

[agents]
default = "claude_code"

[agents.claude_code]
cli_path = "/usr/bin/claude"
timeout = 300
max_sessions = 3

[git]
branch_prefix = "test/"
auto_cleanup = false

[notification]
enabled = true
webhook_url = "https://example.com/webhook"
level = "all"

[tui]
theme = "light"
refresh_interval = 5

[api]
port = 9999
websocket_enabled = false

[logging]
level = "DEBUG"
file = "/tmp/test.log"
retention_days = 7
"""


class TestConfigManager:
    """Config manager tests."""

    def test_default_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = f"{tmp}/nonexistent.toml"
            mgr = ConfigManager(config_path)
            config = mgr.load()
            assert isinstance(config, AppConfig)
            assert config.language == "zh-CN"
            assert config.database.type == "sqlite"

    def test_parse_full_config(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".toml", delete=False, encoding="utf-8",
        ) as f:
            f.write(TOML_CONTENT)
            f.flush()
            mgr = ConfigManager(f.name)
            config = mgr.load()

        assert config.name == "TestHub"
        assert config.data_dir == "/tmp/test_data"
        assert config.database.path == "/tmp/test.db"
        assert config.agents.default == "claude_code"
        assert config.agents.agents["claude_code"].timeout == 300
        assert config.git.branch_prefix == "test/"
        assert config.git.auto_cleanup is False
        assert config.notification.enabled is True
        assert config.notification.webhook_url == "https://example.com/webhook"
        assert config.tui.theme == "light"
        assert config.tui.refresh_interval == 5
        assert config.api.port == 9999
        assert config.logging.level == "DEBUG"

    def test_initialize_creates_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = f"{tmp}/test.toml"
            mgr = ConfigManager(config_path)
            mgr.initialize()
