import os
import serial
import datetime

# 采样频率设置 (Hz)
SAMPLING_RATE = 10.0  # 默认1Hz，可根据需要修改

# MQTT Configuration
MQTT_CONFIG = {
    "broker": "8.137.34.245",
    "port": 1883,
    "topic": "rtk/gnss/1",
    "username": "Basestation",
    "password": "root123.",
    "client_id": "ntrip_mqttx_22484372",
    "keepalive": 60,
    "qos": 1
}

# NTRIP Configuration
NTRIP_CONFIG = {
    "ip": "120.253.239.161",
    "port": 8002,
    "mountpoint": "RTCM33_GRCEJ",
    "username": "cwhe154",
    "password": "h8s2apeu"
}

# Serial Configuration
SERIAL_CONFIG = {
    "port": "/dev/ttyUSB0",
    "baudrate": 115200,
    "timeout": 1.0 / (SAMPLING_RATE * 2)  # 动态调整timeout，确保能够满足采样率的需求
}

# File Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NTRIP_DIR = os.path.join(BASE_DIR, "Ntrip")
LOG_DIR = os.path.join(NTRIP_DIR, "log")
DATA_DIR = os.path.join(BASE_DIR, "data")

# 获取当前日期用于日志子目录
TODAY = datetime.datetime.now().strftime("%Y%m%d")
LOG_DATE_DIR = os.path.join(LOG_DIR, TODAY)

# Create necessary directories
os.makedirs(NTRIP_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(LOG_DATE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

# Logging Configuration
LOG_CONFIG = {
    "filename": os.path.join(LOG_DATE_DIR, "GNSS_Client.log"),  # 更新日志文件路径
    "format": "%(asctime)s [%(levelname)s] %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
    "level": "INFO"
}

# CSV Configuration
CSV_CONFIG = {
    "fieldnames": ["timestamp", "status", "latitude", "longitude"],
    "filename_prefix": "gnss_data_"
}