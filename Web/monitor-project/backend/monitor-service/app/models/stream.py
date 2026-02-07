"""
数据流和日志流数据模型
Monitor-webAPI v3.0 - stdout/stderr 捕获功能
"""
from sqlalchemy import Column, String, BigInteger, Integer, Text, DateTime, TIMESTAMP, Enum, func
from sqlalchemy.dialects.mysql import BIGINT

from app.database import Base


class DataStream(Base):
    """
    数据流表（存储 stdout 业务数据）
    """
    __tablename__ = "data_streams"

    id = Column(BigInteger, primary_key=True, index=True)
    device_id = Column(String(64), nullable=False, index=True)
    device_short_id = Column(String(32), nullable=False, index=True)
    process_name = Column(String(128), nullable=False, index=True)
    stream_type = Column(String(16), nullable=False, default="stdout", index=True)
    raw_content = Column(Text, nullable=False)

    # 解析后的索引字段
    data_timestamp = Column(BigInteger, nullable=True, index=True)
    sequence = Column(BigInteger, nullable=True, index=True)
    sensor_id = Column(String(64), nullable=True, index=True)

    # 元数据
    captured_at = Column(DateTime, nullable=False, index=True)
    received_at = Column(DateTime, nullable=False, server_default=func.now())
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<DataStream(id={self.id}, device_id={self.device_id}, process_name={self.process_name})>"


class LogStream(Base):
    """
    日志流表（存储 stderr 日志信息）
    """
    __tablename__ = "log_streams"

    id = Column(BigInteger, primary_key=True, index=True)
    device_id = Column(String(64), nullable=False, index=True)
    device_short_id = Column(String(32), nullable=False, index=True)
    process_name = Column(String(128), nullable=False, index=True)
    stream_type = Column(String(16), nullable=False, default="stderr", index=True)
    raw_content = Column(Text, nullable=False)

    # 解析后的索引字段
    log_level = Column(String(16), nullable=True, index=True)  # DEBUG/INFO/WARNING/ERROR/CRITICAL/UNKNOWN
    log_message = Column(String(1024), nullable=True)
    log_timestamp = Column(BigInteger, nullable=True, index=True)

    # 元数据
    captured_at = Column(DateTime, nullable=False, index=True)
    received_at = Column(DateTime, nullable=False, server_default=func.now())
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<LogStream(id={self.id}, device_id={self.device_id}, process_name={self.process_name}, log_level={self.log_level})>"
