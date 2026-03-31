"""MCP (Model Context Protocol) server management service.

Handles MCP server configuration lifecycle:
- CRUD for MCP config entries
- Enable/disable individual MCP servers
- Resolve effective MCP config for a session (global + project + session)
- Validate MCP JSON config structure
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any, AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.database import get_session
from agenthub.models.mcp_config import MCPConfig, MCPScope, SessionMCP

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MCPServerDef:
    """A single MCP server definition (immutable)."""

    name: str
    command: str
    args: tuple[str, ...] = ()
    env: dict[str, str] | None = None
    description: str = ""

    def to_claude_code_config(self) -> dict[str, Any]:
        """Convert to Claude Code compatible MCP config entry."""
        entry: dict[str, Any] = {"command": self.command}
        if self.args:
            entry["args"] = list(self.args)
        if self.env:
            entry["env"] = dict(self.env)
        return entry


@dataclass(frozen=True)
class MCPConfigSummary:
    """Summary view of an MCP config record."""

    id: str
    name: str
    description: str | None
    scope: str
    enabled: bool
    server_count: int
    server_names: tuple[str, ...]


def parse_mcp_json(config_json: str) -> list[MCPServerDef]:
    """Parse MCP JSON config into server definitions list.

    Expected format:
    {
        "mcpServers": {
            "server-name": {
                "command": "...",
                "args": [...],
                "env": {...}
            }
        }
    }
    """
    try:
        data = json.loads(config_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid MCP JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("MCP config must be a JSON object")

    servers: list[MCPServerDef] = []
    mcp_servers = data.get("mcpServers", data)

    if not isinstance(mcp_servers, dict):
        raise ValueError("MCP config must contain a 'mcpServers' object")

    for name, cfg in mcp_servers.items():
        if not isinstance(cfg, dict):
            continue
        command = cfg.get("command", "")
        if not command:
            continue
        servers.append(MCPServerDef(
            name=name,
            command=command,
            args=tuple(cfg.get("args", [])),
            env=cfg.get("env"),
            description=cfg.get("description", ""),
        ))

    return servers


def build_mcp_json(servers: list[MCPServerDef]) -> str:
    """Build MCP JSON config from server definitions."""
    mcp_servers: dict[str, Any] = {}
    for server in servers:
        mcp_servers[server.name] = server.to_claude_code_config()
    return json.dumps({"mcpServers": mcp_servers}, ensure_ascii=False, indent=2)


def validate_config_json(config_json: str) -> list[str]:
    """Validate config_json and return list of server names.

    Raises ValueError if invalid.
    """
    servers = parse_mcp_json(config_json)
    if not servers:
        raise ValueError("MCP config must define at least one server")
    return [s.name for s in servers]


class MCPService:
    """MCP configuration management service."""

    async def _get_db(self) -> AsyncGenerator[AsyncSession, None]:  # type: ignore[misc]
        async for session in get_session():
            yield session

    # ── CRUD ──────────────────────────────────────

    async def create_config(
        self,
        name: str,
        config_json: str,
        scope: MCPScope = MCPScope.GLOBAL,
        description: str | None = None,
        project_id: str | None = None,
        db: AsyncSession | None = None,
    ) -> MCPConfig:
        """Create a new MCP config entry. Validates JSON before saving."""
        validate_config_json(config_json)

        config = MCPConfig(
            name=name,
            config_json=config_json,
            scope=scope,
            description=description,
            enabled=True,
            project_id=project_id,
        )

        if db:
            db.add(config)
            await db.commit()
            await db.refresh(config)
            return config

        async for session in self._get_db():
            session.add(config)
            await session.commit()
            await session.refresh(config)
            return config

        raise RuntimeError("Failed to get database session")

    async def get_config(
        self,
        config_id: str,
        db: AsyncSession | None = None,
    ) -> MCPConfig | None:
        """Get an MCP config by ID."""
        if db:
            return await db.get(MCPConfig, config_id)
        async for session in self._get_db():
            return await session.get(MCPConfig, config_id)
        return None

    async def find_by_name(
        self,
        name: str,
        db: AsyncSession | None = None,
    ) -> MCPConfig | None:
        """Find an MCP config by name."""
        stmt = select(MCPConfig).where(MCPConfig.name == name)
        if db:
            result = await db.execute(stmt)
            return result.scalar_one_or_none()
        async for session in self._get_db():
            result = await session.execute(stmt)
            return result.scalar_one_or_none()
        return None

    async def list_configs(
        self,
        scope: MCPScope | None = None,
        enabled_only: bool = False,
        db: AsyncSession | None = None,
    ) -> list[MCPConfig]:
        """List MCP configs, optionally filtered."""
        stmt = select(MCPConfig).order_by(MCPConfig.name)
        if scope:
            stmt = stmt.where(MCPConfig.scope == scope)
        if enabled_only:
            stmt = stmt.where(MCPConfig.enabled == True)  # noqa: E712

        if db:
            result = await db.execute(stmt)
            return list(result.scalars().all())
        async for session in self._get_db():
            result = await session.execute(stmt)
            return list(result.scalars().all())
        return []

    async def update_config_json(
        self,
        config_id: str,
        config_json: str,
        db: AsyncSession | None = None,
    ) -> MCPConfig | None:
        """Update the JSON config of an MCP entry. Validates before saving."""
        validate_config_json(config_json)

        if db:
            config = await db.get(MCPConfig, config_id)
        else:
            async for session in self._get_db():
                config = await session.get(MCPConfig, config_id)
                break
            else:
                return None

        if not config:
            return None

        config.config_json = config_json
        if db:
            await db.commit()
            await db.refresh(config)
        else:
            async for session in self._get_db():
                await session.commit()
                await session.refresh(config)
                break

        return config

    async def delete_config(
        self,
        config_id: str,
        db: AsyncSession | None = None,
    ) -> bool:
        """Delete an MCP config."""
        if db:
            config = await db.get(MCPConfig, config_id)
        else:
            async for session in self._get_db():
                config = await session.get(MCPConfig, config_id)
                break
            else:
                return False

        if not config:
            return False

        if db:
            await db.delete(config)
            await db.commit()
        else:
            async for session in self._get_db():
                await session.delete(config)
                await session.commit()
                break

        return True

    # ── Enable / Disable ──────────────────────────

    async def toggle_enabled(
        self,
        config_id: str,
        enabled: bool,
        db: AsyncSession | None = None,
    ) -> MCPConfig | None:
        """Toggle an MCP config on or off."""
        if db:
            config = await db.get(MCPConfig, config_id)
        else:
            async for session in self._get_db():
                config = await session.get(MCPConfig, config_id)
                break
            else:
                return None

        if not config:
            return None

        config.enabled = enabled

        if db:
            await db.commit()
            await db.refresh(config)
        else:
            async for session in self._get_db():
                await session.commit()
                await session.refresh(config)
                break

        return config

    async def enable(self, config_id: str, db: AsyncSession | None = None) -> MCPConfig | None:
        """Enable an MCP config."""
        return await self.toggle_enabled(config_id, True, db)

    async def disable(self, config_id: str, db: AsyncSession | None = None) -> MCPConfig | None:
        """Disable an MCP config."""
        return await self.toggle_enabled(config_id, False, db)

    # ── Resolve effective config ──────────────────

    async def resolve_for_session(
        self,
        session_id: str | None = None,
        project_id: str | None = None,
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        """Resolve the effective MCP servers dict for a session.

        Merges from scopes: GLOBAL -> PROJECT -> SESSION (later overrides earlier).
        Returns dict suitable for Claude Code's mcpServers config.
        """
        all_servers: dict[str, Any] = {}

        # 1. Global scope
        global_configs = await self.list_configs(
            scope=MCPScope.GLOBAL, enabled_only=True, db=db,
        )
        for config in global_configs:
            for server in parse_mcp_json(config.config_json):
                all_servers[server.name] = server.to_claude_code_config()

        # 2. Project scope
        if project_id:
            stmt = select(MCPConfig).where(
                MCPConfig.scope == MCPScope.PROJECT,
                MCPConfig.project_id == project_id,
                MCPConfig.enabled == True,  # noqa: E712
            )
            if db:
                result = await db.execute(stmt)
            else:
                async for session in self._get_db():
                    result = await session.execute(stmt)
                    break
                else:
                    result = None

            if result:
                for config in result.scalars().all():
                    for server in parse_mcp_json(config.config_json):
                        all_servers[server.name] = server.to_claude_code_config()

        # 3. Session scope (explicitly linked via SessionMCP)
        if session_id:
            stmt = (
                select(MCPConfig)
                .join(SessionMCP, SessionMCP.mcp_config_id == MCPConfig.id)
                .where(SessionMCP.session_id == session_id, MCPConfig.enabled == True)  # noqa: E712
            )
            if db:
                result = await db.execute(stmt)
            else:
                async for session in self._get_db():
                    result = await session.execute(stmt)
                    break
                else:
                    result = None

            if result:
                for config in result.scalars().all():
                    for server in parse_mcp_json(config.config_json):
                        all_servers[server.name] = server.to_claude_code_config()

        return {"mcpServers": all_servers}

    # ── Summary ───────────────────────────────────

    def get_summary(self, config: MCPConfig) -> MCPConfigSummary:
        """Get a summary view of an MCP config."""
        try:
            servers = parse_mcp_json(config.config_json)
        except ValueError:
            servers = []

        return MCPConfigSummary(
            id=config.id,
            name=config.name,
            description=config.description,
            scope=config.scope.value if config.scope else "global",
            enabled=config.enabled,
            server_count=len(servers),
            server_names=tuple(s.name for s in servers),
        )
