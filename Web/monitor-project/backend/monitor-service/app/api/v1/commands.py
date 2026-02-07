"""
设备指令相关API
"""
import json
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.command import DeviceCommand
from app.models.device import Device
from app.models.user import User
from app.schemas.command import (
    CommandCreate, CommandUpdate, CommandResponse,
    CommandConfirm, CommandQueueResponse
)
from app.api.deps import get_current_active_user, require_admin

router = APIRouter(prefix="/commands", tags=["设备指令"])


# ==================== 指令下发（管理端） ====================

@router.post("/", response_model=CommandResponse, summary="下发指令")
async def create_command(
    command_in: CommandCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    下发指令到设备

    支持的指令类型：
    - start: 启动进程
    - stop: 停止进程
    - restart: 重启进程
    - config: 更新配置
    - query: 查询状态
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == command_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 检查设备状态（离线设备可能无法接收指令）
    if device.status == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="设备离线，无法下发指令"
        )

    # 创建指令
    new_command = DeviceCommand(
        device_id=command_in.device_id,
        command_type=command_in.command_type,
        command_params=json.dumps(command_in.command_params) if command_in.command_params else None,
        target_process=command_in.target_process,
        priority=command_in.priority,
        timeout_seconds=command_in.timeout_seconds,
        max_retries=command_in.max_retries,
        status=0,  # 待发送
        created_by=current_user.id
    )

    db.add(new_command)
    db.commit()
    db.refresh(new_command)

    return new_command


# ==================== 指令查询（管理端） ====================
# 注意：更具体的路由必须放在前面，避免被 /{command_id} 匹配

@router.get("/device/{device_id}", response_model=list[CommandResponse], summary="获取设备指令列表")
async def get_device_commands(
    device_id: str,
    status: Optional[int] = Query(None, description="按状态筛选"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备的指令列表

    返回最新的指令记录
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        device = db.query(Device).filter(Device.short_id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 查询指令
    query = db.query(DeviceCommand).filter(DeviceCommand.device_id == device_id)

    if status is not None:
        query = query.filter(DeviceCommand.status == status)

    commands = query.order_by(desc(DeviceCommand.created_at)).limit(limit).all()

    return commands


# ==================== 指令队列（设备端） ====================

@router.get("/queue/pending/{device_id}", response_model=list[CommandQueueResponse], summary="获取待处理指令队列")
async def get_pending_commands(
    device_id: str,
    db: Session = Depends(get_db)
):
    """
    获取设备的待处理指令队列

    供Monitor进程轮询使用
    """
    # 查询待发送和已发送但未确认的指令
    commands = db.query(DeviceCommand).filter(
        DeviceCommand.device_id == device_id,
        DeviceCommand.status.in_([0, 1])  # 待发送或已发送
    ).order_by(
        DeviceCommand.priority.asc(),  # 优先级升序
        DeviceCommand.created_at.asc()  # 创建时间升序
    ).limit(10).all()

    # 更新状态为已发送
    for cmd in commands:
        if cmd.status == 0:
            cmd.status = 1  # 已发送
            cmd.sent_at = datetime.utcnow()

    db.commit()

    return commands


@router.post("/confirm", summary="确认指令执行结果")
async def confirm_command(
    confirm_in: CommandConfirm,
    db: Session = Depends(get_db)
):
    """
    确认指令执行结果

    供Monitor进程上报执行结果使用
    """
    # 查找指令
    command = db.query(DeviceCommand).filter(DeviceCommand.id == confirm_in.command_id).first()

    if not command:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指令不存在"
        )

    # 更新指令状态
    command.status = confirm_in.status

    if confirm_in.result:
        command.result = json.dumps(confirm_in.result)

    if confirm_in.error_message:
        command.error_message = confirm_in.error_message

    # 根据状态更新时间戳
    if confirm_in.status == 2:  # 已接收
        command.received_at = datetime.utcnow()
    elif confirm_in.status in [3, 4, 5, 6]:  # 执行中、成功、失败、超时
        command.completed_at = datetime.utcnow()

    db.commit()
    db.refresh(command)

    return {
        "message": "指令确认成功",
        "command_id": command.id,
        "status": command.status
    }


@router.get("/{command_id}", response_model=CommandResponse, summary="获取指令详情")
async def get_command(
    command_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取指令详情"""
    command = db.query(DeviceCommand).filter(DeviceCommand.id == command_id).first()

    if not command:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指令不存在"
        )

    return command


# ==================== 指令管理（管理端） ====================

@router.put("/{command_id}", response_model=CommandResponse, summary="更新指令")
async def update_command(
    command_id: int,
    command_in: CommandUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    更新指令

    需要管理员权限
    """
    command = db.query(DeviceCommand).filter(DeviceCommand.id == command_id).first()

    if not command:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指令不存在"
        )

    # 更新字段
    update_data = command_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field == "result" and value is not None:
            setattr(command, field, json.dumps(value))
        else:
            setattr(command, field, value)

    db.commit()
    db.refresh(command)

    return command


@router.delete("/{command_id}", summary="取消/删除指令")
async def cancel_command(
    command_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    取消或删除指令

    需要管理员权限
    只能删除待执行或执行中的指令
    """
    command = db.query(DeviceCommand).filter(DeviceCommand.id == command_id).first()

    if not command:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指令不存在"
        )

    # 检查指令状态
    if command.status in [4, 5]:  # 已成功或已失败
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已完成的指令不能删除"
        )

    db.delete(command)
    db.commit()

    return {"message": "指令已删除"}


@router.post("/retry/{command_id}", response_model=CommandResponse, summary="重试失败的指令")
async def retry_command(
    command_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    重试失败的指令

    需要管理员权限
    """
    command = db.query(DeviceCommand).filter(DeviceCommand.id == command_id).first()

    if not command:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指令不存在"
        )

    # 检查是否可以重试
    if command.retry_count >= command.max_retries:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已达到最大重试次数"
        )

    # 重置指令状态
    command.status = 0  # 待发送
    command.retry_count += 1
    command.result = None
    command.error_message = None
    command.sent_at = None
    command.received_at = None
    command.completed_at = None

    db.commit()
    db.refresh(command)

    return command
