"""
操作日志相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class OperationLogBase(BaseModel):
    """操作日志基础模型"""
    operation: str
    module: str
    description: Optional[str] = None
    method: str
    url: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_params: Optional[str] = None
    response_status: Optional[int] = None
    error_message: Optional[str] = None
    execution_time: Optional[int] = None


class OperationLogCreate(OperationLogBase):
    """创建操作日志"""
    user_id: Optional[int] = None
    username: str


class OperationLogResponse(OperationLogBase):
    """操作日志响应"""
    id: int
    user_id: Optional[int] = None
    username: str
    created_at: datetime

    class Config:
        from_attributes = True


class OperationLogListResponse(BaseModel):
    """操作日志列表响应"""
    total: int
    items: list[OperationLogResponse]


class OperationLogQuery(BaseModel):
    """操作日志查询参数"""
    user_id: Optional[int] = None
    username: Optional[str] = None
    operation: Optional[str] = None
    module: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    response_status: Optional[int] = None


class OperationLogStats(BaseModel):
    """操作日志统计"""
    total: int
    today_count: int
    success_count: int
    error_count: int
    module_stats: dict[str, int]
    operation_stats: dict[str, int]
