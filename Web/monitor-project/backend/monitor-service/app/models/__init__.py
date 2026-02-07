"""
数据模型包初始化
"""
from app.models.user import User
from app.models.device import Device
from app.models.process import ProcessConfig, ProcessState, ProcessEvent
from app.models.data import DeviceData, DeviceDataStats
from app.models.alert import AlertRule, AlertRecord, AlertDedup, NotificationRecord
from app.models.command import DeviceCommand
from app.models.operation_log import OperationLog

# v3.0 新增：数据流和日志流模型
from app.models.stream import DataStream, LogStream

__all__ = [
    "User",
    "Device",
    "ProcessConfig",
    "ProcessState",
    "ProcessEvent",
    "DeviceData",
    "DeviceDataStats",
    "AlertRule",
    "AlertRecord",
    "AlertDedup",
    "NotificationRecord",
    "DeviceCommand",
    "OperationLog",
    "DataStream",
    "LogStream",
]
