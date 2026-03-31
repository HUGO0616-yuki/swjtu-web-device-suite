"""WebSocket 实时推送路由。"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect


router = APIRouter()


class ConnectionManager:
    """WebSocket 连接管理器。"""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.remove(websocket)

    async def broadcast(self, event: str, data: dict) -> None:
        """广播消息到所有连接。"""
        message = json.dumps({"event": event, "data": data}, ensure_ascii=False)
        disconnected = []
        for ws in self._connections:
            try:
                await ws.send_text(message)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self._connections.remove(ws)


manager = ConnectionManager()


@router.websocket("/live")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """WebSocket 实时端点。

    推送事件类型:
    - session_created: 会话创建
    - session_status_changed: 会话状态变更
    - session_output: 会话输出
    - task_status_changed: 任务状态变更
    - health_update: 系统健康状态更新
    """
    await manager.connect(websocket)
    try:
        while True:
            # 保持连接，接收客户端消息
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                # 处理客户端订阅请求等
                if msg.get("type") == "subscribe":
                    await websocket.send_text(json.dumps({
                        "event": "subscribed",
                        "data": {"channels": msg.get("channels", [])},
                    }, ensure_ascii=False))
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    "event": "error",
                    "data": {"message": "无效的 JSON"},
                }, ensure_ascii=False))
    except WebSocketDisconnect:
        manager.disconnect(websocket)


async def emit_event(event: str, data: dict) -> None:
    """发送实时事件 (供其他模块调用)。"""
    await manager.broadcast(event, data)
