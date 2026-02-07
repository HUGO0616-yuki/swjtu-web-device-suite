"""
API v1 路由
"""
from fastapi import APIRouter

from app.api.v1 import auth, devices, processes, data, alerts, commands, test, debug_auth, websocket, users, operation_logs
from app.api.v1 import streams  # v3.0 新增

router = APIRouter(prefix="/v1")

# 包含子路由
router.include_router(auth.router)
router.include_router(devices.router)
router.include_router(processes.router)
router.include_router(data.router)
router.include_router(alerts.router)
router.include_router(commands.router)
router.include_router(test.router)
router.include_router(debug_auth.router)
router.include_router(websocket.router)
router.include_router(users.router)
router.include_router(operation_logs.router)

# v3.0 新增：数据流和日志流路由
router.include_router(streams.router)

__all__ = ["router"]
