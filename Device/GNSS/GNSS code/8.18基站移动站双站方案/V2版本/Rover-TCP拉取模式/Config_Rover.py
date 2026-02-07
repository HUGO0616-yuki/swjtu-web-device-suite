import os
import serial
import datetime

# 采样频率设置 (Hz)
SAMPLING_RATE = 20.0  # 默认10Hz，可根据需要修改

# MQTT Configuration
MQTT_CONFIG = {
    "broker": "47.109.186.34",
    "port": 1883,
    "topic": "/Rover/RTCM/1",  # 移动站发布主题
    "username": "Rover_CD",
    "password": "root123.",
    "client_id": "Rover_ChengDu",
    "keepalive": 60,
    "qos": 1,
    "base_station_topic": "/Base/RTCM/1"  # 基站RTCM数据主题
}

# Serial Configuration
SERIAL_CONFIG = {
    "port": "/dev/ttyS4",  # 请根据实际的串口设备路径调整
    "baudrate": 460800,  # 提高到460800波特率以支持高频数据传输(20Hz)
    "timeout": 0.01,     # 固定超时时间为10ms，更稳定
    "dsrdtr": False,     # 禁用DSR/DTR流控制
    "rtscts": False      # 禁用RTS/CTS流控制
    # 移除不支持的参数: inter_byte_timeout, rx_buffer_size, tx_buffer_size
}

# File Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROVER_DIR = os.path.join(BASE_DIR, "Rover")
LOG_DIR = os.path.join(ROVER_DIR, "log")
DATA_DIR = os.path.join(BASE_DIR, "data")

# 获取当前日期用于日志子目录
TODAY = datetime.datetime.now().strftime("%Y%m%d")
LOG_DATE_DIR = os.path.join(LOG_DIR, TODAY)

# Create necessary directories
os.makedirs(ROVER_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(LOG_DATE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

# Logging Configuration
LOG_CONFIG = {
    "filename": os.path.join(LOG_DATE_DIR, "GNSS_Rover.log"),
    "format": "%(asctime)s [%(levelname)s] %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
    "level": "DEBUG"   # 临时使用DEBUG级别以便调试RTCM数据处理
}

# CSV Configuration
CSV_CONFIG = {
    "fieldnames": ["timestamp", "status", "latitude", "longitude"],
    "filename_prefix": "rover_data_"
}