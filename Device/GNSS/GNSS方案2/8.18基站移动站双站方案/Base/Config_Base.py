import os
import logging


# 采样率配置 (Hz)
SAMPLING_RATE = 10.0  # 默认10Hz，可根据需要修改

# MQTT Configuration
MQTT_CONFIG = {
    "broker": "47.109.186.34",  # MQTT broker address
    "port": 1883,              # MQTT broker port
    "keepalive": 60,           # MQTT keepalive time in seconds
    "base_qos": 2,             # QoS level for base station (exactly once)
    "base_topic": "/Base/RTCM/1",  # Topic for base station data
}

# Base Station MQTT Authentication
BASE_MQTT_AUTH = {
    "client_id": "BASE_ChengDu",
    "username": "Base_CD",
    "password": "root123."
}

# Base Station Serial Configuration
BASE_SERIAL_CONFIG = {
    #"port": "/dev/ttyS4",  # Base station serial port (Linux)
    "port": "COM10",      # 取消注释此行以在Windows上使用
    "baudrate": 115200,    # 提高到460800以支持高频数据传输
    "timeout": 0.05,       # 串口超时设置
    "dsrdtr": False,       # 禁用DSR/DTR流控制
    "rtscts": False        # 禁用RTS/CTS流控制
    # 不要使用可能不被支持的参数: inter_byte_timeout, rx_buffer_size, tx_buffer_size
}

# 基础目录配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 根据操作系统确定数据目录
import platform
if platform.system() == 'Windows':
    DATA_DIR = BASE_DIR  # 使用项目根目录
else:
    # Linux下使用当前目录
    DATA_DIR = os.path.dirname(os.path.abspath(__file__))

# 基站数据目录配置 - 与file_manager.py保持一致
BASE_LOG_DIR = os.path.join(DATA_DIR, 'BaseStation', 'log')
BASE_DATA_DIR = os.path.join(DATA_DIR, 'data')

# 确保目录存在
os.makedirs(BASE_LOG_DIR, exist_ok=True)
os.makedirs(BASE_DATA_DIR, exist_ok=True)

# Logging Configuration
LOG_CONFIG = {
    "level": logging.DEBUG,  # 使用DEBUG级别获取更多详细信息
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S"
} 