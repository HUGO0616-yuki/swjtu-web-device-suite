"""MCP 配置数据模型。"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from agenthub.database import Base


class MCPScope(str, enum.Enum):
    """MCP 配置作用域。"""

    GLOBAL = "global"
    PROJECT = "project"
    SESSION = "session"


class MCPConfig(Base):
    """MCP 配置模型。"""

    __tablename__ = "mcp_configs"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[MCPScope] = mapped_column(
        Enum(MCPScope),
        nullable=False,
        default=MCPScope.GLOBAL,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    project_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("projects.id"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now(),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "config_json": self.config_json,
            "scope": self.scope.value if self.scope else None,
            "enabled": self.enabled,
            "project_id": self.project_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SessionMCP(Base):
    """会话与 MCP 配置关联。"""

    __tablename__ = "session_mcps"

    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.id"),
        primary_key=True,
    )
    mcp_config_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mcp_configs.id"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(),
    )
