"""
数据采集相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Any, Dict
from datetime import datetime


def int_to_bool(v: Any) -> Optional[bool]:
    """将整数转换为布尔值"""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    return bool(v)


class DeviceDataBase(BaseModel):
    """设备数据基础模型"""
    data_type: str = Field(..., pattern="^(cpu|memory|disk|network|custom)$", description="数据类型")
    metric_name: str = Field(..., min_length=1, max_length=100, description="指标名称")
    metric_value: Any = Field(..., description="指标值")
    unit: Optional[str] = Field(None, max_length=50, description="单位")
    timestamp: datetime = Field(..., description="数据时间戳")
    is_compressed: bool = Field(False, description="是否压缩")
    tags: Optional[Dict[str, str]] = Field(None, description="标签")
    meta_info: Optional[Dict[str, Any]] = Field(None, description="元数据")


class DeviceDataCreate(BaseModel):
    """创建设备数据"""
    device_id: str
    data_type: str
    metric_name: str
    metric_value: Any
    unit: Optional[str] = None
    timestamp: datetime
    is_compressed: bool = False
    tags: Optional[Dict[str, str]] = None
    meta_info: Optional[Dict[str, Any]] = None


class DeviceDataBatchCreate(BaseModel):
    """批量创建设备数据"""
    device_id: str
    data: List[DeviceDataBase]


class DeviceDataResponse(BaseModel):
    """设备数据响应"""
    id: int
    device_id: str
    data_type: str
    metric_name: str
    metric_value: str
    unit: Optional[str] = None
    timestamp: datetime
    collected_at: datetime
    is_compressed: bool = False
    tags: Optional[str] = None
    meta_info: Optional[str] = None
    created_at: datetime

    @field_validator('is_compressed', mode='before')
    @classmethod
    def validate_is_compressed(cls, v: Any) -> bool:
        """验证并转换is_compressed字段"""
        return int_to_bool(v)

    class Config:
        from_attributes = True


class DeviceDataQuery(BaseModel):
    """数据查询参数"""
    data_type: Optional[str] = Field(None, pattern="^(cpu|memory|disk|network|custom)$")
    metric_name: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    limit: int = Field(100, ge=1, le=10000)
    offset: int = Field(0, ge=0)
    aggregation: Optional[str] = Field(None, pattern="^(raw|avg|min|max|sum|count)$")


class DeviceDataStatsResponse(BaseModel):
    """设备数据统计响应"""
    id: int
    device_id: str
    data_type: str
    metric_name: str
    time_period: str
    period_start: datetime
    period_end: datetime
    avg_value: Optional[float] = None
    max_value: Optional[float] = None
    min_value: Optional[float] = None
    sum_value: Optional[float] = None
    count: int
    stddev: Optional[float] = None
    percentile_50: Optional[float] = None
    percentile_90: Optional[float] = None
    percentile_95: Optional[float] = None
    percentile_99: Optional[float] = None
    first_value: Optional[str] = None
    last_value: Optional[str] = None
    updated_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class DataAggregationRequest(BaseModel):
    """数据聚合请求"""
    data_type: str = Field(..., description="数据类型")
    metric_name: str = Field(..., description="指标名称")
    time_period: str = Field(..., pattern="^(minute|hour|day|week|month)$", description="时间周期")
    start_time: datetime = Field(..., description="开始时间")
    end_time: datetime = Field(..., description="结束时间")
    aggregations: List[str] = Field(..., description="聚合类型列表(avg, min, max, sum, count)")


class DataDeleteRequest(BaseModel):
    """数据删除请求"""
    before_date: datetime = Field(..., description="删除此日期之前的数据")
    data_type: Optional[str] = Field(None, description="数据类型筛选")
