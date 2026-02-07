"""文件管理模块"""
import os
import gzip
import shutil
import logging
import threading
import time
import csv
from datetime import datetime, timedelta

# 基础目录配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# 采样率配置（Hz）
try:
    from Config_Ntrip import SAMPLING_RATE
except ImportError:
    # 如果导入失败，使用默认值
    SAMPLING_RATE = 10.0

# 采样率配置
SAMPLING_RATES = {
    'ntrip': SAMPLING_RATE,  # 使用从Config_Ntrip导入的采样率
    'ntrip_raw': SAMPLING_RATE,  # 原始数据使用相同的采样率
    'ntrip_rtk': SAMPLING_RATE,  # RTK数据使用相同的采样率
    'ntrip_smoothed': SAMPLING_RATE,  # 平滑数据使用相同的采样率
    'rover': 20,     # 移动站 20Hz
    'subscriber': 20,  # 订阅端 20Hz
    'gnss_net': SAMPLING_RATE,  # GNSS网络使用相同的采样率
    'temperature': 1,  # 温度传感器 1Hz
    'wind': 1,      # 风速传感器 1Hz
}

# 创建目录结构
# 主目录
NTRIP_DIR = os.path.join(DATA_DIR, "Ntrip")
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

# 确保目录存在
for dir_path in [NTRIP_DIR, LOG_DIR, CSV_DIR, ZIP_DIR, 
                CSV_RAW_DIR, CSV_RTK_DIR, CSV_SMOOTH_DIR,
                ZIP_LOG_DIR, ZIP_RAW_DIR, ZIP_RTK_DIR, ZIP_SMOOTH_DIR]:
    os.makedirs(dir_path, exist_ok=True)

