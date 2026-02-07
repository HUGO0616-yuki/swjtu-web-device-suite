"""
设备指令相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime


class CommandBase(BaseModel):
    """指令基础模型"""
    device_id: str = Field(..., min_length=1, max_length=36, description="设备UUID")
    command_type: str = Field(..., pattern="^(start|stop|restart|config|query)$", description="指令类型")
    command_params: Optional[Dict[str, Any]] = Field(None, description="指令参数")
    target_process: Optional[str] = Field(None, max_length=100, description="目标进程名称")
    priority: int = Field(5, ge=1, le=10, description="优先级")
    timeout_seconds: Optional[int] = Field(None, ge=1, le=3600, description="超时时间")


class CommandCreate(CommandBase):
    """创建指令"""
    max_retries: Optional[int] = Field(3, ge=0, le=10, description="最大重试次数")


class CommandUpdate(BaseModel):
    """更新指令（主要用于确认）"""
    status: Optional[int] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class CommandResponse(BaseModel):
    """指令响应"""
    id: int
    device_id: str
    command_type: str
    command_params: Optional[str] = None
    target_process: Optional[str] = None
    status: int
    result: Optional[str] = None
    error_message: Optional[str] = None
    priority: int
    timeout_seconds: Optional[int] = None
    retry_count: int
    max_retries: int
    sent_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CommandConfirm(BaseModel):
    """指令确认"""
    command_id: int = Field(..., description="指令ID")
    status: int = Field(..., ge=0, le=6, description="状态")
    result: Optional[Dict[str, Any]] = Field(None, description="执行结果")
    error_message: Optional[str] = Field(None, max_length=1000, description="错误信息")


class CommandQueueResponse(BaseModel):
    """指令队列响应"""
    id: int
    device_id: str
    command_type: str
    command_params: Optional[str] = None
    target_process: Optional[str] = None
    priority: int
    timeout_seconds: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True
