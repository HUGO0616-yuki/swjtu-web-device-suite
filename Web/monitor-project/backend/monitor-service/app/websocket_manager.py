"""
WebSocket连接管理器

用于实时推送通知、告警和状态更新
"""
import json
import asyncio
from typing import Dict, Set, Any, Optional, List
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.database import get_db


class ConnectionManager:
    """
    WebSocket连接管理器

    管理所有WebSocket连接，支持广播和定向发送消息
    """

    def __init__(self):
        # 活跃连接：{user_id: {connection_id: WebSocket}}
        self.active_connections: Dict[int, Dict[str, WebSocket]] = {}
        # 连接到用户的映射：{connection_id: user_id}
        self.connection_to_user: Dict[str, int] = {}
        # 连接计数器
        self._connection_counter = 0

    async def connect(self, websocket: WebSocket, user_id: int) -> str:
        """
        接受新的WebSocket连接

        Args:
            websocket: WebSocket连接对象
            user_id: 用户ID

        Returns:
            连接ID
        """
        await websocket.accept()

        # 生成唯一连接ID
        connection_id = f"conn_{user_id}_{self._connection_counter}"
        self._connection_counter += 1

        # 添加到活跃连接
        if user_id not in self.active_connections:
            self.active_connections[user_id] = {}

        self.active_connections[user_id][connection_id] = websocket
        self.connection_to_user[connection_id] = user_id

        print(f"[WebSocket] 用户 {user_id} 连接成功 (连接ID: {connection_id})")

        # 发送欢迎消息
        await self.send_personal_message(user_id, {
            "type": "connected",
            "message": "WebSocket连接成功",
            "connection_id": connection_id,
            "timestamp": datetime.now().isoformat()
        })

        return connection_id

    async def disconnect(self, connection_id: str):
        """
        断开WebSocket连接

        Args:
            connection_id: 连接ID
        """
        user_id = self.connection_to_user.get(connection_id)
        if user_id and user_id in self.active_connections:
            if connection_id in self.active_connections[user_id]:
                del self.active_connections[user_id][connection_id]

            # 如果用户没有其他连接，移除用户
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

        if connection_id in self.connection_to_user:
            del self.connection_to_user[connection_id]

        print(f"[WebSocket] 连接断开: {connection_id}")

    async def send_personal_message(self, user_id: int, message: Dict[str, Any]):
        """
        发送消息给指定用户的所有连接

        Args:
            user_id: 用户ID
            message: 消息内容
        """
        if user_id not in self.active_connections:
            return

        # 获取该用户的所有连接
        connections_to_remove = []
        for conn_id, connection in self.active_connections[user_id].items():
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"[WebSocket] 发送消息失败: {e}")
                connections_to_remove.append(conn_id)

        # 移除失效的连接
        for conn_id in connections_to_remove:
            await self.disconnect(conn_id)

    async def broadcast(self, message: Dict[str, Any], exclude_user_id: Optional[int] = None):
        """
        向所有连接广播消息

        Args:
            message: 消息内容
            exclude_user_id: 排除的用户ID（可选）
        """
        # 收集所有需要发送的连接
        all_connections = []
        for user_id, conns in self.active_connections.items():
            if exclude_user_id and user_id == exclude_user_id:
                continue
            for conn_id, connection in conns.items():
                all_connections.append((user_id, conn_id, connection))

        # 发送消息
        for user_id, conn_id, connection in all_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"[WebSocket] 广播消息失败 (用户{user_id}, 连接{conn_id}): {e}")
                await self.disconnect(conn_id)

    async def send_to_users(self, user_ids: List[int], message: Dict[str, Any]):
        """
        发送消息给指定的用户列表

        Args:
            user_ids: 用户ID列表
            message: 消息内容
        """
        for user_id in user_ids:
            await self.send_personal_message(user_id, message)

    def get_connected_users(self) -> List[int]:
        """
        获取所有在线用户ID列表

        Returns:
            在线用户ID列表
        """
        return list(self.active_connections.keys())

    def get_connection_count(self, user_id: Optional[int] = None) -> int:
        """
        获取连接数量

        Args:
            user_id: 用户ID（可选），如果指定则返回该用户的连接数

        Returns:
            连接数量
        """
        if user_id:
            if user_id in self.active_connections:
                return len(self.active_connections[user_id])
            return 0
        return len(self.connection_to_user)


# 全局连接管理器实例
manager = ConnectionManager()


class NotificationBroadcaster:
    """
    通知广播器

    用于发送各种类型的实时通知
    """

    def __init__(self, connection_manager: ConnectionManager):
        self.manager = connection_manager

    async def broadcast_alert(self, alert_data: Dict[str, Any]):
        """
        广播告警通知

        Args:
            alert_data: 告警数据
        """
        message = {
            "type": "alert",
            "data": alert_data,
            "timestamp": datetime.now().isoformat()
        }

        # 发送给所有在线用户
        await self.manager.broadcast(message)

    async def send_device_status_update(self, device_id: str, status: str, user_ids: List[int]):
        """
        发送设备状态更新通知

        Args:
            device_id: 设备ID
            status: 设备状态
            user_ids: 接收通知的用户ID列表
        """
        message = {
            "type": "device_status",
            "data": {
                "device_id": device_id,
                "status": status
            },
            "timestamp": datetime.now().isoformat()
        }

        await self.manager.send_to_users(user_ids, message)

    async def broadcast_system_notification(self, title: str, message: str, level: str = "info"):
        """
        广播系统通知

        Args:
            title: 通知标题
            message: 通知内容
            level: 通知级别 (info, warning, error, success)
        """
        notification = {
            "type": "system_notification",
            "data": {
                "title": title,
                "message": message,
                "level": level
            },
            "timestamp": datetime.now().isoformat()
        }

        await self.manager.broadcast(notification)

    async def send_command_update(self, user_id: int, command_data: Dict[str, Any]):
        """
        发送指令执行状态更新

        Args:
            user_id: 用户ID
            command_data: 指令数据
        """
        message = {
            "type": "command_update",
            "data": command_data,
            "timestamp": datetime.now().isoformat()
        }

        await self.manager.send_personal_message(user_id, message)

    async def broadcast_data_update(self, device_id: str, data_type: str, value: float):
        """
        广播数据更新通知

        Args:
            device_id: 设备ID
            data_type: 数据类型
            value: 数据值
        """
        message = {
            "type": "data_update",
            "data": {
                "device_id": device_id,
                "data_type": data_type,
                "value": value
            },
            "timestamp": datetime.now().isoformat()
        }

        await self.manager.broadcast(message)


# 全局通知广播器实例
broadcaster = NotificationBroadcaster(manager)
