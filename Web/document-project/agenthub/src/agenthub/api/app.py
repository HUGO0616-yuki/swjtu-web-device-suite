"""FastAPI Web 应用。"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from agenthub.api.routes import sessions, tasks, ws, mcp

# Static frontend directories to search (in priority order)
_STATIC_DIRS: list[Path] = [
    Path(__file__).resolve().parent.parent.parent.parent / "web-ui" / "dist",
    Path("/opt/agenthub/web-ui/dist"),
]


def _find_static_dir() -> Path | None:
    """Locate the built Vue frontend assets."""
    for candidate in _STATIC_DIRS:
        if candidate.is_dir() and (candidate / "index.html").exists():
            return candidate
    return None


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例。"""
    app = FastAPI(
        title="AgentHub API",
        description="智能体码头 - AI Agent 管理 API",
        version="0.1.0",
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # API 路由
    app.include_router(sessions.router, prefix="/api/v1/sessions", tags=["会话管理"])
    app.include_router(tasks.router, prefix="/api/v1/tasks", tags=["任务管理"])
    app.include_router(ws.router, prefix="/api/v1/ws", tags=["WebSocket"])
    app.include_router(mcp.router, prefix="/api/v1/mcp", tags=["MCP管理"])

    @app.on_event("startup")
    async def startup() -> None:
        from agenthub.database import init_db
        await init_db()

    @app.on_event("shutdown")
    async def shutdown() -> None:
        from agenthub.database import close_db
        await close_db()

    @app.get("/api/v1/health")
    async def health_check() -> dict:
        return {"status": "ok", "service": "AgentHub"}

    # Serve Vue frontend static files (Docker / production deployment)
    static_dir = _find_static_dir()
    if static_dir is not None:
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app