# 文件管理配置
FILE_CONFIG = {
    # 目录配置
    'base_dir': DATA_DIR,
    'module_dirs': {
        'rover': {
            'data': os.path.join('Rover', 'csv'),
            'zip': os.path.join('Rover', 'zip')
        },
        'ntrip': {
            'data': os.path.relpath(CSV_DIR, DATA_DIR),
            'zip': os.path.relpath(ZIP_DIR, DATA_DIR)
        },
        'ntrip_raw': {
            'data': os.path.relpath(CSV_RAW_DIR, DATA_DIR),
            'zip': os.path.relpath(ZIP_RAW_DIR, DATA_DIR)
        },
        'ntrip_rtk': {
            'data': os.path.relpath(CSV_RTK_DIR, DATA_DIR),
            'zip': os.path.relpath(ZIP_RTK_DIR, DATA_DIR)
        },
        'ntrip_smoothed': {
            'data': os.path.relpath(CSV_SMOOTH_DIR, DATA_DIR),
            'zip': os.path.relpath(ZIP_SMOOTH_DIR, DATA_DIR)
        },
        'subscriber': {
            'data': os.path.join('Subscriber', 'csv'),
            'zip': os.path.join('Subscriber', 'zip')
        },
        'gnss_net': {
            'data': os.path.join('GNSS', 'csv'),
            'zip': os.path.join('GNSS', 'zip')
        },
        'temperature': {
            'data': os.path.join('Temperature', 'csv'),
            'zip': os.path.join('Temperature', 'zip')
        },
        'wind': {
            'data': os.path.join('Wind', 'csv'),
            'zip': os.path.join('Wind', 'zip')
        }
    },

    # 时间格式
    'date_format': '%Y%m%d',
    'time_format': '%H%M%S',

    # 文件命名格式
    'filename_format': '{module}_{sampling_rate}Hz_{timestamp}.csv',
    'archive_format': '{module}_{sampling_rate}Hz_{date}.tar.gz',

    # 存储时间配置
    'storage_duration': 1,  # 每个文件存储1小时的数据

    # 压缩设置
    'compress': {
        'enabled': True,           # 默认开启压缩
        'format': 'tar.gz',        # 使用tar.gz格式
        'compress_after_hours': 1,  # 1小时后压缩
        'delete_after_days': 7,    # 7天后删除
        'delete_source': True,     # 压缩后删除源文件
        'compress_threshold': 1,    # 至少有1个文件才进行压缩
        # 模块优先级（数字越小优先级越高）
        'priority': {
            'ntrip': 1,
            'ntrip_raw': 1,
            'ntrip_rtk': 1,
            'ntrip_smoothed': 1,
            'temperature': 2,
            'wind': 3,
            'rover': 4,
            'subscriber': 5,
        }
    },

    # CSV文件设置
    'csv': {
        'delimiter': ',',
        'quotechar': '"',
        'quoting': csv.QUOTE_MINIMAL,
        'header': True,
        'buffer_size': 10,  # 缓冲10条记录后写入
        'flush_interval': 5,  # 5秒强制刷新一次
    },

    # 数据类型设置
    'data_types': {
        'raw': {
            'description': '原始GNSS数据',
            'fields': ['timestamp', 'latitude', 'longitude', 'altitude', 'speed', 'course', 'satellites', 'hdop', 'quality'],
            'dir': CSV_RAW_DIR,
            'zip_dir': ZIP_RAW_DIR,
        },
        'rtk': {
            'description': 'RTK修正后的GNSS数据',
            'fields': ['timestamp', 'latitude', 'longitude', 'altitude', 'speed', 'course', 'satellites', 'hdop', 'quality', 'fix_type', 'age'],
            'dir': CSV_RTK_DIR,
            'zip_dir': ZIP_RTK_DIR,
        },
        'smooth': {
            'description': '平滑处理后的GNSS数据',
            'fields': ['timestamp', 'latitude', 'longitude', 'altitude', 'speed', 'course', 'satellites', 'hdop', 'quality', 'fix_type', 'age', 'smoothed'],
            'dir': CSV_SMOOTH_DIR,
            'zip_dir': ZIP_SMOOTH_DIR,
        },
        'temperature': {
            'description': '温度传感器数据',
            'fields': ['timestamp', 'temperature', 'humidity', 'pressure'],
        },
        'wind': {
            'description': '风速传感器数据',
            'fields': ['timestamp', 'speed', 'direction', 'gust'],
        }
    },

    # 自动清理设置
    'cleanup': {
        'enabled': True,
        'check_interval': 3600,  # 每小时检查一次
        'max_age_days': {
            'csv': 7,   # CSV文件保留7天
            'zip': 30,  # 压缩文件保留30天
            'log': 14   # 日志文件保留14天
        },
        'min_free_space': 1024 * 1024 * 1024,  # 至少保留1GB空间
    }
}

# 文件管理器配置
FILE_MANAGER_CONFIG = {
    # 线程设置
    'threads': {
        'enabled': True,
        'compress_interval': 3600,  # 每小时压缩一次
        'cleanup_interval': 86400,  # 每天清理一次
    },
    
    # 性能设置
    'performance': {
        'buffer_size': 1024 * 1024,  # 1MB缓冲区
        'max_open_files': 10,        # 最多同时打开10个文件
        'write_delay': 0.001,        # 写入延迟1毫秒
    },
    
    # 错误处理
    'error_handling': {
        'max_retries': 3,            # 最多重试3次
        'retry_delay': 1,            # 重试间隔1秒
        'log_errors': True,          # 记录错误
    },
    
    # 数据验证
    'validation': {
        'enabled': True,             # 启用数据验证
        'check_types': True,         # 检查数据类型
        'check_bounds': True,        # 检查数据范围
    },
    
    # 备份设置
    'backup': {
        'enabled': False,            # 默认不启用备份
        'backup_dir': os.path.join(DATA_DIR, 'backup'),
        'backup_interval': 86400,    # 每天备份一次
        'max_backups': 7,            # 最多保留7个备份
    }
}

