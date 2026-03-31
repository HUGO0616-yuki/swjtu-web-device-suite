"""Adapter factory and base class tests."""

from __future__ import annotations

import pytest

from agenthub.adapters.base import AdapterType
from agenthub.adapters.claude_code import ClaudeCodeAdapter
from agenthub.adapters.codex import CodexAdapter
from agenthub.adapters.factory import create_adapter, get_supported_types
from agenthub.adapters.gemini_cli import GeminiCLIAdapter


class TestAdapterFactory:
    """Adapter factory tests."""

    def test_create_claude_code_adapter(self):
        adapter = create_adapter("claude_code")
        assert isinstance(adapter, ClaudeCodeAdapter)
        assert adapter.adapter_type == AdapterType.CLAUDE_CODE

    def test_create_gemini_cli_adapter(self):
        adapter = create_adapter(AdapterType.GEMINI_CLI)
        assert isinstance(adapter, GeminiCLIAdapter)
        assert adapter.adapter_type == AdapterType.GEMINI_CLI

    def test_create_codex_adapter(self):
        adapter = create_adapter(AdapterType.CODEX)
        assert isinstance(adapter, CodexAdapter)
        assert adapter.adapter_type == AdapterType.CODEX

    def test_create_with_string_type(self):
        adapter = create_adapter("claude_code")
        assert isinstance(adapter, ClaudeCodeAdapter)

    def test_create_unknown_type_raises(self):
        with pytest.raises(ValueError, match="unsupported adapter type"):
            create_adapter("unknown_agent")

    def test_get_supported_types(self):
        types = get_supported_types()
        assert AdapterType.CLAUDE_CODE in types
        assert AdapterType.GEMINI_CLI in types
        assert AdapterType.CODEX in types

    def test_create_with_custom_path(self):
        adapter = create_adapter("claude_code", cli_path="/custom/claude")
        assert adapter._cli_path == "/custom/claude"

    def test_create_with_custom_timeout(self):
        adapter = create_adapter("claude_code", timeout=300)
        assert adapter._timeout == 300


class TestClaudeCodeAdapter:
    """Claude Code adapter tests."""

    def test_adapter_type(self):
        adapter = ClaudeCodeAdapter()
        assert adapter.adapter_type == AdapterType.CLAUDE_CODE

    @pytest.mark.asyncio
    async def test_list_sessions_empty(self):
        adapter = ClaudeCodeAdapter()
        sessions = await adapter.list_sessions()
        assert sessions == []

    @pytest.mark.asyncio
    async def test_get_session_nonexistent(self):
        adapter = ClaudeCodeAdapter()
        result = await adapter.get_session_status("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_stop_nonexistent_session(self):
        adapter = ClaudeCodeAdapter()
        result = await adapter.stop_session("nonexistent")
        assert result is False

    @pytest.mark.asyncio
    async def test_send_input_nonexistent(self):
        adapter = ClaudeCodeAdapter()
        result = await adapter.send_input("nonexistent", "test")
        assert result is False

    @pytest.mark.asyncio
    async def test_cleanup(self):
        adapter = ClaudeCodeAdapter()
        await adapter.cleanup()
        assert len(adapter._processes) == 0


class TestGeminiCLIAdapter:
    """Gemini CLI adapter tests."""

    @pytest.mark.asyncio
    async def test_not_available(self):
        adapter = GeminiCLIAdapter()
        status = await adapter.check_available()
        assert not status.available

    @pytest.mark.asyncio
    async def test_start_raises(self):
        adapter = GeminiCLIAdapter()
        with pytest.raises(NotImplementedError):
            await adapter.start_session(None)


class TestCodexAdapter:
    """Codex adapter tests."""

    @pytest.mark.asyncio
    async def test_not_available(self):
        adapter = CodexAdapter()
        status = await adapter.check_available()
        assert not status.available

    @pytest.mark.asyncio
    async def test_start_raises(self):
        adapter = CodexAdapter()
        with pytest.raises(NotImplementedError):
            await adapter.start_session(None)
