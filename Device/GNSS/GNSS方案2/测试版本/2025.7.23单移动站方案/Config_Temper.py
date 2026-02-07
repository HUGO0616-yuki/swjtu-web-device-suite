import os
from datetime import datetime

# 获取当前时间戳用于文件命名
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

# 获取当前目录并创建子目录
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

# 新的目录结构
TEMPER_DIR = os.path.join(CURRENT_DIR, "Temperature")
LOG_DIR = os.path.join(TEMPER_DIR, "log")
CSV_DIR = os.path.join(TEMPER_DIR, "csv")
ZIP_DIR = os.path.join(TEMPER_DIR, "zip")

# 如果目录不存在则创建
os.makedirs(TEMPER_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(CSV_DIR, exist_ok=True)
os.makedirs(ZIP_DIR, exist_ok=True)

# 获取当前日期用于日志子目录
TODAY = datetime.now().strftime("%Y%m%d")
LOG_DATE_DIR = os.path.join(LOG_DIR, TODAY)
CSV_DATE_DIR = os.path.join(CSV_DIR, TODAY)
ZIP_LOG_DIR = os.path.join(ZIP_DIR, "log")
ZIP_CSV_DIR = os.path.join(ZIP_DIR, "csv")
ZIP_LOG_DATE_DIR = os.path.join(ZIP_LOG_DIR, TODAY)
ZIP_CSV_DATE_DIR = os.path.join(ZIP_CSV_DIR, TODAY)

# 创建日期子目录
os.makedirs(LOG_DATE_DIR, exist_ok=True)
os.makedirs(CSV_DATE_DIR, exist_ok=True)
os.makedirs(ZIP_LOG_DIR, exist_ok=True)
os.makedirs(ZIP_CSV_DIR, exist_ok=True)
os.makedirs(ZIP_LOG_DATE_DIR, exist_ok=True)
os.makedirs(ZIP_CSV_DATE_DIR, exist_ok=True)

# 串口配置
SERIAL_CONFIG = {
    'DEFAULT_PORT': '/dev/ttyACM1',       # 默认串口
    'DEFAULT_BAUDRATE': 9600,     # 默认波特率，根据传感器手册可能为4800、9600等
    'DEFAULT_ADDRESS': 1,         # 默认设备地址，根据传感器拨码开关设置
    'BYTESIZE': 8,                # 数据位
    'PARITY': 'N',                # 校验位 N-无校验
    'STOPBITS': 1,                # 停止位
    'TIMEOUT': 1                  # 超时时间（秒）
}

# MQTT配置
MQTT_CONFIG = {
    'BROKER': "8.137.34.245",    # MQTT服务器地址
    'PORT': 1883,                 # MQTT服务器端口
    'TOPIC': "/Send/Temperature", # MQTT主题
    'USERNAME': "Temper1", # MQTT用户名
    'PASSWORD': "root123.",       # MQTT密码
    'KEEPALIVE': 60,              # 保持连接时间（秒）
    'QOS': 1                      # 服务质量等级
}

# CSV配置
CSV_CONFIG = {
    'FILENAME': os.path.join(CSV_DATE_DIR, f"temp_sensor_{TIMESTAMP}.csv"),  # CSV文件名
    'COLUMNS': [                  # CSV列名
        "Timestamp",              # 时间戳
        "Temperature (°C)",       # 温度
        "Humidity (%)",           # 湿度
        "Device Address"          # 设备地址
    ],
    'fieldnames': [              # 用于DictWriter的字段名
        "timestamp",             # 时间戳
        "temperature",           # 温度
        "humidity",             # 湿度
        "device_address"        # 设备地址
    ],
    'ENCODING': 'utf-8',          # 文件编码
    'SEPARATOR': ',',             # 分隔符
    'SAVE_INTERVAL': 1            # 保存间隔（秒）
}

# 温度阈值配置
TEMPERATURE_THRESHOLDS = {
    'LOW': 15.0,                  # 低温阈值
    'HIGH': 30.0,                 # 高温阈值
    'CRITICAL': 40.0              # 临界高温阈值
}

# 日志配置
LOG_CONFIG = {
    'LEVEL': 'INFO',              # 日志级别
    'FORMAT': '%(asctime)s - %(levelname)s - %(message)s',  # 日志格式
    'FILE': os.path.join(LOG_DATE_DIR, f"temp_sensor_{TIMESTAMP}.log")  # 日志文件名
}

# 数据采集配置
DATA_CONFIG = {
    'REFRESH_INTERVAL': 2,        # 数据刷新间隔（秒）
    'DISPLAY_INTERVAL': 1,        # 显示更新间隔（秒）
    'MQTT_PUBLISH_INTERVAL': 5,   # MQTT发布间隔（秒）
    'MAX_RETRY_COUNT': 3,         # 最大重试次数
    'RETRY_DELAY': 1,             # 重试间隔（秒）
}

# 订阅端CSV配置
SUBSCRIPTION_CSV_CONFIG = {
    'FILENAME': os.path.join(CSV_DATE_DIR, f"temp_subscriber_{TIMESTAMP}.csv"),  # CSV文件名
    'COLUMNS': [                  # CSV列名
        "Timestamp",              # 时间戳
        "Temperature (°C)",       # 温度
        "Humidity (%)",           # 湿度
        "Device Address"          # 设备地址
    ],
    'ENCODING': 'utf-8',          # 文件编码
    'SEPARATOR': ',',             # 分隔符
    'SAVE_INTERVAL': 1            # 保存间隔（秒）
}

# 订阅端配置
SUBSCRIPTION_CONFIG = {
    'BROKER': "8.137.34.245",    # MQTT服务器地址
    'PORT': 1883,                 # MQTT服务器端口
    'TOPIC': "/Send/Temperature", # MQTT主题（与发布端相同）
    'USERNAME': "Temperature",    # MQTT用户名
    'PASSWORD': "root123.",       # MQTT密码
    'BUFFER_SIZE': 10,            # 数据缓冲区大小
    'SAVE_INTERVAL': 1            # 数据保存间隔（秒）
}

# 订阅端日志配置
SUBSCRIPTION_LOG_CONFIG = {
    'LEVEL': 'INFO',              # 日志级别
    'FORMAT': '%(asctime)s [%(levelname)s] %(message)s',  # 日志格式
    'FILE': os.path.join(LOG_DATE_DIR, f"temp_subscriber_{TIMESTAMP}.log")  # 日志文件名
}