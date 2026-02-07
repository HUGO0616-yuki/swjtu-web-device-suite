"""
设备相关API
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.database import get_db
from app.models.device import Device, DeviceState, DeviceLocation
from app.models.user import User
from app.schemas.device import (
    DeviceCreate, DeviceUpdate, DeviceResponse,
    DeviceStateCreate, DeviceStateResponse,
    DeviceHeartbeat, DeviceLocationResponse,
    DeviceWithLocationResponse
)
from app.api.deps import get_current_active_user, require_admin
from app.cache import DeviceCache, CacheManager, get_device_list_key, CACHE_TTL

router = APIRouter(prefix="/devices", tags=["设备管理"])


@router.post("/", response_model=DeviceResponse, summary="创建设备")
async def create_device(
    device_in: DeviceCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    创建新设备

    需要管理员权限
    """
    # 检查device_id是否已存在
    existing_device = db.query(Device).filter(Device.device_id == device_in.device_id).first()
    if existing_device:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="设备UUID已存在"
        )

    # 检查short_id是否已存在
    existing_short = db.query(Device).filter(Device.short_id == device_in.short_id).first()
    if existing_short:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="设备短标识已存在"
        )

    # 创建设备
    new_device = Device(
        device_id=device_in.device_id,
        short_id=device_in.short_id,
        name=device_in.name,
        description=device_in.description,
        type=device_in.type,
        model=device_in.model,
        manufacturer=device_in.manufacturer,
        status=0,  # 默认离线
        version=device_in.version,
        ip_address=device_in.ip_address,
        mac_address=device_in.mac_address,
        os_info=device_in.os_info,
        cpu_count=device_in.cpu_count,
        memory_gb=device_in.memory_gb
    )
    db.add(new_device)
    db.commit()
    db.refresh(new_device)

    return new_device