# 数据类型字段验证规则
FIELD_VALIDATION = {
    'timestamp': {
        'type': 'datetime',
        'min': datetime(2000, 1, 1),
        'max': datetime(2100, 1, 1)
    },
    'latitude': {
        'type': 'float',
        'min': -90.0,
        'max': 90.0
    },
    'longitude': {
        'type': 'float',
        'min': -180.0,
        'max': 180.0
    },
    'altitude': {
        'type': 'float',
        'min': -10000.0,
        'max': 10000.0
    },
    'speed': {
        'type': 'float',
        'min': 0.0,
        'max': 1000.0
    },
    'course': {
        'type': 'float',
        'min': 0.0,
        'max': 360.0
    },
    'satellites': {
        'type': 'int',
        'min': 0,
        'max': 50
    },
    'hdop': {
        'type': 'float',
        'min': 0.0,
        'max': 100.0
    },
    'quality': {
        'type': 'int',
        'min': 0,
        'max': 5
    },
    'fix_type': {
        'type': 'int',
        'min': 0,
        'max': 5
    },
    'age': {
        'type': 'float',
        'min': 0.0,
        'max': 100.0
    },
    'temperature': {
        'type': 'float',
        'min': -100.0,
        'max': 100.0
    },
    'humidity': {
        'type': 'float',
        'min': 0.0,
        'max': 100.0
    },
    'pressure': {
        'type': 'float',
        'min': 800.0,
        'max': 1200.0
    }
}

# 文件模式配置
FILE_PATTERNS = {
    'csv': '*.csv',
    'archive': '*.tar.gz',
    'log': '*.log'
}

# 压缩配置
COMPRESSION_CONFIG = {
    'method': 'gzip',     # 压缩方法：gzip
    'level': 6,          # 压缩级别：1-9，默认6
    'chunk_size': 65536  # 读取块大小：64KB
}

# 缓冲区配置
BUFFER_CONFIG = {
    'enabled': True,      # 是否启用缓冲
    'max_size': 1000,     # 最大缓冲记录数
    'flush_interval': 60  # 刷新间隔（秒）
}

# 存储配置
STORAGE_CONFIG = {
    'ntrip': {
        'data_dir': os.path.join(DATA_DIR, 'Ntrip'),
        'sampling_rate': SAMPLING_RATES['ntrip'],
        'max_rows_per_hour': SAMPLING_RATES['ntrip'] * 3600,
        'compression': True,
        'compress_after_days': 1,
        'delete_after_days': 7
    },
    'rover': {
        'data_dir': os.path.join(DATA_DIR, 'Rover'),
        'sampling_rate': SAMPLING_RATES['rover'],
        'max_rows_per_hour': SAMPLING_RATES['rover'] * 3600,
        'compression': True,
        'compress_after_days': 1,
        'delete_after_days': 7
    },
    'subscriber': {
        'data_dir': os.path.join(DATA_DIR, 'Subscriber'),
        'sampling_rate': SAMPLING_RATES['subscriber'],
        'max_rows_per_hour': SAMPLING_RATES['subscriber'] * 3600,
        'compression': True,
        'compress_after_days': 1,
        'delete_after_days': 7
    },
    'gnss_net': {
        'data_dir': os.path.join(DATA_DIR, 'GNSS'),
        'sampling_rate': SAMPLING_RATES['gnss_net'],
        'max_rows_per_hour': SAMPLING_RATES['gnss_net'] * 3600,
        'compression': True,
        'compress_after_days': 1,
        'delete_after_days': 7
    },
    'temperature': {
        'data_dir': os.path.join(DATA_DIR, 'Temperature'),
        'sampling_rate': SAMPLING_RATES['temperature'],
        'max_rows_per_hour': SAMPLING_RATES['temperature'] * 3600,
        'compression': True,
        'compress_after_days': 1,
        'delete_after_days': 7
    },
    'wind': {
        'data_dir': os.path.join(DATA_DIR, 'Wind'),
        'sampling_rate': SAMPLING_RATES['wind'],
        'max_rows_per_hour': SAMPLING_RATES['wind'] * 3600,
        'compression': True,
        'compress_after_days': 1,
        'delete_after_days': 7
    }
}

# 辅助函数
def get_module_dir(module_name):
    """获取模块目录"""
    return os.path.join(DATA_DIR, module_name)

def get_date_dir(module_name, date_str):
    """获取日期目录"""
    return os.path.join(get_module_dir(module_name), date_str)

