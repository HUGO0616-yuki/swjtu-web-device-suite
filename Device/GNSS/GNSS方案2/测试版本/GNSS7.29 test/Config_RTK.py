import os
import logging


# 采样率配置 (Hz)  # 默认1Hz，可根据需要修改
# MQTT Configuration
MQTT_CONFIG = {
    "broker": "8.137.34.245",  # MQTT broker address
    "port": 1883,          # MQTT broker port
    "keepalive": 60,       # MQTT keepalive time in seconds
    "base_qos": 2,         # QoS level for base station (exactly once)
    "rover_qos": 1,        # QoS level for rover station (at least once)
    "base_topic": "GPS/Base/RTCM",    # Topic for base station data
    "rover_topic": "GPS/Rover/1"   # Topic for rover station data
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
    "port": "/dev/ttyUSB0",       # Base station serial port
    "baudrate": 115200,   # Serial baud rate
    "timeout": 1          # Serial timeout in seconds
}

# Rover Station Serial Configuration
ROVER_SERIAL_CONFIG = {
    "port": "/dev/ttyUSB0",       # Rover station serial port
    "baudrate": 115200,   # Serial baud rate
    "timeout": 1          # Serial timeout in seconds
}

# Directory Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Base Station Directories
BASE_LOG_DIR = os.path.join(BASE_DIR, "BaseStation", "log")
# BASE_DATA_DIR = os.path.join(BASE_DIR, "BaseStation", "data")

# Rover Station Directories
ROVER_LOG_DIR = os.path.join(BASE_DIR, "RoverStation", "log")
ROVER_DATA_DIR = os.path.join(BASE_DIR, "RoverStation", "csv")

# Create necessary directories
os.makedirs(BASE_LOG_DIR, exist_ok=True)
# os.makedirs(BASE_DATA_DIR, exist_ok=True)
os.makedirs(ROVER_LOG_DIR, exist_ok=True)
os.makedirs(ROVER_DATA_DIR, exist_ok=True)

# Logging Configuration
LOG_CONFIG = {
    "level": logging.INFO,
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S"
}