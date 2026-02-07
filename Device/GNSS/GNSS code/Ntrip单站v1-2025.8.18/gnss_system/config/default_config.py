"""
默认配置 - 系统默认配置值
"""

# MQTT配置
MQTT_CONFIG = {
    "broker": "8.137.34.245",
    "port": 1883,
    "topic": "GPS/Ntrip/1",
    "username": "Ntrip1",
    "password": "root123.",
    "client_id": "ntrip1_mqttx_1",
    "keepalive": 60,
    "qos": 1
}

# NTRIP配置
NTRIP_CONFIG = {
    "ip": "120.253.239.161",
    "port": 8002,
    "mountpoint": "RTCM33_GRCE",
    "username": "cwhe1087",
    "password": "ac902186"
}

# 串口配置
SERIAL_CONFIG = {
    "port": "/dev/ttyS4",
    "baudrate": 115200,
    "timeout": 0.05,  # 50ms
    "dsrdtr": False,  # 禁用DTR/DSR流控制
    "rtscts": False   # 禁用RTS/CTS流控制
}

# 采样率
SAMPLING_RATE = 10.0  # 10Hz

# 监控配置
MONITORING_CONFIG = {
    "check_interval": 60,  # 检查间隔（秒）
    "satellite_threshold": 0.7,  # 卫星数量阈值（低于最大值的70%触发警告）
    "max_reconnect_attempts": 5,  # 最大重连尝试次数
    "health_check_interval": 300,  # 健康检查间隔（秒）
    "resource_check_interval": 300  # 资源检查间隔（秒）
}

# 恢复策略配置
RECOVERY_CONFIG = {
    "auto_restart": True,  # 是否自动重启
    "max_component_attempts": 3,  # 组件恢复最大尝试次数
    "reconnect_delay": 5,  # 初始重连延迟（秒）
    "max_reconnect_delay": 300,  # 最大重连延迟（秒）
    "reset_interval": 3600 * 8  # RTK设备重置间隔（8小时）
}

# 文件路径配置
FILE_PATHS_CONFIG = {
    "base_dir": ".",  # 相对于程序运行目录
    "log_dir": "logs",
    "data_dir": "data",
    "config_dir": "config"
}

# 日志配置
LOG_CONFIG = {
    "level": "INFO",
    "max_size": 10 * 1024 * 1024,  # 10MB
    "backup_count": 5,
    "date_format": "%Y-%m-%d %H:%M:%S"
}

# CSV配置
CSV_CONFIG = {
    "fieldnames": ["timestamp", "latitude", "longitude", "altitude", "fix_quality", "num_sat"],
    "filename_prefix": "gnss_data_"
}

# 缓冲区配置
BUFFER_CONFIG = {
    "max_buffer_size": 1000,  # 每个数据源的最大缓冲区大小
    "flush_interval": 5,      # 刷新间隔（秒）
    "batch_size": 100,        # 批处理大小
    "queue_size": 5000        # 队列大小
}

# 汇总所有配置
DEFAULT_CONFIG = {
    "mqtt": MQTT_CONFIG,
    "ntrip": NTRIP_CONFIG,
    "serial": SERIAL_CONFIG,
    "sampling_rate": SAMPLING_RATE,
    "monitoring": MONITORING_CONFIG,
    "recovery": RECOVERY_CONFIG,
    "file_paths": FILE_PATHS_CONFIG,
    "log": LOG_CONFIG,
    "csv": CSV_CONFIG,
    "buffer": BUFFER_CONFIG
}
