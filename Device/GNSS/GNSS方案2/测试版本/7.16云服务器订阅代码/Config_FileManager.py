"""文件管理配置"""
import os

# 基础目录配置
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# 采样率配置（Hz）
SAMPLING_RATES = {
    'ntrip': 1,      # Ntrip基站 1Hz
    'rover': 20,     # 移动站 20Hz
    'subscriber': 20,  # 订阅端 20Hz
    'gnss_net': 1    # GNSS网络 1Hz
}

# 文件管理配置
FILE_CONFIG = {
    # 基础配置
    'base_dir': DATA_DIR,
    'date_format': '%Y%m%d',
    'time_format': '%H%M%S',
    
    # 文件命名格式
    'filename_format': '{module}_{sampling_rate}Hz_{timestamp}.csv',
    'archive_format': '{module}_{sampling_rate}Hz_{date}.tar.gz',  # 新增：压缩包命名格式
    
    # 存储时间配置（小时）
    'storage_duration': 1,  # 每个文件存储1小时的数据
    
    # 压缩设置
    'compress': {
        'enabled': True,           # 默认开启压缩
        'format': 'tar.gz',        # 使用tar.gz格式（支持多文件压缩）
        'trigger_time': '23:59',   # 在每天这个时间点触发压缩
        'delete_source': True,     # 压缩后删除源文件
        'compress_threshold': 1,    # 至少有1个文件才进行压缩
    }
}

# 缓存配置
BUFFER_CONFIG = {
    'max_buffer_size': 1000,  # 缓存最大行数
    'flush_interval': 5,      # 刷新间隔（秒）
}

# 目录结构
def get_module_dir(module_name: str) -> str:
    """获取模块数据目录"""
    return os.path.join(DATA_DIR, module_name)

def get_date_dir(module_name: str, date: str) -> str:
    """获取日期目录"""
    return os.path.join(get_module_dir(module_name), date)

def get_archive_dir(module_name: str) -> str:
    """获取压缩文件存储目录"""
    archive_dir = os.path.join(get_module_dir(module_name), 'archives')
    os.makedirs(archive_dir, exist_ok=True)
    return archive_dir

# 文件命名
def get_filename(module: str, timestamp: str) -> str:
    """生成文件名"""
    sampling_rate = SAMPLING_RATES.get(module, 1)  # 默认1Hz
    return FILE_CONFIG['filename_format'].format(
        module=module,
        sampling_rate=sampling_rate,
        timestamp=timestamp
    )

def get_archive_name(module: str, date: str) -> str:
    """生成压缩包名称"""
    sampling_rate = SAMPLING_RATES.get(module, 1)
    return FILE_CONFIG['archive_format'].format(
        module=module,
        sampling_rate=sampling_rate,
        date=date
    )

# 计算最大行数
def calculate_max_lines(sampling_rate: int) -> int:
    """根据采样率计算文件最大行数"""
    storage_hours = FILE_CONFIG['storage_duration']
    return sampling_rate * 3600 * storage_hours  # 每秒采样率 * 3600秒/小时 * 存储小时数

# 各模块数据存储配置
STORAGE_CONFIG = {
    'rover': {
        'data_dir': os.path.join(DATA_DIR, 'rover'),
        'sampling_rate': 20,  # Hz
        'max_rows_per_hour': 72000,  # 20Hz * 3600s
        'compression': True,
        'compress_after_days': 7,  # 7天后压缩
        'delete_after_days': 30,  # 30天后删除原文件
    },
    'base': {
        'data_dir': os.path.join(DATA_DIR, 'base'),
        'sampling_rate': 1,  # Hz
        'max_rows_per_hour': 3600,  # 1Hz * 3600s
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    },
    'subscriber': {
        'data_dir': os.path.join(DATA_DIR, 'subscriber'),
        'sampling_rate': 20,  # Hz
        'max_rows_per_hour': 72000,
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    },
    'ntrip': {
        'data_dir': os.path.join(DATA_DIR, 'ntrip'),
        'sampling_rate': 20,  # Hz
        'max_rows_per_hour': 72000,
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    }
}

# 文件命名格式
FILE_PATTERNS = {
    'csv': '{module}_{sampling_rate}Hz_{timestamp}.csv',
    'compressed': '{module}_{sampling_rate}Hz_{timestamp}.csv.gz'
}

# 压缩设置
COMPRESSION_CONFIG = {
    'method': 'gzip',  # 压缩方法：gzip
    'level': 6,  # 压缩级别：1-9，默认6
    'chunk_size': 65536  # 读取块大小：64KB
} 