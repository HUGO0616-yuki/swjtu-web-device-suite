import os
from datetime import datetime

# 获取当前时间戳用于文件命名
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

# 获取当前目录并创建子目录
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(CURRENT_DIR, "log")
DATA_DIR = os.path.join(CURRENT_DIR, "data")

# 如果目录不存在则创建
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

# 串口配置
SERIAL_CONFIG = {
    'DEFAULT_PORT': '/dev/ttyACM1',      # 默认串口
    'DEFAULT_BAUDRATE': 9600,     # 默认波特率
    'DEFAULT_ADDRESS': 1,         # 默认设备地址
    'BYTESIZE': 8,                # 数据位
    'PARITY': 'N',                # 校验位
    'STOPBITS': 1,                # 停止位
    'TIMEOUT': 1                  # 超时时间（秒）
}

# MQTT配置
MQTT_CONFIG = {
    'BROKER': "8.137.34.245",    # MQTT服务器地址
    'PORT': 1883,                 # MQTT服务器端口
    'TOPIC': "/Send/Wind",   # MQTT主题
    'USERNAME': "Windy",# MQTT用户名
    'PASSWORD': "root123.",       # MQTT密码
    'KEEPALIVE': 1,              # 保持连接时间（秒）
    'QOS': 1                      # 服务质量等级
}

# CSV配置
CSV_CONFIG = {
    'FILENAME': os.path.join(DATA_DIR, f"wind_sensor_{TIMESTAMP}.csv"),  # CSV文件名
    'COLUMNS': [                  # CSV列名
        "Timestamp",              # 时间戳
        "Wind Speed (m/s)",       # 风速
        "Wind Direction (°)",     # 风向角度
        "Direction Name",         # 风向名称
        "Device Address"          # 设备地址
    ],
    'ENCODING': 'utf-8',          # 文件编码
    'SEPARATOR': ',',             # 分隔符
    'SAVE_INTERVAL': 1           # 保存间隔（秒）
}

# 风向配置（16方位）
WIND_DIRECTIONS = [
    "北", "北东北", "东北", "东东北",
    "东", "东东南", "东南", "南东南",
    "南", "南西南", "西南", "西西南",
    "西", "西西北", "西北", "北西北"
]

# 日志配置
LOG_CONFIG = {
    'LEVEL': 'INFO',              # 日志级别
    'FORMAT': '%(asctime)s - %(levelname)s - %(message)s',  # 日志格式
    'FILE': os.path.join(LOG_DIR, f"wind_sensor_{TIMESTAMP}.log")  # 日志文件名
}

# 数据采集配置
DATA_CONFIG = {
    'REFRESH_INTERVAL': 2,        # 数据刷新间隔（秒）
    'DATA_MULTIPLIER': 100,       # 数据转换倍率
    'DISPLAY_INTERVAL': 1,        # 显示更新间隔（秒）
    'MQTT_PUBLISH_INTERVAL': 5,   # MQTT发布间隔（秒）
    'MAX_RETRY_COUNT': 3,         # 最大重试次数
    'RETRY_DELAY': 1,             # 重试间隔（秒）
}

# 订阅端CSV配置
SUBSCRIPTION_CSV_CONFIG = {
    'FILENAME': os.path.join(DATA_DIR, f"wind_subscriber_{TIMESTAMP}.csv"),  # CSV文件名
    'COLUMNS': [                  # CSV列名
        "Timestamp",              # 时间戳
        "Wind Speed (m/s)",       # 风速
        "Wind Direction (°)",     # 风向角度
        "Direction Name",         # 风向名称
        "Device Address"          # 设备地址
    ],
    'ENCODING': 'utf-8',          # 文件编码
    'SEPARATOR': ',',             # 分隔符
    'SAVE_INTERVAL': 1           # 保存间隔（秒）
}

# 订阅端配置
SUBSCRIPTION_CONFIG = {
    'BROKER': "8.137.34.245",    # MQTT服务器地址
    'PORT': 1883,                 # MQTT服务器端口
    'TOPIC': "/Subs/Wind",   # MQTT主题
    'USERNAME': "Windy",# MQTT用户名
    'PASSWORD': "root123.",       # MQTT密码
    'BUFFER_SIZE': 10,            # 数据缓冲区大小
    'SAVE_INTERVAL': 1           # 数据保存间隔（秒）
}

# 订阅端日志配置
SUBSCRIPTION_LOG_CONFIG = {
    'LEVEL': 'INFO',              # 日志级别
    'FORMAT': '%(asctime)s [%(levelname)s] %(message)s',  # 日志格式
    'FILE': os.path.join(LOG_DIR, f"wind_subscriber_{TIMESTAMP}.log")  # 日志文件名
} 