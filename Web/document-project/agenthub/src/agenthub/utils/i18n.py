"""中文国际化模块。"""

from __future__ import annotations

# 全中文 UI 文本映射
MESSAGES: dict[str, str] = {
    # 状态
    "status.creating": "创建中",
    "status.running": "运行中",
    "status.paused": "已暂停",
    "status.completed": "已完成",
    "status.failed": "失败",
    "status.stopped": "已停止",
    "status.pending": "等待中",
    "status.cancelled": "已取消",

    # 操作
    "action.create_session": "创建会话",
    "action.stop_session": "停止会话",
    "action.pause_session": "暂停会话",
    "action.resume_session": "恢复会话",
    "action.delete_session": "删除会话",
    "action.fork_session": "派生会话",
    "action.submit_task": "提交任务",
    "action.cancel_task": "取消任务",
    "action.refresh": "刷新",
    "action.settings": "设置",
    "action.quit": "退出",

    # 标签
    "label.dashboard": "仪表盘",
    "label.sessions": "会话管理",
    "label.tasks": "任务编排",
    "label.mcp": "MCP 管理",
    "label.settings": "设置",
    "label.logs": "日志",
    "label.projects": "项目",
    "label.notifications": "通知",

    # 消息
    "msg.no_sessions": "暂无活跃会话",
    "msg.no_tasks": "暂无任务",
    "msg.session_created": "会话已创建",
    "msg.session_stopped": "会话已停止",
    "msg.task_completed": "任务已完成",
    "msg.task_failed": "任务失败",
    "msg.confirm_delete": "确认删除？",
    "msg.agent_unavailable": "Agent 工具不可用",

    # 适配器
    "adapter.claude_code": "Claude Code",
    "adapter.gemini_cli": "Gemini CLI",
    "adapter.codex": "Codex",
}


def t(key: str, **kwargs: str) -> str:
    """获取国际化文本。

    参数:
        key: 消息键
        **kwargs: 格式化参数

    返回:
        格式化后的文本
    """
    template = MESSAGES.get(key, key)
    if kwargs:
        return template.format(**kwargs)
    return template


def get_status_text(status: str) -> str:
    """获取状态的中文文本。"""
    return t(f"status.{status}")
