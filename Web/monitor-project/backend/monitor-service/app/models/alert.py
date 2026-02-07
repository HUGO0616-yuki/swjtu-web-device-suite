"""
告警系统数据库模型
"""
import json
from sqlalchemy import Column, BigInteger, String, DateTime, Integer, Text, Enum
from sqlalchemy.sql import func
from app.database import Base


class AlertRule(Base):
    """告警规则表"""
    __tablename__ = "alert_rules"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="规则ID")
    name = Column(String(200), nullable=False, comment="规则名称")
    description = Column(Text, nullable=True, comment="规则描述")
    rule_type = Column(String(20), nullable=False, default="threshold", comment="规则类型")
    source_type = Column(String(50), nullable=False, comment="来源类型")
    source_filter = Column(Text, nullable=True, comment="来源筛选条件JSON")
    condition_type = Column(String(50), nullable=False, comment="条件类型")
    threshold_value = Column(String(200), nullable=True, comment="阈值")
    threshold_range = Column(String(500), nullable=True, comment="阈值范围JSON")
    time_window = Column(Integer, nullable=True, comment="时间窗口(秒)")
    aggregation = Column(String(50), nullable=True, comment="聚合方式")
    severity = Column(String(20), nullable=False, default="warning", comment="严重程度")
    enabled = Column(Integer, nullable=False, default=1, comment="是否启用")
    silence_duration = Column(Integer, nullable=True, comment="静默时长(秒)")
    max_notifications_per_hour = Column(Integer, nullable=True, comment="每小时最大通知次数")
    notification_channels = Column(Text, nullable=True, comment="通知渠道JSON")
    expression = Column(Text, nullable=True, comment="自定义表达式")
    created_by = Column(BigInteger, nullable=True, comment="创建者ID")
    updated_by = Column(BigInteger, nullable=True, comment="更新者ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at = Column(DateTime, nullable=True, comment="删除时间")

    @property
    def source_filter_dict(self):
        """解析source_filter字段"""
        if self.source_filter:
            try:
                return json.loads(self.source_filter)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @property
    def threshold_range_dict(self):
        """解析threshold_range字段"""
        if self.threshold_range:
            try:
                return json.loads(self.threshold_range)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @property
    def notification_channels_list(self):
        """解析notification_channels字段"""
        if self.notification_channels:
            try:
                return json.loads(self.notification_channels)
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    @property
    def enabled_bool(self):
        """将整数转换为布尔值"""
        return bool(self.enabled)

    def __repr__(self):
        return f"<AlertRule(id={self.id}, name={self.name}, severity={self.severity}, enabled={self.enabled})>"


class AlertRecord(Base):
    """告警记录表"""
    __tablename__ = "alert_records"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="告警ID")
    rule_id = Column(BigInteger, nullable=False, comment="规则ID")
    rule_name = Column(String(200), nullable=False, comment="规则名称")
    alert_id = Column(String(100), nullable=False, comment="告警唯一标识")
    severity = Column(String(20), nullable=False, comment="严重程度")
    status = Column(String(20), nullable=False, default="pending", comment="告警状态")
    source_type = Column(String(50), nullable=False, comment="来源类型")
    source_id = Column(String(200), nullable=False, comment="来源ID")
    source_name = Column(String(200), nullable=True, comment="来源名称")
    trigger_value = Column(String(500), nullable=True, comment="触发值")
    threshold_value = Column(String(200), nullable=True, comment="阈值")
    message = Column(Text, nullable=False, comment="告警消息")
    details = Column(Text, nullable=True, comment="详细信息JSON")
    labels = Column(Text, nullable=True, comment="标签JSON")
    annotations = Column(Text, nullable=True, comment="注解JSON")
    first_fired_at = Column(DateTime, nullable=False, comment="首次触发时间")
    last_fired_at = Column(DateTime, nullable=False, comment="最后触发时间")
    resolved_at = Column(DateTime, nullable=True, comment="解决时间")
    acknowledged_by = Column(BigInteger, nullable=True, comment="确认人ID")
    acknowledged_at = Column(DateTime, nullable=True, comment="确认时间")
    acknowledgement_comment = Column(Text, nullable=True, comment="确认备注")
    firing_count = Column(Integer, nullable=False, default=1, comment="触发次数")
    notification_sent = Column(Integer, nullable=False, default=0, comment="是否已发送通知")
    notification_count = Column(Integer, nullable=False, default=0, comment="通知发送次数")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    @property
    def details_dict(self):
        """解析details字段"""
        if self.details:
            try:
                return json.loads(self.details)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @property
    def labels_dict(self):
        """解析labels字段"""
        if self.labels:
            try:
                return json.loads(self.labels)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @property
    def annotations_dict(self):
        """解析annotations字段"""
        if self.annotations:
            try:
                return json.loads(self.annotations)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    def __repr__(self):
        return f"<AlertRecord(id={self.id}, alert_id={self.alert_id}, severity={self.severity}, status={self.status})>"


class AlertDedup(Base):
    """告警去重表"""
    __tablename__ = "alert_dedup"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="去重ID")
    dedup_key = Column(String(500), nullable=False, comment="去重键")
    rule_id = Column(BigInteger, nullable=False, comment="规则ID")
    alert_id = Column(String(100), nullable=False, comment="告警ID")
    fingerprint = Column(String(64), nullable=False, comment="告警指纹(SHA256)")
    last_seen_at = Column(DateTime, nullable=False, comment="最后出现时间")
    first_seen_at = Column(DateTime, nullable=False, server_default=func.now(), comment="首次出现时间")
    count = Column(BigInteger, nullable=False, default=1, comment="出现次数")
    expires_at = Column(DateTime, nullable=True, comment="过期时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<AlertDedup(id={self.id}, fingerprint={self.fingerprint}, count={self.count})>"


class NotificationRecord(Base):
    """通知记录表"""
    __tablename__ = "notification_records"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="通知ID")
    alert_id = Column(String(100), nullable=False, comment="告警ID")
    channel = Column(String(50), nullable=False, comment="通知渠道")
    channel_config_id = Column(BigInteger, nullable=True, comment="渠道配置ID")
    recipient = Column(String(500), nullable=False, comment="接收人")
    status = Column(String(20), nullable=False, default="pending", comment="发送状态")
    subject = Column(String(500), nullable=True, comment="通知主题")
    content = Column(Text, nullable=False, comment="通知内容")
    template_id = Column(String(100), nullable=True, comment="模板ID")
    template_vars = Column(Text, nullable=True, comment="模板变量JSON")
    retry_count = Column(Integer, nullable=False, default=0, comment="重试次数")
    max_retries = Column(Integer, nullable=False, default=3, comment="最大重试次数")
    next_retry_at = Column(DateTime, nullable=True, comment="下次重试时间")
    error_message = Column(Text, nullable=True, comment="错误信息")
    sent_at = Column(DateTime, nullable=True, comment="发送时间")
    delivered_at = Column(DateTime, nullable=True, comment="送达时间")
    read_at = Column(DateTime, nullable=True, comment="已读时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    @property
    def template_vars_dict(self):
        """解析template_vars字段"""
        if self.template_vars:
            try:
                return json.loads(self.template_vars)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    def __repr__(self):
        return f"<NotificationRecord(id={self.id}, alert_id={self.alert_id}, channel={self.channel}, status={self.status})>"
