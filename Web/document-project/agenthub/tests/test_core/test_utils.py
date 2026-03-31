"""工具函数测试。"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from agenthub.utils.path_helper import (
    ensure_dir,
    is_windows,
    resolve_project_path,
    windows_to_wsl_path,
)
from agenthub.utils.i18n import get_status_text, t


class TestI18n:
    """国际化测试。"""

    def test_t_existing_key(self):
        result = t("status.running")
        assert result == "运行中"

    def test_t_missing_key(self):
        result = t("nonexistent.key")
        assert result == "nonexistent.key"

    def test_t_with_kwargs(self):
        # 测试直接返回模板（如果模板无占位符则原样返回）
        result = t("msg.session_created")
        assert "会话" in result

    def test_get_status_text(self):
        assert get_status_text("running") == "运行中"
        assert get_status_text("stopped") == "已停止"
        assert get_status_text("completed") == "已完成"
        assert get_status_text("failed") == "失败"


class TestPathHelper:
    """路径工具测试。"""

    def test_ensure_dir(self, temp_dir):
        target = os.path.join(temp_dir, "a", "b", "c")
        result = ensure_dir(target)
        assert result.exists()
        assert result.is_dir()

    def test_resolve_project_path_with_tilde(self):
        result = resolve_project_path("~/test")
        assert "~" not in result
        assert os.path.isabs(result)

    def test_resolve_project_path_absolute(self):
        import platform
        if platform.system() == "Windows":
            result = resolve_project_path("C:\\absolute\\path")
            assert os.path.isabs(result)
        else:
            result = resolve_project_path("/absolute/path")
            assert result == "/absolute/path"

    def test_is_windows(self):
        # 当前平台检测，不 mock
        result = is_windows()
        assert isinstance(result, bool)

    def test_windows_to_wsl_path_fallback(self):
        result = windows_to_wsl_path("C:\\Users\\test")
        assert "/mnt/c/Users/test" in result or "C:\\Users\\test" in result


class TestProcessHelper:
    """进程工具测试。"""

    def test_find_processes_by_name(self):
        from agenthub.utils.process_helper import find_processes_by_name
        # 搜索一个肯定存在的进程
        results = find_processes_by_name("python")
        assert isinstance(results, list)

    def test_get_process_resource_usage_nonexistent(self):
        from agenthub.utils.process_helper import get_process_resource_usage
        result = get_process_resource_usage(999999)
        assert result is None
