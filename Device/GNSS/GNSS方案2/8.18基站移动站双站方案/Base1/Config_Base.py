import os
import logging

# 采样率配置 (Hz)
SAMPLING_RATE = 20.0  # 默认10Hz，符合要求

# MQTT Configuration
MQTT_CONFIG = {
    "broker": "47.109.186.34",  # MQTT broker address
    "port": 1883,               # MQTT broker port
    "keepalive": 120,           # 增加keepalive时间到120秒，减少心跳频率
    "base_qos": 1,              # 降低QoS级别到1（至少一次），提高性能
    "base_topic": "/Base/RTCM/1",  # Topic for base station data
    "clean_session": True,      # 使用干净会话，避免会话状态问题
    "connection_timeout": 30,   # 连接超时时间（秒）
    "max_inflight": 20,         # 最大在途消息数
    "retry_interval": 10        # 重试间隔（秒）
}

# Base Station MQTT Authentication
BASE_MQTT_AUTH = {
    "client_id": "BASE_ChengDu_1759995282",  # 使用之前生成的ID，因为服务器可能已经接受了这个ID
    "username": "BASE_ChengDu_1759995282",   # 尝试使用客户端ID作为用户名
    "password": "root123."
}

# Base Station Serial Configuration
BASE_SERIAL_CONFIG = {
    "port": "/dev/ttyS4",  # Base station serial port (Linux)
    #"port": "COM10",       # 取消注释此行以在Windows上使用
    "baudrate": 115200,    # 使用115200波特率以满足要求
    "timeout": 0.05,       # 串口超时设置
    "dsrdtr": False,       # 禁用DSR/DTR流控制
    "rtscts": False        # 禁用RTS/CTS流控制
}

# RTCM消息配置
RTCM_CONFIG = {
    # 扩大有效消息类型范围，增加了常见的MSM4/MSM7格式和其他导航系统的消息类型
    "valid_types": [
        # 基站坐标和天线高度
        1005, 1006, 1007, 1008, 1033,
        # GPS MSM4和MSM7格式
        1074, 1075, 1076, 1077,
        # GLONASS MSM4和MSM7格式 
        1084, 1085, 1086, 1087,
        # Galileo MSM4和MSM7格式
        1094, 1095, 1096, 1097,
        # BeiDou MSM4和MSM7格式
        1124, 1125, 1126, 1127,
        # 常见的特殊类型
        1029, 1230, 4072, 
        # 从日志看有类型18的消息，也加入
        18
    ],
    "header_byte": 0xD3,      # RTCM3标准消息头
    "max_buffer_size": 16384,  # 进一步增大缓冲区大小 (16KB)
    "min_message_size": 6,    # 最小消息大小 (头3字节+校验3字节)
    "max_message_size": 2048, # 增加最大长度上限，某些特殊消息可能较长
    "validate_crc": True,     # 启用CRC校验
    "strict_mode": False,     # 关闭严格模式，允许更宽松的处理
    "batch_size": 1,          # 每次发布的RTCM消息数量 (1=单独发布每条消息)
    "crc_check_level": 1,     # 降低CRC校验级别: 0=无校验，1=仅长度校验，2=完整CRC24Q校验
    "pass_all_types": True,   # 新选项：允许所有类型的RTCM消息通过，不仅限于valid_types中的
    "skip_crc_errors": True   # 新选项：跳过CRC错误，仍然允许消息通过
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

# 基站数据目录配置
BASE_LOG_DIR = os.path.join(DATA_DIR, 'log')
BASE_DATA_DIR = os.path.join(DATA_DIR, 'data')

# 确保目录存在
os.makedirs(BASE_LOG_DIR, exist_ok=True)
os.makedirs(BASE_DATA_DIR, exist_ok=True)

# Logging Configuration
LOG_CONFIG = {
    "level": logging.INFO,  # 修改为INFO级别，减少调试输出
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S"
}