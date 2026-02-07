"""
告警系统相关的 Pydantic 模型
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


class AlertRuleBase(BaseModel):
    """告警规则基础模型"""
    name: str = Field(..., min_length=1, max_length=200, description="规则名称")
    description: Optional[str] = Field(None, description="规则描述")
    rule_type: str = Field("threshold", pattern="^(threshold|anomaly|composite|custom)$", description="规则类型")
    source_type: str = Field(..., description="来源类型")
    source_filter: Optional[Dict[str, Any]] = Field(None, description="来源筛选条件")
    condition_type: str = Field(..., description="条件类型")
    threshold_value: Optional[str] = Field(None, max_length=200, description="阈值")
    threshold_range: Optional[Dict[str, Any]] = Field(None, description="阈值范围")
    time_window: Optional[int] = Field(None, ge=0, description="时间窗口(秒)")
    aggregation: Optional[str] = Field(None, description="聚合方式")
    severity: str = Field("warning", pattern="^(info|warning|critical|emergency)$", description="严重程度")
    enabled: bool = Field(True, description="是否启用")
    silence_duration: Optional[int] = Field(None, ge=0, description="静默时长(秒)")
    max_notifications_per_hour: Optional[int] = Field(None, ge=0, description="每小时最大通知次数")
    notification_channels: Optional[List[str]] = Field(None, description="通知渠道")
    expression: Optional[str] = Field(None, description="自定义表达式")


class AlertRuleCreate(BaseModel):
    """创建告警规则"""
    name: str
    description: Optional[str] = None
    rule_type: str = "threshold"
    source_type: str
    source_filter: Optional[Dict[str, Any]] = None
    condition_type: str
    threshold_value: Optional[str] = None
    threshold_range: Optional[Dict[str, Any]] = None
    time_window: Optional[int] = None
    aggregation: Optional[str] = None
    severity: str = "warning"
    enabled: bool = True
    silence_duration: Optional[int] = None
    max_notifications_per_hour: Optional[int] = None
    notification_channels: Optional[List[str]] = None
    expression: Optional[str] = None


class AlertRuleUpdate(BaseModel):
    """更新告警规则"""
    name: Optional[str] = None
    description: Optional[str] = None
    rule_type: Optional[str] = None
    source_type: Optional[str] = None
    source_filter: Optional[Dict[str, Any]] = None
    condition_type: Optional[str] = None
    threshold_value: Optional[str] = None
    threshold_range: Optional[Dict[str, Any]] = None
    time_window: Optional[int] = None
    aggregation: Optional[str] = None
    severity: Optional[str] = None
    enabled: Optional[bool] = None
    silence_duration: Optional[int] = None
    max_notifications_per_hour: Optional[int] = None
    notification_channels: Optional[List[str]] = None
    expression: Optional[str] = None


class AlertRuleResponse(BaseModel):
    """告警规则响应"""
    id: int
    name: str
    description: Optional[str] = None
    rule_type: str
    source_type: str
    source_filter: Optional[str] = None
    condition_type: str
    threshold_value: Optional[str] = None
    threshold_range: Optional[str] = None
    time_window: Optional[int] = None
    aggregation: Optional[str] = None
    severity: str
    enabled: bool = True
    silence_duration: Optional[int] = None
    max_notifications_per_hour: Optional[int] = None
    notification_channels: Optional[str] = None
    expression: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    @field_validator('enabled', mode='before')
    @classmethod
    def validate_enabled(cls, v: Any) -> bool:
        """验证并转换enabled字段"""
        return int_to_bool(v)

    class Config:
        from_attributes = True


class AlertRecordBase(BaseModel):
    """告警记录基础模型"""
    rule_id: int = Field(..., description="规则ID")
    rule_name: str = Field(..., description="规则名称")
    alert_id: str = Field(..., description="告警唯一标识")
    severity: str = Field(..., pattern="^(info|warning|critical|emergency)$", description="严重程度")
    source_type: str = Field(..., description="来源类型")
    source_id: str = Field(..., description="来源ID")
    source_name: Optional[str] = Field(None, description="来源名称")
    trigger_value: Optional[str] = Field(None, description="触发值")
    threshold_value: Optional[str] = Field(None, description="阈值")
    message: str = Field(..., description="告警消息")
    details: Optional[Dict[str, Any]] = Field(None, description="详细信息")
    labels: Optional[Dict[str, str]] = Field(None, description="标签")
    annotations: Optional[Dict[str, str]] = Field(None, description="注解")


class AlertRecordCreate(BaseModel):
    """创建告警记录"""
    rule_id: int
    rule_name: str
    alert_id: str
    severity: str
    source_type: str
    source_id: str
    source_name: Optional[str] = None
    trigger_value: Optional[str] = None
    threshold_value: Optional[str] = None
    message: str
    details: Optional[Dict[str, Any]] = None
    labels: Optional[Dict[str, str]] = None
    annotations: Optional[Dict[str, str]] = None


class AlertRecordResponse(BaseModel):
    """告警记录响应"""
    id: int
    rule_id: int
    rule_name: str
    alert_id: str
    severity: str
    status: str
    source_type: str
    source_id: str
    source_name: Optional[str] = None
    trigger_value: Optional[str] = None
    threshold_value: Optional[str] = None
    message: str
    details: Optional[str] = None
    labels: Optional[str] = None
    annotations: Optional[str] = None
    first_fired_at: datetime
    last_fired_at: datetime
    resolved_at: Optional[datetime] = None
    acknowledged_by: Optional[int] = None
    acknowledged_at: Optional[datetime] = None
    acknowledgement_comment: Optional[str] = None
    firing_count: int
    notification_sent: bool = False
    notification_count: int
    created_at: datetime
    updated_at: datetime

    @field_validator('notification_sent', mode='before')
    @classmethod
    def validate_notification_sent(cls, v: Any) -> bool:
        """验证并转换notification_sent字段"""
        return int_to_bool(v)

    class Config:
        from_attributes = True


class AlertAckRequest(BaseModel):
    """告警确认请求"""
    comment: Optional[str] = Field(None, description="确认备注")


class AlertResolveRequest(BaseModel):
    """告警解决请求"""
    resolved_by: Optional[int] = Field(None, description="解决者ID")
    comment: Optional[str] = Field(None, description="解决备注")


class NotificationRecordResponse(BaseModel):
    """通知记录响应"""
    id: int
    alert_id: str
    channel: str
    channel_config_id: Optional[int] = None
    recipient: str
    status: str
    subject: Optional[str] = None
    content: str
    template_id: Optional[str] = None
    template_vars: Optional[str] = None
    retry_count: int
    max_retries: int
    next_retry_at: Optional[datetime] = None
    error_message: Optional[str] = None
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AlertStatsResponse(BaseModel):
    """告警统计响应"""
    total_alerts: int
    firing_alerts: int
    resolved_alerts: int
    acknowledged_alerts: int
    severity_breakdown: Dict[str, int]
    recent_alerts: List[AlertRecordResponse]