def get_archive_dir(module_name):
    """获取存档目录"""
    return os.path.join(get_module_dir(module_name), 'archives')

def get_filename(module_name, sampling_rate, timestamp):
    """获取文件名"""
    return FILE_CONFIG['filename_format'].format(
        module=module_name,
        sampling_rate=sampling_rate,
        timestamp=timestamp
    )

def get_archive_name(module_name, sampling_rate, date_str):
    """获取存档名"""
    return FILE_CONFIG['archive_format'].format(
        module=module_name,
        sampling_rate=sampling_rate,
        date=date_str
    )

def calculate_max_lines(sampling_rate):
    """计算每小时最大行数"""
    return sampling_rate * 3600

class FileManager:
    def __init__(self, module_name):
        """
        初始化文件管理器
        :param module_name: 模块名称 ('rover', 'base', 'subscriber', 'ntrip')
        """
        self.module_name = module_name
        self.config = STORAGE_CONFIG[module_name]
        self.sampling_rate = SAMPLING_RATES.get(module_name, 1)
        self.max_lines = calculate_max_lines(self.sampling_rate)
        self.current_file = None
        self.current_row_count = 0
        self.buffer = []
        self.setup_logging()
        self.setup_directories()

        # 启动压缩检查线程
        if FILE_CONFIG['compress']['enabled']:
            self._start_compression_thread()

    def setup_logging(self):
        """设置日志"""
        self.logger = logging.getLogger(f'{self.module_name}_file_manager')

    def setup_directories(self):
        """创建必要的目录结构"""
        try:
            # 确保基础数据目录存在
            os.makedirs(DATA_DIR, exist_ok=True)
            self.logger.info(f"基础数据目录: {DATA_DIR}")

            # 确保模块目录存在
            module_path = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][self.module_name])
            os.makedirs(module_path, exist_ok=True)
            self.logger.info(f"模块数据目录: {module_path}")

            # 确保存档目录存在
            archive_path = os.path.join(module_path, 'archives')
            os.makedirs(archive_path, exist_ok=True)
            self.logger.info(f"存档目录: {archive_path}")

            # 设置当前工作目录
            self.config['data_dir'] = module_path
            self.logger.info(f"数据目录已创建并配置: {self.config['data_dir']}")
        except Exception as e:
            self.logger.error(f"创建目录结构时出错: {str(e)}")
            raise

    def get_new_filename(self):
        """生成新的文件名"""
        now = datetime.now()
        date_str = now.strftime(FILE_CONFIG['date_format'])
        timestamp = now.strftime(FILE_CONFIG['time_format'])

        # 创建日期目录
        date_dir = os.path.join(self.config['data_dir'], date_str)
        os.makedirs(date_dir, exist_ok=True)

        # 生成文件名
        filename = FILE_CONFIG['filename_format'].format(
            module=self.module_name,
            sampling_rate=self.sampling_rate,
            timestamp=timestamp
        )

        # 完整的文件路径
        return os.path.join(date_dir, filename)

    def create_new_file(self):
        """创建新的CSV文件"""
        self.current_file = self.get_new_filename()
        self.current_row_count = 0
        self.logger.info(f"创建新文件: {self.current_file}")
        return self.current_file

    def write_data(self, data, fieldnames):
        """
        写入数据到CSV文件
        :param data: 字典格式的数据
        :param fieldnames: CSV文件的字段名列表
        """
        try:
            # 如果没有当前文件或者行数超过限制，创建新文件
            if not self.current_file or self.current_row_count >= self.max_lines:
                self.current_file = self.get_new_filename()
                self.current_row_count = 0
                self.logger.info(f"创建新文件: {self.current_file}")

            # 检查文件是否存在，不存在则需要写入表头
            file_exists = os.path.exists(self.current_file)

            with open(self.current_file, 'a', newline='') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                # 如果是新文件，写入表头
                if not file_exists:
                    writer.writeheader()

                # 写入数据行
                writer.writerow(data)
                self.current_row_count += 1

                # 记录进度
                if self.current_row_count % 5000 == 0:
                    hours = self.current_row_count / (self.sampling_rate * 3600)
                    self.logger.info(
                        f"当前文件行数: {self.current_row_count}, "
                        f"已记录约 {hours:.2f} 小时的数据"
                    )

        except Exception as e:
            self.logger.error(f"写入数据失败: {str(e)}")
            raise

    def _flush_buffer(self, fieldnames):
        """
        将缓冲区数据写入文件
        :param fieldnames: CSV文件的字段名列表
        """
        try:
            if not self.buffer:
                return

            for data in self.buffer:
                self.write_data(data, fieldnames)

            self.buffer.clear()
            self.logger.info("缓冲区数据已成功写入文件")
        except Exception as e:
            self.logger.error(f"刷新缓冲区时出错: {str(e)}")
            raise

    def compress_file(self, filepath):
        """压缩指定的文件"""
        try:
            compressed_path = filepath + '.gz'
            with open(filepath, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb', compresslevel=COMPRESSION_CONFIG['level']) as f_out:
                    shutil.copyfileobj(f_in, f_out, COMPRESSION_CONFIG['chunk_size'])

            # 验证压缩文件
            if os.path.exists(compressed_path) and os.path.getsize(compressed_path) > 0:
                os.remove(filepath)  # 删除原文件
                self.logger.info(f"文件已压缩: {compressed_path}")
            else:
                self.logger.error(f"文件压缩失败: {filepath}")
                if os.path.exists(compressed_path):
                    os.remove(compressed_path)

        except Exception as e:
            self.logger.error(f"压缩文件时出错: {str(e)}")
            if os.path.exists(compressed_path):
                os.remove(compressed_path)
            raise

    def manage_old_files(self):
        """管理旧文件（压缩和删除）"""
        try:
            current_time = datetime.now()
            compress_delta = timedelta(days=self.config['compress_after_days'])
            delete_delta = timedelta(days=self.config['delete_after_days'])

            for root, _, files in os.walk(self.config['data_dir']):
                for filename in files:
                    if not filename.endswith('.csv'):
                        continue

                    filepath = os.path.join(root, filename)
                    file_time = datetime.fromtimestamp(os.path.getctime(filepath))

                    # 检查是否需要压缩
                    if current_time - file_time > compress_delta:
                        if self.config['compression']:
                            try:
                                self.compress_file(filepath)
                            except Exception as e:
                                self.logger.error(f"压缩文件失败 {filepath}: {str(e)}")

                    # 检查是否需要删除
                    elif current_time - file_time > delete_delta:
                        try:
                            os.remove(filepath)
                            self.logger.info(f"已删除过期文件: {filepath}")
                        except Exception as e:
                            self.logger.error(f"删除文件失败 {filepath}: {str(e)}")

        except Exception as e:
            self.logger.error(f"管理旧文件时出错: {str(e)}")
            raise

    def update_sampling_rate(self, new_rate):
        """
        更新采样率
        :param new_rate: 新的采样率（Hz）
        """
        try:
            self.config['sampling_rate'] = new_rate
            self.config['max_rows_per_hour'] = new_rate * 3600
            self.max_lines = calculate_max_lines(new_rate)
            self.logger.info(f"采样率已更新: {new_rate}Hz, 每小时最大行数: {self.config['max_rows_per_hour']}")

            # 创建新文件以应用新的采样率
            self.create_new_file()
        except Exception as e:
            self.logger.error(f"更新采样率时出错: {str(e)}")
            raise

    def get_storage_stats(self):
        """获取存储统计信息"""
        try:
            stats = {
                'total_files': 0,
                'total_size': 0,
                'compressed_files': 0,
                'compressed_size': 0
            }

            for filename in os.listdir(self.config['data_dir']):
                filepath = os.path.join(self.config['data_dir'], filename)
                if filename.endswith('.csv'):
                    stats['total_files'] += 1
                    stats['total_size'] += os.path.getsize(filepath)
                elif filename.endswith('.gz'):
                    stats['compressed_files'] += 1
                    stats['compressed_size'] += os.path.getsize(filepath)

            return stats
        except Exception as e:
            self.logger.error(f"获取存储统计信息时出错: {str(e)}")
            return None

    def _start_compression_thread(self):
        """启动压缩检查线程"""
        def compression_checker():
            while True:
                try:
                    self.manage_old_files()
                except Exception as e:
                    self.logger.error(f"压缩检查线程出错: {str(e)}")
                time.sleep(3600)  # 每小时检查一次

        threading.Thread(target=compression_checker, daemon=True).start()
        self.logger.info("压缩检查线程已启动")

    def _compress_daily_files(self):
        """压缩每日文件"""
        try:
            # 获取当前日期前一天
            yesterday = datetime.now() - timedelta(days=1)
            yesterday_str = yesterday.strftime(FILE_CONFIG['date_format'])
            
            # 日期目录
            date_dir = os.path.join(self.config['data_dir'], yesterday_str)
            
            # 如果目录不存在，跳过
            if not os.path.exists(date_dir):
                return
                
            # 获取目录中的所有CSV文件
            csv_files = [f for f in os.listdir(date_dir) if f.endswith('.csv')]
            
            # 如果没有CSV文件，跳过
            if not csv_files:
                return
                
            # 存档目录
            archive_dir = os.path.join(self.config['data_dir'], 'archives')
            os.makedirs(archive_dir, exist_ok=True)
            
            # 存档文件名
            archive_name = get_archive_name(
                self.module_name,
                self.sampling_rate,
                yesterday_str
            )
            
            # 存档文件路径
            archive_path = os.path.join(archive_dir, archive_name)
            
            # 创建tar.gz文件
            import tarfile
            with tarfile.open(archive_path, "w:gz") as tar:
                for csv_file in csv_files:
                    csv_path = os.path.join(date_dir, csv_file)
                    tar.add(csv_path, arcname=csv_file)
                    
            # 验证存档文件
            if os.path.exists(archive_path) and os.path.getsize(archive_path) > 0:
                # 删除原始CSV文件
                for csv_file in csv_files:
                    csv_path = os.path.join(date_dir, csv_file)
                    os.remove(csv_path)
                    
                # 如果目录为空，删除目录
                if not os.listdir(date_dir):
                    os.rmdir(date_dir)
                    
                self.logger.info(f"每日文件已存档: {archive_path}")
            else:
                self.logger.error(f"存档创建失败: {archive_path}")
                
        except Exception as e:
            self.logger.error(f"压缩每日文件时出错: {str(e)}")

    def _write_header(self, fieldnames):
        """写入CSV表头"""
        try:
            with open(self.current_file, 'w', newline='') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
            self.logger.info(f"已写入表头: {self.current_file}")
            return True
        except Exception as e:
            self.logger.error(f"写入表头失败: {str(e)}")
            return False

    def __del__(self):
        """析构函数，确保资源被正确释放"""
        try:
            # 如果有缓冲区数据，尝试刷新
            if hasattr(self, 'buffer') and self.buffer:
                self.logger.warning("析构时发现未刷新的缓冲区数据")
        except Exception as e:
            pass  # 忽略析构时的错误

# 如果直接运行此文件，则创建所有目录
if __name__ == "__main__":
    # 创建所有模块目录
    for module, dirs in FILE_CONFIG['module_dirs'].items():
        data_dir = os.path.join(FILE_CONFIG['base_dir'], dirs['data'])
        zip_dir = os.path.join(FILE_CONFIG['base_dir'], dirs['zip'])
        
        os.makedirs(data_dir, exist_ok=True)
        os.makedirs(zip_dir, exist_ok=True)
        
        print(f"已创建目录: {data_dir}")
        print(f"已创建目录: {zip_dir}")
    
    # 创建备份目录
    if FILE_MANAGER_CONFIG['backup']['enabled']:
        backup_dir = FILE_MANAGER_CONFIG['backup']['backup_dir']
        os.makedirs(backup_dir, exist_ok=True)
        print(f"已创建备份目录: {backup_dir}")
        
    print("所有目录创建完成")