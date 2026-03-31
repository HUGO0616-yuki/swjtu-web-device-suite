"""Gemini CLI 适配器。"""

from __future__ import annotations

from agenthub.adapters.base import (
    AdapterStatus,
    AdapterType,
    AgentAdapter,
    SessionConfig,
    SessionInfo,
)


class GeminiCLIAdapter(AgentAdapter):
    """Gemini CLI 适配器 (预留实现)。"""

    adapter_type = AdapterType.GEMINI_CLI

    async def check_available(self) -> AdapterStatus:
        return AdapterStatus(
            available=False,
            error="Gemini CLI 适配器尚未实现",
        )

    async def start_session(self, config: SessionConfig) -> SessionInfo:
        raise NotImplementedError("Gemini CLI 适配器尚未实现")

    async def stop_session(self, session_id: str) -> bool:
        return False

    async def get_session_status(self, session_id: str) -> SessionInfo | None:
        return None

    async def stream_output(self, session_id: str):
        return
        yield  # 使其成为异步生成器

    async def send_input(self, session_id: str, text: str) -> bool:
        return False

    async def list_sessions(self) -> list[SessionInfo]:
        return []

    async def cleanup(self) -> None:
        pass
