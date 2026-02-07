"""
进程监控相关API
"""
import json
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.process import ProcessConfig, ProcessState, ProcessEvent
from app.models.device import Device
from app.models.user import User
from app.schemas.process import (
    ProcessConfigCreate, ProcessConfigUpdate, ProcessConfigResponse,
    ProcessStateCreate, ProcessStateBatchCreate, ProcessStateResponse,
    ProcessEventCreate, ProcessEventBatchCreate, ProcessEventResponse,
    ProcessControlRequest
)
from app.api.deps import get_current_active_user, require_admin

router = APIRouter(prefix="/processes", tags=["进程监控"])


# ==================== 进程配置管理 ====================

@router.post("/configs", response_model=ProcessConfigResponse, summary="创建进程配置")
async def create_process_config(
    config_in: ProcessConfigCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    创建进程配置

    需要管理员权限
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == config_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 检查是否已存在同名配置
    existing = db.query(ProcessConfig).filter(
        ProcessConfig.device_id == config_in.device_id,
        ProcessConfig.process_name == config_in.process_name
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该设备的进程配置已存在"
        )

    # 创建配置
    new_config = ProcessConfig(
        device_id=config_in.device_id,
        process_name=config_in.process_name,
        exe_path=config_in.exe_path,
        arguments=json.dumps(config_in.arguments) if config_in.arguments else None,
        working_directory=config_in.working_directory,
        auto_restart=1 if config_in.auto_restart else 0,
        collect_data=1 if config_in.collect_data else 0,
        collect_logs=1 if config_in.collect_logs else 0,
        restart_delay_seconds=config_in.restart_delay_seconds,
        max_restart_count=config_in.max_restart_count,
        priority=config_in.priority,
        description=config_in.description
    )

    db.add(new_config)
    db.commit()
    db.refresh(new_config)

    return new_config


@router.get("/configs", response_model=list[ProcessConfigResponse], summary="获取进程配置列表")
async def list_process_configs(
    device_id: Optional[str] = Query(None, description="设备UUID"),
    is_active: Optional[bool] = Query(None, description="是否激活"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取进程配置列表

    支持按设备和激活状态筛选
    """
    query = db.query(ProcessConfig)

    if device_id:
        query = query.filter(ProcessConfig.device_id == device_id)

    if is_active is not None:
        query = query.filter(ProcessConfig.is_active == (1 if is_active else 0))

    configs = query.order_by(ProcessConfig.priority).all()
    return configs


@router.get("/configs/{config_id}", response_model=ProcessConfigResponse, summary="获取进程配置详情")
async def get_process_config(
    config_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取进程配置详情"""
    config = db.query(ProcessConfig).filter(ProcessConfig.id == config_id).first()

    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="进程配置不存在"
        )

    return config


@router.put("/configs/{config_id}", response_model=ProcessConfigResponse, summary="更新进程配置")
async def update_process_config(
    config_id: int,
    config_in: ProcessConfigUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    更新进程配置

    需要管理员权限
    """
    config = db.query(ProcessConfig).filter(ProcessConfig.id == config_id).first()

    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="进程配置不存在"
        )

    # 更新字段
    update_data = config_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field == "arguments" and value is not None:
            setattr(config, field, json.dumps(value))
        elif field in ["auto_restart", "collect_data", "collect_logs", "is_active"] and value is not None:
            setattr(config, field, 1 if value else 0)
        else:
            setattr(config, field, value)

    db.commit()
    db.refresh(config)

    return config


@router.delete("/configs/{config_id}", summary="删除进程配置")
async def delete_process_config(
    config_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    删除进程配置

    需要管理员权限
    """
    config = db.query(ProcessConfig).filter(ProcessConfig.id == config_id).first()

    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="进程配置不存在"
        )

    db.delete(config)
    db.commit()

    return {"message": "进程配置已删除"}


# ==================== 进程状态上报 ====================

@router.post("/state", response_model=ProcessStateResponse, summary="上报进程状态")
async def report_process_state(
    state_in: ProcessStateCreate,
    db: Session = Depends(get_db)
):
    """
    上报进程状态

    用于Monitor进程上报状态
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == state_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 创建状态记录
    new_state = ProcessState(
        device_id=state_in.device_id,
        process_name=state_in.process_name,
        pid=state_in.pid,
        is_running=1 if state_in.is_running else 0,
        exit_code=state_in.exit_code,
        uptime_seconds=state_in.uptime_seconds,
        restart_count=state_in.restart_count,
        memory_kb=state_in.memory_kb,
        cpu_percent=state_in.cpu_percent,
        port_listeners=json.dumps(state_in.port_listeners) if state_in.port_listeners else None,
        last_start_at=state_in.last_start_at,
        last_exit_at=state_in.last_exit_at,
        collected_at=state_in.collected_at
    )

    db.add(new_state)
    db.commit()
    db.refresh(new_state)

    return new_state


@router.post("/state/batch", summary="批量上报进程状态")
async def report_process_state_batch(
    batch_in: ProcessStateBatchCreate,
    db: Session = Depends(get_db)
):
    """
    批量上报进程状态

    用于Monitor进程批量上报多个进程的状态
    支持最多1000条数据批量上报
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == batch_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 批量创建状态记录
    state_records = []
    for state_in in batch_in.states:
        new_state = ProcessState(
            device_id=batch_in.device_id,
            process_name=state_in.process_name,
            pid=state_in.pid,
            is_running=1 if state_in.is_running else 0,
            exit_code=state_in.exit_code,
            uptime_seconds=state_in.uptime_seconds,
            restart_count=state_in.restart_count,
            memory_kb=state_in.memory_kb,
            cpu_percent=state_in.cpu_percent,
            port_listeners=json.dumps(state_in.port_listeners) if state_in.port_listeners else None,
            last_start_at=state_in.last_start_at,
            last_exit_at=state_in.last_exit_at,
            collected_at=state_in.collected_at
        )
        state_records.append(new_state)

    # 批量保存
    db.bulk_save_objects(state_records)
    db.commit()

    return {
        "message": f"成功上报 {len(state_records)} 条进程状态",
        "count": len(state_records)
    }


@router.get("/state/{device_id}", response_model=list[ProcessStateResponse], summary="获取设备进程状态")
async def get_device_process_states(
    device_id: str,
    process_name: Optional[str] = Query(None, description="进程名称"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备进程状态列表

    返回最新的状态数据
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 查询状态
    query = db.query(ProcessState).filter(ProcessState.device_id == device_id)

    if process_name:
        query = query.filter(ProcessState.process_name == process_name)

    states = query.order_by(desc(ProcessState.collected_at)).limit(limit).all()

    return states


# ==================== 进程事件 ====================

@router.post("/events", response_model=ProcessEventResponse, summary="上报进程事件")
async def report_process_event(
    event_in: ProcessEventCreate,
    db: Session = Depends(get_db)
):
    """
    上报进程事件

    用于Monitor进程上报事件（启动、停止、崩溃等）
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == event_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 创建事件记录
    new_event = ProcessEvent(
        device_id=event_in.device_id,
        process_name=event_in.process_name,
        event_type=event_in.event_type,
        event_data=json.dumps(event_in.event_data) if event_in.event_data else None,
        exit_code=event_in.exit_code,
        pid=event_in.pid,
        event_at=event_in.event_at
    )

    db.add(new_event)
    db.commit()
    db.refresh(new_event)

    return new_event


@router.post("/events/batch", summary="批量上报进程事件")
async def report_process_event_batch(
    batch_in: ProcessEventBatchCreate,
    db: Session = Depends(get_db)
):
    """
    批量上报进程事件

    用于Monitor进程批量上报多个进程事件
    支持最多1000条数据批量上报
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == batch_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 批量创建事件记录
    event_records = []
    for event_in in batch_in.events:
        new_event = ProcessEvent(
            device_id=batch_in.device_id,
            process_name=event_in.process_name,
            event_type=event_in.event_type,
            event_data=json.dumps(event_in.event_data) if event_in.event_data else None,
            exit_code=event_in.exit_code,
            pid=event_in.pid,
            event_at=event_in.event_at
        )
        event_records.append(new_event)

    # 批量保存
    db.bulk_save_objects(event_records)
    db.commit()

    return {
        "message": f"成功上报 {len(event_records)} 条进程事件",
        "count": len(event_records)
    }


@router.get("/events/{device_id}", response_model=list[ProcessEventResponse], summary="获取进程事件列表")
async def get_process_events(
    device_id: str,
    event_type: Optional[str] = Query(None, description="事件类型"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取进程事件列表

    返回最新的事件记录
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 查询事件
    query = db.query(ProcessEvent).filter(ProcessEvent.device_id == device_id)

    if event_type:
        query = query.filter(ProcessEvent.event_type == event_type)

    events = query.order_by(desc(ProcessEvent.event_at)).limit(limit).all()

    return events


# ==================== 进程配置查询（供Monitor使用）====================

@router.get("/configs/by-device/{device_id}", response_model=list[ProcessConfigResponse], summary="获取设备所有进程配置")
async def get_device_process_configs(
    device_id: str,
    db: Session = Depends(get_db)
):
    """
    获取设备的所有激活进程配置

    供Monitor进程拉取配置使用
    """
    configs = db.query(ProcessConfig).filter(
        ProcessConfig.device_id == device_id,
        ProcessConfig.is_active == 1
    ).order_by(ProcessConfig.priority).all()

    return configs
