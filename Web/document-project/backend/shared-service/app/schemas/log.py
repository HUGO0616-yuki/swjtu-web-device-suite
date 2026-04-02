"""
日志相关Schema
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class OperationLogResponse(BaseModel):
    """操作日志响应Schema"""
    id: int
    user_id: Optional[int]
    username: Optional[str]
    service: str
    operation: str
    project_id: Optional[int] = None
    resource: Optional[str]
    resource_type: Optional[str] = None
    resource_id: Optional[int] = None
    resource_name: Optional[str] = None
    details: Optional[str] = None
    request_id: Optional[str] = None
    method: Optional[str]
    path: Optional[str]
    ip_address: Optional[str]
    status_code: Optional[int]
    response_time_ms: Optional[int]
    error_message: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OperationLogListResponse(BaseModel):
    """操作日志列表响应Schema"""
    items: list[OperationLogResponse]
    total: int
    page: int
    page_size: int
