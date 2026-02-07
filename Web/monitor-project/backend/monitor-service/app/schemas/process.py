"""
进程监控相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Any
from datetime import datetime


def int_to_bool(v: Any) -> Optional[bool]:
    """将整数转换为布尔值"""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    return bool(v)


class ProcessConfigBase(BaseModel):
    """进程配置基础模型"""
    process_name: str = Field(..., min_length=1, max_length=100, description="进程名称")
    exe_path: str = Field(..., max_length=500, description="可执行文件路径")
    arguments: Optional[List[str]] = Field(None, description="命令行参数")
    working_directory: Optional[str] = Field(None, max_length=500, description="工作目录")
    auto_restart: bool = Field(True, description="是否自动重启")
    collect_data: bool = Field(True, description="是否采集数据")
    collect_logs: bool = Field(True, description="是否采集日志")
    restart_delay_seconds: Optional[int] = Field(0, ge=0, description="重启延迟秒")
    max_restart_count: Optional[int] = Field(5, ge=0, description="最大重启次数")
    priority: Optional[int] = Field(5, ge=1, le=10, description="优先级1-10")
    description: Optional[str] = Field(None, max_length=255, description="进程描述")


class ProcessConfigCreate(BaseModel):
    """创建进程配置"""
    device_id: str
    process_name: str
    exe_path: str
    arguments: Optional[List[str]] = None
    working_directory: Optional[str] = None
    auto_restart: bool = True
    collect_data: bool = True
    collect_logs: bool = True
    restart_delay_seconds: int = 0
    max_restart_count: int = 5
    priority: int = 5
    description: Optional[str] = None


class ProcessConfigUpdate(BaseModel):
    """更新进程配置"""
    exe_path: Optional[str] = None
    arguments: Optional[List[str]] = None
    working_directory: Optional[str] = None
    auto_restart: Optional[bool] = None
    collect_data: Optional[bool] = None
    collect_logs: Optional[bool] = None
    restart_delay_seconds: Optional[int] = None
    max_restart_count: Optional[int] = None
    priority: Optional[int] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProcessConfigResponse(BaseModel):
    """进程配置响应"""
    id: int
    device_id: str
    process_name: str
    exe_path: str
    arguments: Optional[str] = Field(None, description="命令行参数JSON字符串")
    working_directory: Optional[str] = None
    auto_restart: bool = True
    collect_data: bool = True
    collect_logs: bool = True
    restart_delay_seconds: Optional[int] = None
    max_restart_count: Optional[int] = None
    priority: Optional[int] = None
    description: Optional[str] = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    @field_validator('auto_restart', 'collect_data', 'collect_logs', 'is_active', mode='before')
    @classmethod
    def validate_bool_fields(cls, v: Any) -> bool:
        """验证并转换布尔字段"""
        return int_to_bool(v)

    class Config:
        from_attributes = True


class ProcessStateCreate(BaseModel):
    """创建进程状态"""
    device_id: str
    process_name: str
    pid: Optional[int] = None
    is_running: bool
    exit_code: Optional[int] = None
    uptime_seconds: Optional[int] = None
    restart_count: int = 0
    memory_kb: Optional[int] = None
    cpu_percent: Optional[float] = None
    port_listeners: Optional[List[int]] = None
    last_start_at: Optional[datetime] = None
    last_exit_at: Optional[datetime] = None
    collected_at: datetime


class ProcessStateBatchCreate(BaseModel):
    """批量创建进程状态"""
    device_id: str
    states: List[ProcessStateCreate] = Field(..., min_items=1, max_items=1000, description="进程状态列表")


class ProcessStateResponse(BaseModel):
    """进程状态响应"""
    id: int
    device_id: str
    process_name: str
    pid: Optional[int] = None
    is_running: bool = False
    exit_code: Optional[int] = None
    uptime_seconds: Optional[int] = None
    restart_count: int = 0
    memory_kb: Optional[int] = None
    cpu_percent: Optional[float] = None
    port_listeners: Optional[str] = Field(None, description="监听端口JSON字符串")
    last_start_at: Optional[datetime] = None
    last_exit_at: Optional[datetime] = None
    collected_at: datetime
    created_at: datetime

    @field_validator('is_running', mode='before')
    @classmethod
    def validate_is_running(cls, v: Any) -> bool:
        """验证并转换is_running字段"""
        return int_to_bool(v)

    class Config:
        from_attributes = True


class ProcessEventCreate(BaseModel):
    """创建进程事件"""
    device_id: str
    process_name: str
    event_type: str  # started, stopped, restarted, crashed, etc.
    event_data: Optional[dict] = None
    exit_code: Optional[int] = None
    pid: Optional[int] = None
    event_at: datetime


class ProcessEventBatchCreate(BaseModel):
    """批量创建进程事件"""
    device_id: str
    events: List[ProcessEventCreate] = Field(..., min_items=1, max_items=1000, description="进程事件列表")


class ProcessEventResponse(BaseModel):
    """进程事件响应"""
    id: int
    device_id: str
    process_name: str
    event_type: str
    event_data: Optional[str] = Field(None, description="事件详情JSON字符串")
    exit_code: Optional[int] = None
    pid: Optional[int] = None
    event_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class ProcessControlRequest(BaseModel):
    """进程控制请求"""
    action: str = Field(..., description="操作类型: start, stop, restart")
    force: bool = Field(False, description="是否强制执行")
