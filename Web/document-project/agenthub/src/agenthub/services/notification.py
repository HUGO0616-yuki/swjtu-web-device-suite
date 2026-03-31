"""企业微信通知服务。

支持:
- 多种通知类型 (会话创建/销毁、任务完成/失败、编排进度、错误告警)
- Markdown 格式消息模板
- 通知级别过滤 (all / important / error_only)
- 防止通知洪水 (同类型通知冷却期)
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NotificationMessage:
    """通知消息。"""

    title: str
    content: str
    level: str = "info"  # info, success, warning, error


@dataclass(frozen=True)
class NotificationResult:
    """通知发送结果。"""

    sent: bool
    reason: str = ""


# ── 默认 Markdown 模板 ──────────────────────────

DEFAULT_TEMPLATES: dict[str, str] = {
    "session_created": (
        "## {icon} 新会话已创建\n\n"
        "> **项目**: {project}\n"
        "> **Agent**: {agent_type}\n"
        "> **分支**: {branch}\n"
        "> **时间**: {timestamp}"
    ),
    "session_stopped": (
        "## {icon} 会话已停止\n\n"
        "> **项目**: {project}\n"
        "> **会话 ID**: {session_id}\n"
        "> **运行时长**: {duration}\n"
        "> **状态**: {status}"
    ),
    "task_completed": (
        "## {icon} 任务已完成\n\n"
        "> **任务**: {task}\n"
        "> **耗时**: {duration}\n"
        "> **结果**: {result}\n"
        "> **时间**: {timestamp}"
    ),
    "task_failed": (
        "## {icon} 任务失败\n\n"
        "> **任务**: {task}\n"
        "> **错误**: {error}\n"
        "> **时间**: {timestamp}"
    ),
    "orchestration_started": (
        "## {icon} 编排任务启动\n\n"
        "> **主任务**: {main_task}\n"
        "> **子任务数**: {sub_task_count}\n"
        "> **并行阶段数**: {total_phases}\n"
        "> **项目**: {project_path}"
    ),
    "orchestration_phase_completed": (
        "## {icon} 编排阶段完成\n\n"
        "> **主任务**: {main_task}\n"
        "> **阶段**: {phase}/{total_phases}\n"
        "> **本阶段成功**: {phase_succeeded}\n"
        "> **本阶段失败**: {phase_failed}\n"
        "> **总进度**: {completed_count}/{total_tasks}"
    ),
    "orchestration_completed": (
        "## {icon} 编排任务完成\n\n"
        "> **主任务**: {main_task}\n"
        "> **总任务数**: {total_tasks}\n"
        "> **成功**: {succeeded}\n"
        "> **失败**: {failed}\n"
        "> **成功率**: {success_rate}%\n"
        "> **耗时**: {duration}"
    ),
    "error": (
        "## {icon} 错误告警\n\n"
        "> **会话**: {session}\n"
        "> **错误**: {error}\n"
        "> **时间**: {timestamp}"
    ),
    "mcp_status_changed": (
        "## {icon} MCP 配置变更\n\n"
        "> **配置名**: {config_name}\n"
        "> **操作**: {action}\n"
        "> **服务器数**: {server_count}\n"
        "> **时间**: {timestamp}"
    ),
}


def _get_timestamp() -> str:
    """获取当前时间戳字符串。"""
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _get_icon(level: str) -> str:
    """获取通知级别对应的图标。"""
    return {
        "info": "\U0001f4e2",
        "success": "\u2705",
        "warning": "\u26a0\ufe0f",
        "error": "\u274c",
    }.get(level, "\U0001f4e2")


class NotificationService:
    """企业微信机器人通知服务。"""

    def __init__(
        self,
        enabled: bool = False,
        webhook_url: str = "",
        level: str = "important",
        templates: dict[str, str] | None = None,
        cooldown_seconds: int = 30,
    ) -> None:
        self._enabled = enabled
        self._webhook_url = webhook_url
        self._level = level
        self._templates = {**DEFAULT_TEMPLATES, **(templates or {})}
        self._cooldown_seconds = cooldown_seconds
        self._last_sent: dict[str, float] = {}

    @classmethod
    def from_config(cls, config_path: str | None = None) -> NotificationService:
        """从配置文件创建通知服务实例。"""
        from agenthub.config import ConfigManager

        config = ConfigManager(config_path).load()
        return cls(
            enabled=config.notification.enabled,
            webhook_url=config.notification.webhook_url,
            level=config.notification.level,
            templates=config.notification.templates,
        )

    # ── 核心发送 ──────────────────────────────────

    async def send(self, message: NotificationMessage) -> NotificationResult:
        """发送通知。

        根据配置的级别过滤通知:
        - all: 发送所有通知
        - important: 仅发送 success 和 error 级别
        - error_only: 仅发送 error 级别
        """
        if not self._enabled:
            return NotificationResult(sent=False, reason="disabled")

        if not self._webhook_url:
            return NotificationResult(sent=False, reason="no webhook url")

        if not self._should_notify(message.level):
            return NotificationResult(sent=False, reason="filtered by level")

        # 冷却期检查 (同 title)
        now = time.monotonic()
        last = self._last_sent.get(message.title, 0)
        if now - last < self._cooldown_seconds:
            return NotificationResult(sent=False, reason="cooldown")

        try:
            payload = self._build_payload(message)
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    self._webhook_url,
                    json=payload,
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("errcode") == 0:
                        self._last_sent[message.title] = now
                        return NotificationResult(sent=True)
                    return NotificationResult(
                        sent=False,
                        reason=f"wechat error: {data}",
                    )
                return NotificationResult(
                    sent=False,
                    reason=f"http {response.status_code}",
                )
        except httpx.TimeoutException:
            return NotificationResult(sent=False, reason="timeout")
        except Exception as exc:
            logger.error("Failed to send notification: %s", exc)
            return NotificationResult(sent=False, reason=str(exc))

    # ── 便捷通知方法 ──────────────────────────────

    async def notify_session_created(
        self,
        project: str,
        agent_type: str,
        branch: str,
    ) -> NotificationResult:
        """发送会话创建通知。"""
        template = self._templates["session_created"]
        content = template.format(
            icon=_get_icon("info"),
            project=project,
            agent_type=agent_type,
            branch=branch,
            timestamp=_get_timestamp(),
        )
        return await self.send(NotificationMessage(
            title="会话创建",
            content=content,
            level="info",
        ))

    async def notify_session_stopped(
        self,
        project: str,
        session_id: str,
        duration: str,
        status: str,
    ) -> NotificationResult:
        """发送会话停止通知。"""
        template = self._templates["session_stopped"]
        content = template.format(
            icon=_get_icon("info"),
            project=project,
            session_id=session_id,
            duration=duration,
            status=status,
        )
        return await self.send(NotificationMessage(
            title="会话停止",
            content=content,
            level="info",
        ))

    async def notify_task_completed(
        self,
        task: str,
        duration: str,
        result: str,
    ) -> NotificationResult:
        """发送任务完成通知。"""
        template = self._templates["task_completed"]
        content = template.format(
            icon=_get_icon("success"),
            task=task,
            duration=duration,
            result=result,
            timestamp=_get_timestamp(),
        )
        return await self.send(NotificationMessage(
            title="任务完成",
            content=content,
            level="success",
        ))

    async def notify_task_failed(
        self,
        task: str,
        error: str,
    ) -> NotificationResult:
        """发送任务失败通知。"""
        template = self._templates["task_failed"]
        content = template.format(
            icon=_get_icon("error"),
            task=task,
            error=error,
            timestamp=_get_timestamp(),
        )
        return await self.send(NotificationMessage(
            title="任务失败",
            content=content,
            level="error",
        ))

    async def notify_orchestration_started(
        self,
        main_task: str,
        sub_task_count: int,
        total_phases: int,
        project_path: str,
    ) -> NotificationResult:
        """发送编排启动通知。"""
        template = self._templates["orchestration_started"]
        content = template.format(
            icon=_get_icon("info"),
            main_task=main_task,
            sub_task_count=sub_task_count,
            total_phases=total_phases,
            project_path=project_path,
        )
        return await self.send(NotificationMessage(
            title="编排启动",
            content=content,
            level="info",
        ))

    async def notify_orchestration_phase_completed(
        self,
        main_task: str,
        phase: int,
        total_phases: int,
        phase_succeeded: int,
        phase_failed: int,
        completed_count: int,
        total_tasks: int,
    ) -> NotificationResult:
        """发送编排阶段完成通知。"""
        template = self._templates["orchestration_phase_completed"]
        content = template.format(
            icon=_get_icon("success"),
            main_task=main_task,
            phase=phase,
            total_phases=total_phases,
            phase_succeeded=phase_succeeded,
            phase_failed=phase_failed,
            completed_count=completed_count,
            total_tasks=total_tasks,
        )
        return await self.send(NotificationMessage(
            title="编排阶段完成",
            content=content,
            level="success",
        ))

    async def notify_orchestration_completed(
        self,
        main_task: str,
        total_tasks: int,
        succeeded: int,
        failed: int,
        success_rate: float,
        duration: str,
    ) -> NotificationResult:
        """发送编排完成通知。"""
        is_success = failed == 0
        level = "success" if is_success else "warning"
        template = self._templates["orchestration_completed"]
        content = template.format(
            icon=_get_icon(level),
            main_task=main_task,
            total_tasks=total_tasks,
            succeeded=succeeded,
            failed=failed,
            success_rate=round(success_rate * 100, 1),
            duration=duration,
        )
        return await self.send(NotificationMessage(
            title="编排完成",
            content=content,
            level=level,
        ))

    async def notify_error(
        self,
        session: str,
        error: str,
    ) -> NotificationResult:
        """发送错误通知。"""
        template = self._templates["error"]
        content = template.format(
            icon=_get_icon("error"),
            session=session,
            error=error,
            timestamp=_get_timestamp(),
        )
        return await self.send(NotificationMessage(
            title="错误告警",
            content=content,
            level="error",
        ))

    async def notify_mcp_status_changed(
        self,
        config_name: str,
        action: str,
        server_count: int,
    ) -> NotificationResult:
        """发送 MCP 配置变更通知。"""
        template = self._templates["mcp_status_changed"]
        content = template.format(
            icon=_get_icon("info"),
            config_name=config_name,
            action=action,
            server_count=server_count,
            timestamp=_get_timestamp(),
        )
        return await self.send(NotificationMessage(
            title="MCP变更",
            content=content,
            level="info",
        ))

    # ── 内部方法 ──────────────────────────────────

    def _should_notify(self, level: str) -> bool:
        """判断是否应该发送通知。"""
        if self._level == "all":
            return True
        if self._level == "error_only":
            return level == "error"
        # important: success + error + warning
        return level in ("success", "error", "warning")

    def _build_payload(self, message: NotificationMessage) -> dict[str, Any]:
        """构建企业微信消息载荷。"""
        return {
            "msgtype": "markdown",
            "markdown": {
                "content": message.content,
            },
        }
