"""
NTRIP客户端配置文件
包含MQTT、NTRIP、串口、日志等配置信息
"""
import os
from datetime import datetime

# 当前日期，用于创建日志和数据目录
CURRENT_DATE = datetime.now().strftime("%Y%m%d")

# 基础目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 新的目录结构
NTRIP_DIR = os.path.join(BASE_DIR, "Ntrip")
LOG_DIR = os.path.join(NTRIP_DIR, "log")
CSV_DIR = os.path.join(NTRIP_DIR, "csv")
ZIP_DIR = os.path.join(NTRIP_DIR, "zip")

# CSV子目录
CSV_RAW_DIR = os.path.join(CSV_DIR, "raw")
CSV_RTK_DIR = os.path.join(CSV_DIR, "rtk")
CSV_SMOOTH_DIR = os.path.join(CSV_DIR, "smooth")

# ZIP子目录
ZIP_LOG_DIR = os.path.join(ZIP_DIR, "log")
ZIP_RAW_DIR = os.path.join(ZIP_DIR, "raw")
ZIP_RTK_DIR = os.path.join(ZIP_DIR, "rtk")
ZIP_SMOOTH_DIR = os.path.join(ZIP_DIR, "smooth")

# 日期子目录
LOG_DATE_DIR = os.path.join(LOG_DIR, CURRENT_DATE)
CSV_RAW_DATE_DIR = os.path.join(CSV_RAW_DIR, CURRENT_DATE)
CSV_RTK_DATE_DIR = os.path.join(CSV_RTK_DIR, CURRENT_DATE)
CSV_SMOOTH_DATE_DIR = os.path.join(CSV_SMOOTH_DIR, CURRENT_DATE)
ZIP_LOG_DATE_DIR = os.path.join(ZIP_LOG_DIR, CURRENT_DATE)
ZIP_RAW_DATE_DIR = os.path.join(ZIP_RAW_DIR, CURRENT_DATE)
ZIP_RTK_DATE_DIR = os.path.join(ZIP_RTK_DIR, CURRENT_DATE)
ZIP_SMOOTH_DATE_DIR = os.path.join(ZIP_SMOOTH_DIR, CURRENT_DATE)

# 为了兼容性，保留DATA_DIR变量，指向CSV_RAW_DATE_DIR
DATA_DIR = CSV_RAW_DATE_DIR

# 数据采样率 (Hz)
SAMPLING_RATE = 10.0

# MQTT配置
MQTT_CONFIG = {
    "broker": "8.137.34.245",  # MQTT服务器地址
    "port": 1883,               # MQTT端口
    "client_id": "ntrip_client_fixed",  # 使用固定ID，避免重复连接
    "username": "Ntrip1",             # 用户名（如需要）
    "password": "root123.",             # 密码（如需要）
    "topic": "GPS/Ntrip/1",   # 发布主题
    "qos": 1,                  # QoS级别
    "keepalive": 120,           # 增加保活时间到120秒
    "clean_session": True,     # 是否清除会话
    "persistence_path": os.path.join(NTRIP_DIR, "mqtt_cache"),  # MQTT消息持久化路径
    "max_queue_size": 1000,    # 最大队列大小
    "reconnect_interval": 5    # 重连间隔（秒）
}

# NTRIP服务器配置
NTRIP_CONFIG = {
    "ip": "120.253.226.97",
    "port": 8002,
    "mountpoint": "RTCM33_GRCE",
    "username": "cwhe1087",
    "password": "ac902186",
    "timeout": 5,               # 连接超时时间（秒）
    "retry_interval": 10        # 重试间隔（秒）
}

# 串口配置
SERIAL_CONFIG = {
    "port": "/dev/ttyS4",             # 串口名称
    "baudrate": 115200,           # 波特率
    "timeout": 1,               # 读取超时时间（秒）
    "bytesize": 8,              # 数据位
    "parity": 'N',              # 校验位
    "stopbits": 1,              # 停止位
    "xonxoff": False,           # 软件流控
    "rtscts": False,            # 硬件流控RTS/CTS
    "dsrdtr": False             # 硬件流控DSR/DTR
}

# 日志配置
LOG_CONFIG = {
    "level": "INFO",            # 日志级别：DEBUG, INFO, WARNING, ERROR, CRITICAL
    "format": "%(asctime)s - %(levelname)s - %(message)s",  # 日志格式
    "date_format": "%Y-%m-%d %H:%M:%S",  # 日期格式
    "max_size": 10*1024*1024,   # 单个日志文件最大大小（字节）
    "backup_count": 5,          # 保留的日志文件数量
    "console": True             # 是否输出到控制台
}

# CSV配置
CSV_CONFIG = {
    "fieldnames": [
        "timestamp",
        "latitude",
        "longitude",
        "altitude",
        "fix_quality",
        "num_sat",
        "data_repaired",
        "repair_type",
        "speed",
        "course",
        "smoothed",    # 旧字段，标记数据是否经过平滑处理
        "data_type",   # 新增字段，标记数据类型（raw/rtk/smoothed）
        "has_ntrip",   # 新增字段，标记是否有NTRIP连接
        "is_smoothed", # 新增字段，标记是否经过平滑处理
        "smoothing_time" # 新增字段，平滑处理时间
    ],
    "delimiter": ",",           # 分隔符
    "quotechar": '"',           # 引用符
    "quoting": 0                # 引用方式：0=MINIMAL
}

# 毫米级平滑配置
SMOOTHING_CONFIG = {
    "enabled": True,            # 是否启用平滑处理
    "k_neighbors": 20,          # 邻域搜索的邻居数量
    "h_factor": 3.0,            # 带宽因子，控制权重衰减速度
    "polynomial_order": 2,      # 多项式拟合阶数
    "max_points": 50,           # 收集的最大点数
    "min_points": 10,           # 最小平滑处理点数
    "smoothing_interval": 5,    # 平滑处理间隔（秒）
    "quality_threshold": 2      # 数据质量阈值，大于等于此值才进行平滑处理
}

# 确保目录存在
os.makedirs(NTRIP_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(LOG_DATE_DIR, exist_ok=True)
os.makedirs(CSV_DIR, exist_ok=True)
os.makedirs(ZIP_DIR, exist_ok=True)
os.makedirs(CSV_RAW_DIR, exist_ok=True)
os.makedirs(CSV_RTK_DIR, exist_ok=True)
os.makedirs(CSV_SMOOTH_DIR, exist_ok=True)
os.makedirs(ZIP_LOG_DIR, exist_ok=True)
os.makedirs(ZIP_RAW_DIR, exist_ok=True)
os.makedirs(ZIP_RTK_DIR, exist_ok=True)
os.makedirs(ZIP_SMOOTH_DIR, exist_ok=True)
os.makedirs(CSV_RAW_DATE_DIR, exist_ok=True)
os.makedirs(CSV_RTK_DATE_DIR, exist_ok=True)
os.makedirs(CSV_SMOOTH_DATE_DIR, exist_ok=True)
os.makedirs(ZIP_LOG_DATE_DIR, exist_ok=True)
os.makedirs(ZIP_RAW_DATE_DIR, exist_ok=True)
os.makedirs(ZIP_RTK_DATE_DIR, exist_ok=True)
os.makedirs(ZIP_SMOOTH_DATE_DIR, exist_ok=True)
os.makedirs(MQTT_CONFIG["persistence_path"], exist_ok=True) 