"""
数据流和日志流的 Schema 定义
Monitor-webAPI v3.0 - stdout/stderr 捕获功能
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


# ==================== 数据流 Schemas ====================

class DataStreamCreate(BaseModel):
    """创建数据流请求"""
    device_id: str = Field(..., description="设备ID")
    process_name: str = Field(..., description="进程名称")
    content: str = Field(..., description="原始JSON内容")
    captured_at: str = Field(..., description="捕获时间（ISO 8601格式）")


class DataStreamResponse(BaseModel):
    """数据流响应"""
    id: int
    stored: bool


# ==================== 日志流 Schemas ====================

class LogStreamCreate(BaseModel):
    """创建日志流请求"""
    device_id: str = Field(..., description="设备ID")
    process_name: str = Field(..., description="进程名称")
    content: str = Field(..., description="原始日志内容（JSON或文本）")
    captured_at: str = Field(..., description="捕获时间（ISO 8061格式）")


# ==================== 通用 Schemas ====================

class StreamListItem(BaseModel):
    """流列表项"""
    id: int
    device_id: str
    device_short_id: str
    process_name: str
    stream_type: str
    raw_content: str
    captured_at: Optional[str] = None
    # 数据流特有字段
    sensor_id: Optional[str] = None
    # 日志流特有字段
    log_level: Optional[str] = None
    log_message: Optional[str] = None


class StreamListResponse(BaseModel):
    """流列表响应"""
    total: int
    items: List[StreamListItem]


class BatchInsertRequest(BaseModel):
    """批量插入请求"""
    device_id: str
    process_name: str
    items: List[dict]


class BatchInsertResponse(BaseModel):
    """批量插入响应"""
    code: int = Field(0, description="状态码，0表示成功")
    message: str = Field(..., description="响应消息")
    data: Dict[str, int]


class StreamStats(BaseModel):
    """统计信息"""
    total_records: int
    device_count: int
    process_count: int
    earliest_capture: Optional[str] = None
    latest_capture: Optional[str] = None


class DataStreamStats(BaseModel):
    """数据流统计"""
    total_records: int
    device_count: int
    process_count: int
    earliest_capture: Optional[str] = None
    latest_capture: Optional[str] = None
    storage_size_mb: float


class LogStreamStats(BaseModel):
    """日志流统计"""
    total_records: int
    device_count: int
    process_count: int
    earliest_capture: Optional[str] = None
    latest_capture: Optional[str] = None
    storage_size_mb: float


class StreamStatsResponse(BaseModel):
    """流统计响应"""
    data_streams: DataStreamStats
    log_streams: LogStreamStats
