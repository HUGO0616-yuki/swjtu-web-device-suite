"""
设备指令数据库模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, DateTime
from sqlalchemy.sql import func
from app.database import Base


class DeviceCommand(Base):
    """设备指令表"""
    __tablename__ = "device_commands"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="指令ID")
    device_id = Column(String(36), nullable=False, index=True, comment="设备UUID")
    command_type = Column(String(50), nullable=False, comment="指令类型：start/stop/restart/config/query")
    command_params = Column(Text, nullable=True, comment="指令参数JSON")
    target_process = Column(String(100), nullable=True, comment="目标进程名称")
    status = Column(Integer, nullable=False, default=0, comment="状态：0=待发送，1=已发送，2=已接收，3=执行中，4=成功，5=失败，6=超时")
    result = Column(Text, nullable=True, comment="执行结果JSON")
    error_message = Column(Text, nullable=True, comment="错误信息")
    priority = Column(Integer, nullable=False, default=5, comment="优先级：1-10，数字越小优先级越高")
    timeout_seconds = Column(Integer, nullable=True, comment="超时时间（秒）")
    retry_count = Column(Integer, nullable=False, default=0, comment="重试次数")
    max_retries = Column(Integer, nullable=False, default=3, comment="最大重试次数")
    sent_at = Column(DateTime, nullable=True, comment="发送时间")
    received_at = Column(DateTime, nullable=True, comment="接收时间")
    completed_at = Column(DateTime, nullable=True, comment="完成时间")
    created_by = Column(BigInteger, nullable=True, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<DeviceCommand(id={self.id}, device_id={self.device_id}, command_type={self.command_type}, status={self.status})>"