@router.get("/", response_model=list[DeviceResponse], summary="获取设备列表")
async def list_devices(
    skip: int = Query(0, ge=0, description="跳过数量"),
    limit: int = Query(100, ge=1, le=1000, description="返回数量"),
    status: Optional[int] = Query(None, description="按状态筛选"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备列表

    支持分页、状态筛选和关键词搜索
    启用缓存：5分钟
    """
    # 生成缓存键
    cache_key = get_device_list_key(page=skip//limit + 1, page_size=limit, status=status, search=search)

    # 尝试从缓存获取
    cached_devices = CacheManager.get(cache_key)
    if cached_devices:
        return cached_devices

    # 缓存未命中，查询数据库
    query = db.query(Device)

    # 状态筛选
    if status is not None:
        query = query.filter(Device.status == status)

    # 关键词搜索
    if search:
        query = query.filter(
            or_(
                Device.name.like(f"%{search}%"),
                Device.device_id.like(f"%{search}%"),
                Device.short_id.like(f"%{search}%"),
                Device.description.like(f"%{search}%")
            )
        )

    devices = query.offset(skip).limit(limit).all()

    # 序列化设备数据
    devices_data = [
        {
            "id": d.id,
            "device_id": d.device_id,
            "short_id": d.short_id,
            "name": d.name,
            "description": d.description,
            "type": d.type,
            "model": d.model,
            "manufacturer": d.manufacturer,
            "status": d.status,
            "last_heartbeat_at": d.last_heartbeat_at.isoformat() if d.last_heartbeat_at else None,
            "last_online_at": d.last_online_at.isoformat() if d.last_online_at else None,
            "version": d.version,
            "ip_address": d.ip_address,
            "mac_address": d.mac_address,
            "os_info": d.os_info,
            "cpu_count": d.cpu_count,
            "memory_gb": float(d.memory_gb) if d.memory_gb else None,
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None
        }
        for d in devices
    ]

    # 存入缓存
    CacheManager.set(cache_key, devices_data, CACHE_TTL['device_list'])

    return devices


@router.get("/{device_id}", response_model=DeviceResponse, summary="获取设备详情")
async def get_device(
    device_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备详细信息

    device_id可以是UUID或短标识
    启用缓存：10分钟
    """
    # 尝试从缓存获取
    cached_device = DeviceCache.get_device(device_id)
    if cached_device:
        return cached_device

    # 缓存未命中，查询数据库
    # 尝试通过UUID查找
    device = db.query(Device).filter(Device.device_id == device_id).first()

    # 如果未找到，尝试通过short_id查找
    if not device:
        device = db.query(Device).filter(Device.short_id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 序列化设备数据
    device_data = {
        "id": device.id,
        "device_id": device.device_id,
        "short_id": device.short_id,
        "name": device.name,
        "description": device.description,
        "type": device.type,
        "model": device.model,
        "manufacturer": device.manufacturer,
        "status": device.status,
        "last_heartbeat_at": device.last_heartbeat_at.isoformat() if device.last_heartbeat_at else None,
        "last_online_at": device.last_online_at.isoformat() if device.last_online_at else None,
        "version": device.version,
        "ip_address": device.ip_address,
        "mac_address": device.mac_address,
        "os_info": device.os_info,
        "cpu_count": device.cpu_count,
        "memory_gb": float(device.memory_gb) if device.memory_gb else None,
        "created_at": device.created_at.isoformat() if device.created_at else None,
        "updated_at": device.updated_at.isoformat() if device.updated_at else None
    }

    # 存入缓存
    DeviceCache.set_device(device_id, device_data)

    return device


@router.put("/{device_id}", response_model=DeviceResponse, summary="更新设备")
async def update_device(
    device_id: str,
    device_in: DeviceUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    更新设备信息

    需要管理员权限
    """
    # 查找设备
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        device = db.query(Device).filter(Device.short_id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 更新字段
    update_data = device_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(device, field, value)

    db.commit()
    db.refresh(device)

    # 清除缓存
    DeviceCache.invalidate_all_device_cache(device_id)
    # 清除设备列表缓存
    CacheManager.delete_pattern("device:list*")

    return device


@router.delete("/{device_id}", summary="删除设备")
async def delete_device(
    device_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    删除设备（软删除）

    需要管理员权限
    """
    # 查找设备
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        device = db.query(Device).filter(Device.short_id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 软删除
    device.deleted_at = datetime.utcnow()
    db.commit()

    # 清除缓存
    DeviceCache.invalidate_all_device_cache(device_id)
    # 清除设备列表缓存
    CacheManager.delete_pattern("device:list*")

    return {"message": "设备已删除"}


@router.post("/heartbeat", summary="设备心跳")
async def device_heartbeat(
    heartbeat: DeviceHeartbeat,
    db: Session = Depends(get_db)
):
    """
    接收设备心跳

    用于Monitor进程向服务器上报心跳
    """
    # 查找设备
    device = db.query(Device).filter(Device.device_id == heartbeat.device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在，请先注册设备"
        )

    # 更新心跳信息
    device.last_heartbeat_at = datetime.utcnow()
    device.status = heartbeat.status

    if heartbeat.status == 1:  # 在线
        device.last_online_at = datetime.utcnow()

    if heartbeat.version:
        device.version = heartbeat.version

    if heartbeat.ip_address:
        device.ip_address = heartbeat.ip_address

    if heartbeat.mac_address:
        device.mac_address = heartbeat.mac_address

    db.commit()

    return {
        "message": "心跳已接收",
        "device_id": device.device_id,
        "status": device.status
    }


@router.post("/state", response_model=DeviceStateResponse, summary="上报设备状态")
async def report_device_state(
    state_in: DeviceStateCreate,
    db: Session = Depends(get_db)
):
    """
    上报设备状态

    用于Monitor进程上报设备运行状态
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == state_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 创建状态记录
    new_state = DeviceState(
        device_id=state_in.device_id,
        cpu_percent=state_in.cpu_percent,
        memory_used_gb=state_in.memory_used_gb,
        memory_percent=state_in.memory_percent,
        disk_used_gb=state_in.disk_used_gb,
        disk_percent=state_in.disk_percent,
        network_status=state_in.network_status,
        uptime_seconds=state_in.uptime_seconds,
        load_average_1min=state_in.load_average_1min,
        load_average_5min=state_in.load_average_5min,
        load_average_15min=state_in.load_average_15min,
        collected_at=state_in.collected_at
    )

    db.add(new_state)

    # 更新设备在线状态
    device.last_heartbeat_at = datetime.utcnow()
    device.status = 1
    device.last_online_at = datetime.utcnow()

    db.commit()
    db.refresh(new_state)

    return new_state


@router.get("/{device_id}/state", response_model=list[DeviceStateResponse], summary="获取设备状态历史")
async def get_device_states(
    device_id: str,
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备状态历史记录

    返回最近的状态数据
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

    # 查询状态历史
    states = db.query(DeviceState).filter(
        DeviceState.device_id == device_id
    ).order_by(
        DeviceState.collected_at.desc()
    ).limit(limit).all()

    return states


@router.get("/locations", response_model=list[DeviceWithLocationResponse], summary="获取设备位置列表")
async def get_devices_with_locations(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取所有有位置信息的设备及其位置数据

    用于地图展示
    """
    # 查询所有设备，左连接位置信息
    devices_with_locations = db.query(Device).outerjoin(
        DeviceLocation, Device.device_id == DeviceLocation.device_id
    ).all()

    result = []
    for device in devices_with_locations:
        # 获取设备的位置信息（默认位置）
        location = db.query(DeviceLocation).filter(
            DeviceLocation.device_id == device.device_id,
            DeviceLocation.is_default == 1
        ).first()

        device_data = {
            "id": device.id,
            "device_id": device.device_id,
            "short_id": device.short_id,
            "name": device.name,
            "description": device.description,
            "type": device.type,
            "status": device.status,
            "last_heartbeat_at": device.last_heartbeat_at,
            "last_online_at": device.last_online_at,
            "location": location
        }
        result.append(DeviceWithLocationResponse(**device_data))

    return result


@router.get("/{device_id}/location", response_model=DeviceLocationResponse, summary="获取设备位置")
async def get_device_location(
    device_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取指定设备的默认位置信息

    device_id可以是UUID或短标识
    """
    # 查找设备
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        device = db.query(Device).filter(Device.short_id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 获取默认位置
    location = db.query(DeviceLocation).filter(
        DeviceLocation.device_id == device.device_id,
        DeviceLocation.is_default == 1
    ).first()

    if not location:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备位置信息未设置"
        )

    return location
