import os
from datetime import datetime
import logging

# 目录配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 订阅端目录
SUBSCRIBER_LOG_DIR = os.path.join(BASE_DIR, "Subscriber", "log")
SUBSCRIBER_CSV_DIR = os.path.join(BASE_DIR, "Subscriber", "csv")

# 创建必要的目录
os.makedirs(SUBSCRIBER_LOG_DIR, exist_ok=True)
os.makedirs(SUBSCRIBER_CSV_DIR, exist_ok=True)

# 日志配置
LOG_CONFIG = {
    "level": logging.INFO,
    "format": "%(asctime)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
    "log_dir": SUBSCRIBER_LOG_DIR  # 日志文件目录
}

# 数据存储配置
DATA_CONFIG = {
    "base_dir": SUBSCRIBER_CSV_DIR,  # CSV文件基础目录
    "date_format": "%Y%m%d",  # 日期格式
    "csv_filename_format": "rover_{}.csv",  # CSV文件名格式
    "max_file_size": 100 * 1024 * 1024,  # 最大文件大小（100MB）
    "max_files_per_rover": 10  # 每个移动站最大文件数
}

# 数据处理配置
PROCESSING_CONFIG = {
    "batch_size": 100,  # 批处理大小
    "flush_interval": 60,  # 数据刷新间隔（秒）
    "timeout": 30  # 超时时间（秒）
}

# MQTT配置
MQTT_CONFIG = {
    "broker": "8.137.34.245",  # MQTT代理地址
    "port": 1883,  # MQTT端口
    "keepalive": 60,  # 保活时间（秒）
    "username": "roverstation",  # MQTT用户名
    "password": "root123.",  # MQTT密码
    "client_id": "mqttx_d7abc4b2",  # 客户端ID
    "qos": 1,  # 服务质量级别
    "retain": False  # 是否保留消息
}

# 订阅配置
SUBSCRIBE_CONFIG = {
    "base_topic": "GPS/Rover/1",  # 订阅主题模式
    "reconnect_delay": 5,  # 重连延迟（秒）
    "max_reconnect_attempts": 5  # 最大重连尝试次数
}


# 创建必要的目录
def create_directories():
    """创建必要的目录结构"""
    try:
        # 创建基础数据目录
        os.makedirs(DATA_CONFIG["base_dir"], exist_ok=True)

        # 创建当前会话的数据目录
        current_dir = os.path.join(
            DATA_CONFIG["base_dir"],
            datetime.now().strftime(DATA_CONFIG["date_format"])
        )
        os.makedirs(current_dir, exist_ok=True)

        return current_dir
    except Exception as e:
        print(f"Error creating directories: {str(e)}")
        return None


# 获取当前数据目录
DATA_DIR = create_directories()
