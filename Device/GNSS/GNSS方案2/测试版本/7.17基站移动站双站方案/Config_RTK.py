import os
import logging


# 采样率配置 (Hz)
SAMPLING_RATE = 10.0  # 默认1Hz，可根据需要修改
# MQTT Configuration
MQTT_CONFIG = {
    "broker": "8.137.34.245",  # MQTT broker address
    "port": 1883,          # MQTT broker port
    "keepalive": 60,       # MQTT keepalive time in seconds
    "base_qos": 2,         # QoS level for base station (exactly once)
    "rover_qos": 1,        # QoS level for rover station (at least once)
    "base_topic": "GPS/Base/RTCM",    # Topic for base station RTCM data
    "rover_topic": "GPS/Rover/NMEA",  # Topic for rover station NMEA data
    "status_topic": "GPS/Status"      # Topic for status information
}

# Base Station MQTT Authentication
BASE_MQTT_AUTH = {
    "client_id": "base_mqttx_22484370",
    "username": "Basestation",
    "password": "root123."
}

# Rover Station MQTT Authentication
ROVER_MQTT_AUTH = {
    "client_id": "rover_mqttx_22484370",
    "username": "Roverstation",
    "password": "root123."
}

# Base Station Serial Configuration
BASE_SERIAL_CONFIG = {
    "port": "/dev/ttyS4",       # Base station primary serial port
    "alternate_ports": [          # Backup serial ports
        "/dev/ttyUSB1",
        "/dev/ttyACM0",
        "/dev/ttyACM1",
        "/dev/ttyS0",
        "/dev/ttyS4",
        "/dev/ttyAMA0"            # Raspberry Pi GPIO serial
    ],
    "baudrate": 115200,   # Serial baud rate
    "timeout": 1          # Serial timeout in seconds
}

# Rover Station Serial Configuration
ROVER_SERIAL_CONFIG = {
    "port": "/dev/ttyS4",       # 主要串口设备路径
    "alternate_ports": [          # 备用串口设备路径
        "/dev/ttyUSB0",
        "/dev/ttyUSB1",
        "/dev/ttyACM0",
        "/dev/ttyACM1",
        "/dev/ttyS0",
        "/dev/ttyAMA0"            # 树莓派GPIO串口
    ],
    "baudrate": 115200,           # 固定波特率为115200
    "timeout": 1,                 # 串口超时时间(秒)
    "bytesize": 8,                # 8位数据位
    "parity": 'N',                # 无校验
    "stopbits": 1,                # 1位停止位
    "xonxoff": False,             # 禁用软件流控制
    "rtscts": False,              # 禁用硬件(RTS/CTS)流控制
    "dsrdtr": False               # 禁用硬件(DSR/DTR)流控制
}

# RTK Configuration
RTK_CONFIG = {
    "mode": "rtk",               # RTK模式: "rtk", "nrtk", "single"
    "base_position_mode": "auto", # 基站位置模式: "auto", "fixed", "average"
    "rtcm_messages": [           # RTCM消息类型
        1074,  # GPS MSM4
        1084,  # GLONASS MSM4
        1094,  # Galileo MSM4
        1124,  # BeiDou MSM4
        1006,  # 基站天线位置
        1033   # 接收机和天线描述
    ],
    "position_update_rate": 1,    # 位置更新率(Hz)
    "rtcm_update_rate": 1         # RTCM更新率(Hz)
}

# Directory Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Base Station Directories
BASE_LOG_DIR = os.path.join(BASE_DIR, "BaseStation", "log")
BASE_DATA_DIR = os.path.join(BASE_DIR, "BaseStation", "data")

# Rover Station Directories
ROVER_LOG_DIR = os.path.join(BASE_DIR, "RoverStation", "log")
ROVER_DATA_DIR = os.path.join(BASE_DIR, "RoverStation", "csv")

# Create necessary directories
os.makedirs(BASE_LOG_DIR, exist_ok=True)
os.makedirs(BASE_DATA_DIR, exist_ok=True)
os.makedirs(ROVER_LOG_DIR, exist_ok=True)
os.makedirs(ROVER_DATA_DIR, exist_ok=True)

# Logging Configuration
LOG_CONFIG = {
    "level": logging.INFO,
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S"
}