"""
进程监控数据库模型
"""
import json
from sqlalchemy import Column, BigInteger, String, DateTime, Integer, Text, Numeric
from sqlalchemy.sql import func
from app.database import Base


class ProcessConfig(Base):
    """进程配置表"""
    __tablename__ = "process_configs"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="配置ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    process_name = Column(String(100), nullable=False, comment="进程名称")
    exe_path = Column(String(500), nullable=False, comment="可执行文件路径")
    arguments = Column(Text, nullable=True, comment="命令行参数JSON")
    working_directory = Column(String(500), nullable=True, comment="工作目录")
    auto_restart = Column(Integer, nullable=False, default=1, comment="是否自动重启")
    collect_data = Column(Integer, nullable=False, default=1, comment="是否采集数据")
    collect_logs = Column(Integer, nullable=False, default=1, comment="是否采集日志")
    restart_delay_seconds = Column(Integer, nullable=True, comment="重启延迟秒")
    max_restart_count = Column(Integer, nullable=True, comment="最大重启次数")
    priority = Column(Integer, nullable=True, comment="优先级1-10")
    description = Column(String(255), nullable=True, comment="进程描述")
    is_active = Column(Integer, nullable=False, default=1, comment="是否激活")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    @property
    def auto_restart_bool(self):
        """将整数转换为布尔值"""
        return bool(self.auto_restart)

    @property
    def collect_data_bool(self):
        """将整数转换为布尔值"""
        return bool(self.collect_data)

    @property
    def collect_logs_bool(self):
        """将整数转换为布尔值"""
        return bool(self.collect_logs)

    @property
    def is_active_bool(self):
        """将整数转换为布尔值"""
        return bool(self.is_active)

    def __repr__(self):
        return f"<ProcessConfig(id={self.id}, device_id={self.device_id}, process_name={self.process_name})>"


class ProcessState(Base):
    """进程状态表"""
    __tablename__ = "process_states"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="状态ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    process_name = Column(String(100), nullable=False, comment="进程名称")
    pid = Column(Integer, nullable=True, comment="进程ID")
    is_running = Column(Integer, nullable=False, default=0, comment="是否运行")
    exit_code = Column(Integer, nullable=True, comment="退出码")
    uptime_seconds = Column(BigInteger, nullable=True, comment="运行时长秒")
    restart_count = Column(Integer, nullable=False, default=0, comment="重启次数")
    memory_kb = Column(BigInteger, nullable=True, comment="内存使用KB")
    cpu_percent = Column(Numeric(5, 2), nullable=True, comment="CPU使用率")
    port_listeners = Column(Text, nullable=True, comment="监听端口JSON")
    last_start_at = Column(DateTime, nullable=True, comment="最后启动时间")
    last_exit_at = Column(DateTime, nullable=True, comment="最后退出时间")
    collected_at = Column(DateTime, nullable=False, comment="采集时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    @property
    def port_listeners_list(self):
        """将字符串格式的port_listeners转换为列表"""
        if self.port_listeners:
            try:
                return json.loads(self.port_listeners)
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    def __repr__(self):
        return f"<ProcessState(id={self.id}, device_id={self.device_id}, process_name={self.process_name}, is_running={self.is_running})>"


class ProcessEvent(Base):
    """进程事件表"""
    __tablename__ = "process_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="事件ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    process_name = Column(String(100), nullable=False, comment="进程名称")
    event_type = Column(String(50), nullable=False, comment="事件类型")
    event_data = Column(Text, nullable=True, comment="事件详情JSON")
    exit_code = Column(Integer, nullable=True, comment="退出码")
    pid = Column(Integer, nullable=True, comment="进程ID")
    event_at = Column(DateTime, nullable=False, comment="事件发生时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<ProcessEvent(id={self.id}, device_id={self.device_id}, process_name={self.process_name}, event_type={self.event_type})>"
