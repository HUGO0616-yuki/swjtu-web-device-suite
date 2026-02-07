"""
数据采集数据库模型
"""
import json
from sqlalchemy import Column, BigInteger, String, DateTime, Integer, Text, Numeric, Enum
from sqlalchemy.sql import func
from app.database import Base


class DeviceData(Base):
    """设备数据表"""
    __tablename__ = "device_data"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="数据ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    data_type = Column(String(50), nullable=False, comment="数据类型")
    metric_name = Column(String(100), nullable=False, comment="指标名称")
    metric_value = Column(String(500), nullable=False, comment="指标值JSON或文本")
    unit = Column(String(50), nullable=True, comment="单位")
    timestamp = Column(DateTime, nullable=False, comment="数据时间戳")
    collected_at = Column(DateTime, nullable=False, server_default=func.now(), comment="采集时间")
    is_compressed = Column(Integer, nullable=False, default=0, comment="是否压缩")
    tags = Column(Text, nullable=True, comment="标签JSON")
    meta_info = Column(Text, nullable=True, comment="元数据JSON")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    @property
    def metric_value_parsed(self):
        """解析metric_value字段"""
        if self.metric_value:
            try:
                return json.loads(self.metric_value)
            except (json.JSONDecodeError, TypeError):
                return self.metric_value
        return None

    @property
    def tags_parsed(self):
        """解析tags字段"""
        if self.tags:
            try:
                return json.loads(self.tags)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @property
    def metadata_parsed(self):
        """解析meta_info字段"""
        if self.meta_info:
            try:
                return json.loads(self.meta_info)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    def __repr__(self):
        return f"<DeviceData(id={self.id}, device_id={self.device_id}, data_type={self.data_type}, metric_name={self.metric_name})>"


class DeviceDataStats(Base):
    """设备数据统计表"""
    __tablename__ = "device_data_stats"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="统计ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    data_type = Column(String(50), nullable=False, comment="数据类型")
    metric_name = Column(String(100), nullable=False, comment="指标名称")
    time_period = Column(String(10), nullable=False, comment="时间周期")  # minute, hour, day, week, month
    period_start = Column(DateTime, nullable=False, comment="周期开始时间")
    period_end = Column(DateTime, nullable=False, comment="周期结束时间")
    avg_value = Column(Numeric(20, 6), nullable=True, comment="平均值")
    max_value = Column(Numeric(20, 6), nullable=True, comment="最大值")
    min_value = Column(Numeric(20, 6), nullable=True, comment="最小值")
    sum_value = Column(Numeric(20, 6), nullable=True, comment="总和")
    count = Column(BigInteger, nullable=False, default=0, comment="数据点数量")
    stddev = Column(Numeric(20, 6), nullable=True, comment="标准差")
    percentile_50 = Column(Numeric(20, 6), nullable=True, comment="50%分位数")
    percentile_90 = Column(Numeric(20, 6), nullable=True, comment="90%分位数")
    percentile_95 = Column(Numeric(20, 6), nullable=True, comment="95%分位数")
    percentile_99 = Column(Numeric(20, 6), nullable=True, comment="99%分位数")
    first_value = Column(String(500), nullable=True, comment="第一个值")
    last_value = Column(String(500), nullable=True, comment="最后一个值")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<DeviceDataStats(id={self.id}, device_id={self.device_id}, data_type={self.data_type}, metric_name={self.metric_name}, time_period={self.time_period})>"
