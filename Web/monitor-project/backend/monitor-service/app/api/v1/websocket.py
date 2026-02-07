"""
WebSocket实时通知API
"""
import json
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session

from app.websocket_manager import manager, broadcaster
from app.models.alert import NotificationRecord
from app.core.security import decode_token
from sqlalchemy import desc

router = APIRouter(prefix="/ws", tags=["WebSocket"])


@router.websocket("/notifications")
async def websocket_notifications(
    websocket: WebSocket,
    token: Optional[str] = Query(None, description="JWT Token")
):
    """
    WebSocket通知端点

    用于接收实时通知，包括：
    - 告警通知
    - 设备状态更新
    - 系统通知
    - 数据更新
    - 指令执行状态

    连接时需要提供JWT Token作为查询参数
    """
    # 验证Token并获取用户
    user_id = None
    if token:
        try:
            payload = decode_token(token)
            user_id = payload.get("sub")
            if user_id:
                user_id = int(user_id)
        except Exception:
            pass

    if not user_id:
        await websocket.close(code=4001, reason="Invalid or missing token")
        return

    # 连接WebSocket
    connection_id = await manager.connect(websocket, user_id)

    try:
        # 发送待处理的通知
        await send_pending_notifications(websocket, user_id)

        # 保持连接并处理接收到的消息
        while True:
            data = await websocket.receive_text()
            await handle_websocket_message(user_id, connection_id, data)

    except WebSocketDisconnect:
        await manager.disconnect(connection_id)
    except Exception as e:
        print(f"[WebSocket] 连接异常: {e}")
        await manager.disconnect(connection_id)


async def send_pending_notifications(websocket: WebSocket, user_id: int):
    """
    发送待处理的通知

    Args:
        websocket: WebSocket连接
        user_id: 用户ID
    """
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        # 获取未读的web通知
        pending = db.query(NotificationRecord).filter(
            NotificationRecord.channel == 'web',
            NotificationRecord.status == 'pending'
        ).order_by(desc(NotificationRecord.created_at)).limit(10).all()

        for notification in pending:
            try:
                await websocket.send_json({
                    "type": "notification",
                    "data": {
                        "id": notification.id,
                        "alert_id": notification.alert_id,
                        "subject": notification.subject,
                        "content": notification.content
                    },
                    "timestamp": notification.created_at.isoformat() if notification.created_at else None
                })

                # 标记为已发送
                notification.status = 'sent'

            except Exception as e:
                print(f"[WebSocket] 发送待处理通知失败: {e}")
                break

        db.commit()
    finally:
        db.close()


async def handle_websocket_message(user_id: int, connection_id: str, message: str):
    """
    处理从客户端接收到的WebSocket消息

    Args:
        user_id: 用户ID
        connection_id: 连接ID
        message: 消息内容
    """
    try:
        data = json.loads(message)
        msg_type = data.get("type")

        if msg_type == "ping":
            # 心跳包
            await manager.send_personal_message(user_id, {
                "type": "pong",
                "timestamp": data.get("timestamp")
            })
        elif msg_type == "subscribe":
            # 订阅特定类型的通知
            # 可以在这里实现订阅逻辑
            pass
        elif msg_type == "unsubscribe":
            # 取消订阅
            pass
        else:
            print(f"[WebSocket] 未知消息类型: {msg_type}")

    except json.JSONDecodeError:
        print(f"[WebSocket] 无效的JSON消息: {message}")


# ==================== HTTP API用于测试 ====================

@router.get("/status", summary="获取WebSocket连接状态")
async def get_websocket_status():
    """
    获取当前WebSocket连接状态

    返回在线用户数量和连接总数
    """
    connected_users = manager.get_connected_users()

    return {
        "total_connections": manager.get_connection_count(),
        "connected_users": len(connected_users),
        "user_ids": connected_users
    }


@router.post("/broadcast/test", summary="测试广播消息")
async def broadcast_test_message(
    message: str = "这是一条测试消息",
    user_id: Optional[int] = None
):
    """
    发送测试广播消息

    Args:
        message: 消息内容
        user_id: 指定用户ID（可选），如果指定则只发送给该用户
    """
    if user_id:
        await manager.send_personal_message(user_id, {
            "type": "test",
            "message": message,
            "timestamp": "now"
        })
        return {"message": f"测试消息已发送给用户 {user_id}"}
    else:
        await broadcaster.broadcast_system_notification("测试", message, "info")
        return {"message": "测试广播消息已发送"}


@router.post("/broadcast/alert", summary="广播告警测试")
async def broadcast_alert_test():
    """
    发送测试告警广播

    用于测试告警通知功能
    """
    test_alert = {
        "alert_id": "test_alert_001",
        "rule_name": "测试告警规则",
        "severity": "warning",
        "message": "这是一条测试告警消息",
        "source_name": "测试设备",
        "trigger_value": "95",
        "threshold_value": "80"
    }

    await broadcaster.broadcast_alert(test_alert)

    return {"message": "测试告警广播已发送"}
