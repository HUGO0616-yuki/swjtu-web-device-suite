"""会话数据模型。"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agenthub.database import Base


class SessionStatus(str, enum.Enum):
    """会话状态枚举。"""

    CREATING = "creating"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class Session(Base):
    """Agent 会话模型。"""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    project_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("projects.id"),
        nullable=True,
    )
    project_path: Mapped[str] = mapped_column(String(500), nullable=False)
    worktree_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    branch_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    adapter_type: Mapped[str] = mapped_column(String(50), nullable=False, default="claude_code")
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus),
        nullable=False,
        default=SessionStatus.CREATING,
    )
    parent_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("sessions.id"),
        nullable=True,
    )
    pid: Mapped[int | None] = mapped_column(nullable=True)
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now(),
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # 关系
    tasks: Mapped[list["AgentTask"]] = relationship(
        "AgentTask", back_populates="session", foreign_keys="AgentTask.session_id",
    )
    parent: Mapped["Session | None"] = relationship(
        "Session", remote_side=[id], foreign_keys=[parent_id],
    )
    project: Mapped["Project | None"] = relationship("Project", back_populates="sessions")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "project_path": self.project_path,
            "worktree_path": self.worktree_path,
            "branch_name": self.branch_name,
            "adapter_type": self.adapter_type,
            "status": self.status.value if self.status else None,
            "parent_id": self.parent_id,
            "pid": self.pid,
            "prompt": self.prompt,
            "result": self.result,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }
