"""
设备数据库模型
"""
from sqlalchemy import Column, BigInteger, String, DateTime, Integer, Text, Numeric
from sqlalchemy.sql import func
from app.database import Base


class Device(Base):
    """设备表"""
    __tablename__ = "devices"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="设备ID")
    device_id = Column(String(36), nullable=False, unique=True, comment="设备UUID")
    short_id = Column(String(10), nullable=False, unique=True, comment="设备短标识")
    name = Column(String(100), nullable=False, comment="设备名称")
    description = Column(String(255), nullable=True, comment="设备描述")
    type = Column(String(50), nullable=True, comment="设备类型")
    model = Column(String(50), nullable=True, comment="设备型号")
    manufacturer = Column(String(100), nullable=True, comment="制造商")
    status = Column(Integer, nullable=False, default=0, comment="状态：0=离线，1=在线，2=维护中")
    last_heartbeat_at = Column(DateTime, nullable=True, comment="最后心跳时间")
    last_online_at = Column(DateTime, nullable=True, comment="最后在线时间")
    version = Column(String(20), nullable=True, comment="Monitor版本")
    ip_address = Column(String(45), nullable=True, comment="IP地址")
    mac_address = Column(String(20), nullable=True, comment="MAC地址")
    os_info = Column(String(100), nullable=True, comment="操作系统信息")
    cpu_count = Column(Integer, nullable=True, comment="CPU核心数")
    memory_gb = Column(Numeric(5, 2), nullable=True, comment="内存大小GB")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at = Column(DateTime, nullable=True, comment="删除时间")

    def __repr__(self):
        return f"<Device(id={self.id}, device_id={self.device_id}, name={self.name})>"


class DeviceConfig(Base):
    """设备配置表"""
    __tablename__ = "device_configs"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="配置ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    config_name = Column(String(100), nullable=False, comment="配置名称")
    config_value = Column(Text, nullable=False, comment="配置值JSON")
    config_type = Column(String(50), nullable=True, comment="配置类型")
    is_active = Column(Integer, nullable=False, default=1, comment="是否激活")
    applied_at = Column(DateTime, nullable=True, comment="应用时间")
    created_by = Column(BigInteger, nullable=True, comment="创建人ID")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<DeviceConfig(id={self.id}, device_id={self.device_id}, config_name={self.config_name})>"


class DeviceLocation(Base):
    """设备位置表"""
    __tablename__ = "device_locations"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="位置ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    location_name = Column(String(100), nullable=False, comment="位置名称")
    address = Column(String(255), nullable=True, comment="详细地址")
    latitude = Column(Numeric(10, 7), nullable=False, comment="纬度")
    longitude = Column(Numeric(11, 7), nullable=False, comment="经度")
    altitude = Column(Numeric(8, 2), nullable=True, comment="海拔米")
    timezone = Column(String(50), nullable=True, comment="时区")
    is_default = Column(Integer, nullable=False, default=0, comment="是否默认位置")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<DeviceLocation(id={self.id}, device_id={self.device_id}, location_name={self.location_name})>"


class DeviceState(Base):
    """设备状态表"""
    __tablename__ = "device_states"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="状态ID")
    device_id = Column(String(36), nullable=False, comment="设备UUID")
    cpu_percent = Column(Numeric(5, 2), nullable=True, comment="CPU使用率%")
    memory_used_gb = Column(Numeric(10, 2), nullable=True, comment="已用内存GB")
    memory_percent = Column(Numeric(5, 2), nullable=True, comment="内存使用率%")
    disk_used_gb = Column(Numeric(10, 2), nullable=True, comment="已用磁盘GB")
    disk_percent = Column(Numeric(5, 2), nullable=True, comment="磁盘使用率%")
    network_status = Column(Integer, nullable=True, comment="网络状态")
    uptime_seconds = Column(BigInteger, nullable=True, comment="运行时长秒")
    load_average_1min = Column(Numeric(5, 2), nullable=True, comment="1分钟平均负载")
    load_average_5min = Column(Numeric(5, 2), nullable=True, comment="5分钟平均负载")
    load_average_15min = Column(Numeric(5, 2), nullable=True, comment="15分钟平均负载")
    collected_at = Column(DateTime, nullable=False, comment="采集时间")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<DeviceState(id={self.id}, device_id={self.device_id}, collected_at={self.collected_at})>"
