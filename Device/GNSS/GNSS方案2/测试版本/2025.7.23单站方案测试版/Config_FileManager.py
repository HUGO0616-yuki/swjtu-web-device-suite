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
    'ntrip_smoothed': SAMPLING_RATE,  # 平滑数据使用相同的采样率
    'rover': 20,     # 移动站 20Hz
    'subscriber': 20,  # 订阅端 20Hz
    'gnss_net': SAMPLING_RATE,  # GNSS网络使用相同的采样率
    'temperature': 1,  # 温度传感器 1Hz
    'wind': 1,      # 风速传感器 1Hz
}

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
            'data': os.path.join('Ntrip', 'csv'),
            'zip': os.path.join('Ntrip', 'zip')
        },
        'ntrip_raw': {
            'data': os.path.join('Ntrip', 'raw_csv'),
            'zip': os.path.join('Ntrip', 'raw_zip')
        },
        'ntrip_smoothed': {
            'data': os.path.join('Ntrip', 'smoothed_csv'),
            'zip': os.path.join('Ntrip', 'smoothed_zip')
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
            'ntrip_smoothed': 1,
            'temperature': 2,
            'wind': 3,
            'rover': 4,
            'subscriber': 5,
            'gnss_net': 6
        },
        # 错峰延迟（分钟）
        'stagger_delay': {
            'ntrip': 0,
            'ntrip_raw': 0,
            'ntrip_smoothed': 0,
            'temperature': 5,
            'wind': 10,
            'rover': 15,
            'subscriber': 20,
            'gnss_net': 25
        }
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