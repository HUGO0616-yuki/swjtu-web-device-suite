"""MCP 配置管理 API 路由。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from agenthub.api.deps import get_db
from agenthub.models.mcp_config import MCPScope
from agenthub.services.mcp_service import MCPService

router = APIRouter()


# ── Pydantic 模型 ────────────────────────────────

class MCPConfigCreate(BaseModel):
    name: str
    config_json: str
    scope: str = "global"
    description: str | None = None
    project_id: str | None = None


class MCPConfigUpdate(BaseModel):
    config_json: str | None = None
    name: str | None = None
    description: str | None = None


class MCPConfigToggle(BaseModel):
    enabled: bool


class MCPConfigResponse(BaseModel):
    id: str
    name: str
    description: str | None
    config_json: str
    scope: str
    enabled: bool
    project_id: str | None
    server_count: int
    server_names: list[str]


class MCPConfigListResponse(BaseModel):
    configs: list[MCPConfigResponse]
    total: int


# ── 路由 ────────────────────────────────────────

@router.get("", response_model=MCPConfigListResponse)
async def list_mcp_configs(
    scope: str | None = None,
    enabled_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """列出所有 MCP 配置。"""
    service = MCPService()
    scope_enum = None
    if scope:
        try:
            scope_enum = MCPScope(scope)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid scope: {scope}. Must be one of: global, project, session",
            )

    configs = await service.list_configs(
        scope=scope_enum,
        enabled_only=enabled_only,
        db=db,
    )

    items = []
    for config in configs:
        summary = service.get_summary(config)
        items.append(MCPConfigResponse(
            id=summary.id,
            name=summary.name,
            description=summary.description,
            config_json=config.config_json,
            scope=summary.scope,
            enabled=summary.enabled,
            project_id=config.project_id,
            server_count=summary.server_count,
            server_names=list(summary.server_names),
        ))

    return MCPConfigListResponse(configs=items, total=len(items))


@router.post("", response_model=MCPConfigResponse, status_code=201)
async def create_mcp_config(
    data: MCPConfigCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建 MCP 配置。"""
    service = MCPService()
    try:
        scope_enum = MCPScope(data.scope)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid scope: {data.scope}",
        )

    try:
        config = await service.create_config(
            name=data.name,
            config_json=data.config_json,
            scope=scope_enum,
            description=data.description,
            project_id=data.project_id,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    summary = service.get_summary(config)
    return MCPConfigResponse(
        id=summary.id,
        name=summary.name,
        description=summary.description,
        config_json=config.config_json,
        scope=summary.scope,
        enabled=summary.enabled,
        project_id=config.project_id,
        server_count=summary.server_count,
        server_names=list(summary.server_names),
    )


@router.get("/{config_id}", response_model=MCPConfigResponse)
async def get_mcp_config(
    config_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单个 MCP 配置。"""
    service = MCPService()
    config = await service.get_config(config_id, db=db)
    if not config:
        raise HTTPException(status_code=404, detail="MCP config not found")

    summary = service.get_summary(config)
    return MCPConfigResponse(
        id=summary.id,
        name=summary.name,
        description=summary.description,
        config_json=config.config_json,
        scope=summary.scope,
        enabled=summary.enabled,
        project_id=config.project_id,
        server_count=summary.server_count,
        server_names=list(summary.server_names),
    )


@router.put("/{config_id}", response_model=MCPConfigResponse)
async def update_mcp_config(
    config_id: str,
    data: MCPConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新 MCP 配置。"""
    service = MCPService()

    if data.config_json:
        try:
            config = await service.update_config_json(
                config_id, data.config_json, db=db,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    else:
        config = await service.get_config(config_id, db=db)

    if not config:
        raise HTTPException(status_code=404, detail="MCP config not found")

    summary = service.get_summary(config)
    return MCPConfigResponse(
        id=summary.id,
        name=summary.name,
        description=summary.description,
        config_json=config.config_json,
        scope=summary.scope,
        enabled=summary.enabled,
        project_id=config.project_id,
        server_count=summary.server_count,
        server_names=list(summary.server_names),
    )


@router.patch("/{config_id}/toggle", response_model=MCPConfigResponse)
async def toggle_mcp_config(
    config_id: str,
    data: MCPConfigToggle,
    db: AsyncSession = Depends(get_db),
):
    """启用/禁用 MCP 配置。"""
    service = MCPService()
    config = await service.toggle_enabled(config_id, data.enabled, db=db)
    if not config:
        raise HTTPException(status_code=404, detail="MCP config not found")

    summary = service.get_summary(config)
    return MCPConfigResponse(
        id=summary.id,
        name=summary.name,
        description=summary.description,
        config_json=config.config_json,
        scope=summary.scope,
        enabled=summary.enabled,
        project_id=config.project_id,
        server_count=summary.server_count,
        server_names=list(summary.server_names),
    )


@router.delete("/{config_id}", status_code=204)
async def delete_mcp_config(
    config_id: str,
    db: AsyncSession = Depends(get_db),
):
    """删除 MCP 配置。"""
    service = MCPService()
    deleted = await service.delete_config(config_id, db=db)
    if not deleted:
        raise HTTPException(status_code=404, detail="MCP config not found")


@router.get("/resolve/{session_id}", response_model=dict)
async def resolve_mcp_config(
    session_id: str,
    project_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """解析会话的有效 MCP 配置。"""
    service = MCPService()
    return await service.resolve_for_session(
        session_id=session_id,
        project_id=project_id,
        db=db,
    )
