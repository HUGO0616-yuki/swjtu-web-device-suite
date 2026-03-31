"""通知服务测试 (Phase 3)。"""

from __future__ import annotations

import pytest

from agenthub.services.notification import (
    NotificationMessage,
    NotificationResult,
    NotificationService,
    DEFAULT_TEMPLATES,
    _get_icon,
    _get_timestamp,
)


class TestNotificationMessage:

    def test_creation(self):
        msg = NotificationMessage(title="test", content="hello")
        assert msg.title == "test"
        assert msg.content == "hello"
        assert msg.level == "info"

    def test_custom_level(self):
        msg = NotificationMessage(title="t", content="c", level="error")
        assert msg.level == "error"

    def test_immutable(self):
        msg = NotificationMessage(title="t", content="c")
        with pytest.raises(AttributeError):
            msg.title = "changed"


class TestNotificationResult:

    def test_success(self):
        result = NotificationResult(sent=True)
        assert result.sent
        assert result.reason == ""

    def test_failure(self):
        result = NotificationResult(sent=False, reason="timeout")
        assert not result.sent
        assert result.reason == "timeout"


class TestHelperFunctions:

    def test_get_icon_info(self):
        assert _get_icon("info") == "\U0001f4e2"

    def test_get_icon_success(self):
        assert _get_icon("success") == "\u2705"

    def test_get_icon_warning(self):
        assert _get_icon("warning") == "\u26a0\ufe0f"

    def test_get_icon_error(self):
        assert _get_icon("error") == "\u274c"

    def test_get_icon_unknown(self):
        assert _get_icon("unknown") == "\U0001f4e2"

    def test_get_timestamp(self):
        ts = _get_timestamp()
        assert len(ts) > 10
        assert "-" in ts
        assert ":" in ts


class TestDefaultTemplates:

    def test_all_templates_exist(self):
        expected_keys = [
            "session_created",
            "session_stopped",
            "task_completed",
            "task_failed",
            "orchestration_started",
            "orchestration_phase_completed",
            "orchestration_completed",
            "error",
            "mcp_status_changed",
        ]
        for key in expected_keys:
            assert key in DEFAULT_TEMPLATES, f"Missing template: {key}"

    def test_templates_have_placeholders(self):
        assert "{project}" in DEFAULT_TEMPLATES["session_created"]
        assert "{task}" in DEFAULT_TEMPLATES["task_completed"]
        assert "{session}" in DEFAULT_TEMPLATES["error"]
        assert "{main_task}" in DEFAULT_TEMPLATES["orchestration_started"]


class TestNotificationServiceLevelFilter:

    def setup_method(self):
        self.service_all = NotificationService(
            enabled=True,
            webhook_url="https://example.com/hook",
            level="all",
            cooldown_seconds=0,
        )
        self.service_important = NotificationService(
            enabled=True,
            webhook_url="https://example.com/hook",
            level="important",
            cooldown_seconds=0,
        )
        self.service_error_only = NotificationService(
            enabled=True,
            webhook_url="https://example.com/hook",
            level="error_only",
            cooldown_seconds=0,
        )

    def test_all_level_passes_info(self):
        assert self.service_all._should_notify("info")

    def test_all_level_passes_success(self):
        assert self.service_all._should_notify("success")

    def test_all_level_passes_error(self):
        assert self.service_all._should_notify("error")

    def test_important_blocks_info(self):
        assert not self.service_important._should_notify("info")

    def test_important_passes_success(self):
        assert self.service_important._should_notify("success")

    def test_important_passes_error(self):
        assert self.service_important._should_notify("error")

    def test_important_passes_warning(self):
        assert self.service_important._should_notify("warning")

    def test_error_only_blocks_info(self):
        assert not self.service_error_only._should_notify("info")

    def test_error_only_blocks_success(self):
        assert not self.service_error_only._should_notify("success")

    def test_error_only_passes_error(self):
        assert self.service_error_only._should_notify("error")


class TestNotificationServiceSend:

    @pytest.mark.asyncio
    async def test_disabled_service(self):
        service = NotificationService(enabled=False)
        msg = NotificationMessage(title="t", content="c")
        result = await service.send(msg)
        assert not result.sent
        assert result.reason == "disabled"

    @pytest.mark.asyncio
    async def test_no_webhook_url(self):
        service = NotificationService(enabled=True, webhook_url="")
        msg = NotificationMessage(title="t", content="c")
        result = await service.send(msg)
        assert not result.sent
        assert result.reason == "no webhook url"

    @pytest.mark.asyncio
    async def test_filtered_by_level(self):
        service = NotificationService(
            enabled=True,
            webhook_url="https://example.com/hook",
            level="error_only",
            cooldown_seconds=0,
        )
        msg = NotificationMessage(title="t", content="c", level="info")
        result = await service.send(msg)
        assert not result.sent
        assert result.reason == "filtered by level"


class TestNotificationServiceBuildPayload:

    def test_build_payload_markdown(self):
        service = NotificationService()
        msg = NotificationMessage(
            title="test",
            content="## heading\n> content",
        )
        payload = service._build_payload(msg)
        assert payload["msgtype"] == "markdown"
        assert "content" in payload["markdown"]
        assert "## heading" in payload["markdown"]["content"]


class TestNotificationServiceConvenience:

    @pytest.mark.asyncio
    async def test_notify_session_created(self):
        service = NotificationService(enabled=False)
        result = await service.notify_session_created(
            project="my-project",
            agent_type="claude_code",
            branch="feature/test",
        )
        assert not result.sent

    @pytest.mark.asyncio
    async def test_notify_task_completed(self):
        service = NotificationService(enabled=False)
        result = await service.notify_task_completed(
            task="refactor backend",
            duration="5m 30s",
            result="success",
        )
        assert not result.sent

    @pytest.mark.asyncio
    async def test_notify_error(self):
        service = NotificationService(enabled=False)
        result = await service.notify_error(
            session="sess-001",
            error="connection timeout",
        )
        assert not result.sent

    @pytest.mark.asyncio
    async def test_notify_orchestration_started(self):
        service = NotificationService(enabled=False)
        result = await service.notify_orchestration_started(
            main_task="refactor project",
            sub_task_count=3,
            total_phases=2,
            project_path="/test/project",
        )
        assert not result.sent

    @pytest.mark.asyncio
    async def test_notify_orchestration_completed(self):
        service = NotificationService(enabled=False)
        result = await service.notify_orchestration_completed(
            main_task="refactor",
            total_tasks=3,
            succeeded=2,
            failed=1,
            success_rate=0.667,
            duration="10m",
        )
        assert not result.sent

    @pytest.mark.asyncio
    async def test_notify_mcp_status_changed(self):
        service = NotificationService(enabled=False)
        result = await service.notify_mcp_status_changed(
            config_name="my-mcp",
            action="enabled",
            server_count=2,
        )
        assert not result.sent
