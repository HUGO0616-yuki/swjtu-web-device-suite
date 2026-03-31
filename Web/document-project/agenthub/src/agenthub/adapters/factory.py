"""Adapter factory - creates agent adapter instances by type."""

from __future__ import annotations

from agenthub.adapters.base import AdapterType, AgentAdapter
from agenthub.adapters.claude_code import ClaudeCodeAdapter
from agenthub.adapters.codex import CodexAdapter
from agenthub.adapters.gemini_cli import GeminiCLIAdapter


_ADAPTER_CLASSES: dict[AdapterType, type[AgentAdapter]] = {
    AdapterType.CLAUDE_CODE: ClaudeCodeAdapter,
    AdapterType.GEMINI_CLI: GeminiCLIAdapter,
    AdapterType.CODEX: CodexAdapter,
}


def create_adapter(
    adapter_type: AdapterType | str,
    cli_path: str = "",
    timeout: int = 600,
) -> AgentAdapter:
    """Create adapter instance.

    Args:
        adapter_type: Adapter type string or enum
        cli_path: CLI executable path (empty for auto-detect)
        timeout: Timeout in seconds

    Returns:
        AgentAdapter instance

    Raises:
        ValueError: Unsupported adapter type
    """
    if isinstance(adapter_type, str):
        try:
            adapter_type = AdapterType(adapter_type)
        except ValueError:
            raise ValueError(f"unsupported adapter type: {adapter_type}")

    cls = _ADAPTER_CLASSES.get(adapter_type)
    if cls is None:
        raise ValueError(f"unsupported adapter type: {adapter_type}")

    return cls(cli_path=cli_path, timeout=timeout)


def get_supported_types() -> list[AdapterType]:
    """Get all supported adapter types."""
    return list(_ADAPTER_CLASSES.keys())
