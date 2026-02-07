"""
日志相关Schema
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field


class OperationLogResponse(BaseModel):
    """操作日志响应Schema"""
    id: int
    user_id: Optional[int]
    username: Optional[str]
    service: str
    operation: str
    resource: Optional[str]
    method: Optional[str]
    path: Optional[str]
    ip_address: Optional[str]
    status_code: Optional[int]
    response_time_ms: Optional[int]
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class OperationLogListResponse(BaseModel):
    """操作日志列表响应Schema"""
    items: list[OperationLogResponse]
    total: int
    page: int
    page_size: int
