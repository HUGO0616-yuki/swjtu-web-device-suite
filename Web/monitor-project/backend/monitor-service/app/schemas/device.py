"""
设备相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DeviceBase(BaseModel):
    """设备基础模型"""
    name: str = Field(..., min_length=1, max_length=100, description="设备名称")
    description: Optional[str] = Field(None, max_length=255, description="设备描述")
    type: Optional[str] = Field(None, max_length=50, description="设备类型")
    model: Optional[str] = Field(None, max_length=50, description="设备型号")
    manufacturer: Optional[str] = Field(None, max_length=100, description="制造商")


class DeviceCreate(BaseModel):
    """创建设备"""
    device_id: str = Field(..., min_length=1, max_length=36, description="设备UUID")
    short_id: str = Field(..., min_length=1, max_length=10, description="设备短标识")
    name: str
    description: Optional[str] = None
    type: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    version: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    os_info: Optional[str] = None
    cpu_count: Optional[int] = None
    memory_gb: Optional[float] = None


class DeviceUpdate(BaseModel):
    """更新设备"""
    name: Optional[str] = None
    description: Optional[str] = None
    type: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    status: Optional[int] = None


class DeviceResponse(BaseModel):
    """设备响应"""
    id: int
    device_id: str
    short_id: str
    name: str
    description: Optional[str] = None
    type: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    status: int
    last_heartbeat_at: Optional[datetime] = None
    last_online_at: Optional[datetime] = None
    version: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    os_info: Optional[str] = None
    cpu_count: Optional[int] = None
    memory_gb: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DeviceStateCreate(BaseModel):
    """创建设备状态"""
    device_id: str
    cpu_percent: Optional[float] = None
    memory_used_gb: Optional[float] = None
    memory_percent: Optional[float] = None
    disk_used_gb: Optional[float] = None
    disk_percent: Optional[float] = None
    network_status: Optional[int] = None
    uptime_seconds: Optional[int] = None
    load_average_1min: Optional[float] = None
    load_average_5min: Optional[float] = None
    load_average_15min: Optional[float] = None
    collected_at: datetime


class DeviceStateResponse(BaseModel):
    """设备状态响应"""
    id: int
    device_id: str
    cpu_percent: Optional[float] = None
    memory_used_gb: Optional[float] = None
    memory_percent: Optional[float] = None
    disk_used_gb: Optional[float] = None
    disk_percent: Optional[float] = None
    network_status: Optional[int] = None
    uptime_seconds: Optional[int] = None
    load_average_1min: Optional[float] = None
    load_average_5min: Optional[float] = None
    load_average_15min: Optional[float] = None
    collected_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class DeviceHeartbeat(BaseModel):
    """设备心跳"""
    device_id: str
    status: int = Field(..., ge=0, le=2, description="设备状态")
    version: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None


class DeviceLocationResponse(BaseModel):
    """设备位置响应"""
    id: int
    device_id: str
    location_name: str
    address: Optional[str] = None
    latitude: float
    longitude: float
    altitude: Optional[float] = None
    timezone: Optional[str] = None
    is_default: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DeviceWithLocationResponse(BaseModel):
    """设备与位置信息响应"""
    id: int
    device_id: str
    short_id: str
    name: str
    description: Optional[str] = None
    type: Optional[str] = None
    status: int
    last_heartbeat_at: Optional[datetime] = None
    last_online_at: Optional[datetime] = None
    location: Optional[DeviceLocationResponse] = None

    class Config:
        from_attributes = True
