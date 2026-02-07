"""文件管理配置"""
import os
import platform
import gzip
import shutil
import logging
import threading
import time
import csv
from datetime import datetime, timedelta

# 导入采样率配置
try:
    from Config_Ntrip import SAMPLING_RATE
except ImportError:
    # 如果导入失败，使用默认值
    SAMPLING_RATE = 10.0

# 基础目录配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 根据操作系统确定数据目录
if platform.system() == 'Windows':
    DATA_DIR = BASE_DIR  # 使用项目根目录
else:
    # Linux下使用当前目录
    DATA_DIR = os.path.dirname(os.path.abspath(__file__))

# 确保数据目录存在
try:
    os.makedirs(DATA_DIR, exist_ok=True)
except Exception as e:
    print(f"警告: 无法创建数据目录 {DATA_DIR}: {str(e)}")
    # 如果无法创建目录，回退到用户目录
    DATA_DIR = os.path.join(os.path.expanduser('~'), 'gnss_data')
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        print(f"已创建备用数据目录: {DATA_DIR}")
    except Exception as e:
        print(f"错误: 无法创建备用数据目录: {str(e)}")
        raise

# 采样率配置（Hz）
SAMPLING_RATES = {
    'ntrip': SAMPLING_RATE,  # 使用从Config_Ntrip导入的采样率
    'rover': 10,     # 移动站 20Hz后面进行统一
    'rover_raw': 10,     # 原始数据采样率
    'rover_smoothed': 10,     # 平滑数据采样率
    'subscriber': 10,  # 订阅端 20Hz
    'gnss_net': SAMPLING_RATE  # GNSS网络使用相同的采样率
}

# 文件管理配置
FILE_CONFIG = {
    # 目录配置
    'base_dir': DATA_DIR,
    'module_dirs': {
        'rover': os.path.join('RoverStation', 'csv'),
        'rover_raw': os.path.join('RoverStation', 'raw_csv'),
        'rover_smoothed': os.path.join('RoverStation', 'smoothed_csv'),
        'ntrip': os.path.join('BaseStation', 'log'),
        'base': os.path.join('BaseStation', 'log'),  # 添加'base'键，指向与'ntrip'相同的目录
        'subscriber': os.path.join('RoverStation', 'csv'),  # 修改为RoverStation目录下的csv文件夹，而不是Subscriber目录
        'gnss_net': 'data'
    },

    # 时间格式
    'date_format': '%Y%m%d',
    'time_format': '%H%M%S',

    # 文件命名格式
    'filename_format': '{module}_{sampling_rate}Hz_{timestamp}.csv',
    'archive_format': '{module}_{sampling_rate}Hz_{date}.tar.gz',

    # 存储时间配置（小时）
    'storage_duration': 1,  # 每个文件存储1小时的数据

    # 压缩设置
    'compress': {
        'enabled': True,           # 默认开启压缩
        'format': 'tar.gz',        # 使用tar.gz格式（支持多文件压缩）
        'trigger_time': '23:59',   # 在每天这个时间点触发压缩
        'delete_source': False,    # 压缩后删除源文件
        'compress_threshold': 1,    # 至少有1个文件才进行压缩
    }
}

# 缓存配置
BUFFER_CONFIG = {
    'max_buffer_size': 1000,  # 缓存最大行数
    'flush_interval': 5,      # 刷新间隔（秒）
}

def ensure_directories():
    """确保所有必要的目录都存在"""
    try:
        # 创建基础数据目录
        os.makedirs(DATA_DIR, exist_ok=True)
        
        # 检查目录权限
        if not os.access(DATA_DIR, os.W_OK):
            print(f"警告: 目录无写入权限: {DATA_DIR}")
            return False

        # 创建各模块目录
        for module, dirname in FILE_CONFIG['module_dirs'].items():
            module_path = os.path.join(DATA_DIR, dirname)
            try:
                os.makedirs(module_path, exist_ok=True)
                if not os.access(module_path, os.W_OK):
                    print(f"警告: 目录无写入权限: {module_path}")
                    return False
            except Exception as e:
                print(f"创建目录失败 {module_path}: {str(e)}")
                return False

            # 创建存档目录
            archive_path = os.path.join(module_path, 'archives')
            try:
                os.makedirs(archive_path, exist_ok=True)
                if not os.access(archive_path, os.W_OK):
                    print(f"警告: 目录无写入权限: {archive_path}")
                    return False
            except Exception as e:
                print(f"创建存档目录失败 {archive_path}: {str(e)}")
                return False

        return True
    except Exception as e:
        print(f"创建目录结构时出错: {str(e)}")
        return False

def get_module_dir(module_name: str) -> str:
    """获取模块数据目录"""
    module_dirname = FILE_CONFIG['module_dirs'].get(module_name, module_name)
    return os.path.join(DATA_DIR, module_dirname)

def get_date_dir(module_name: str, date: str) -> str:
    """获取日期目录"""
    return os.path.join(get_module_dir(module_name), date)

def get_archive_dir(module_name: str) -> str:
    """获取压缩文件存储目录"""
    archive_dir = os.path.join(get_module_dir(module_name), 'archives')
    os.makedirs(archive_dir, exist_ok=True)
    return archive_dir

def get_filename(module: str, timestamp: str) -> str:
    """生成文件名"""
    sampling_rate = SAMPLING_RATES.get(module, 1)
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

def calculate_max_lines(sampling_rate: int) -> int:
    """根据采样率计算文件最大行数"""
    storage_hours = FILE_CONFIG['storage_duration']
    return sampling_rate * 3600 * storage_hours

# 初始化目录结构
if not ensure_directories():
    raise RuntimeError("无法创建必要的目录结构")

# 各模块数据存储配置
STORAGE_CONFIG = {
    'rover': {
        'data_dir': os.path.join(DATA_DIR, FILE_CONFIG['module_dirs']['rover']),
        'sampling_rate': SAMPLING_RATES['rover'],
        'max_rows_per_hour': SAMPLING_RATES['rover'] * 3600,
        'compression': True,
        'compress_after_days': 7,  # 7天后压缩
        'delete_after_days': 30,  # 30天后删除原文件
    },
    'rover_raw': {
        'data_dir': os.path.join(DATA_DIR, FILE_CONFIG['module_dirs']['rover_raw']),
        'sampling_rate': SAMPLING_RATES['rover_raw'],
        'max_rows_per_hour': SAMPLING_RATES['rover_raw'] * 3600,
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    },
    'rover_smoothed': {
        'data_dir': os.path.join(DATA_DIR, FILE_CONFIG['module_dirs']['rover_smoothed']),
        'sampling_rate': SAMPLING_RATES['rover_smoothed'],
        'max_rows_per_hour': SAMPLING_RATES['rover_smoothed'] * 3600,
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    },
    'base': {
        'data_dir': os.path.join(DATA_DIR, FILE_CONFIG['module_dirs']['ntrip']),
        'sampling_rate': SAMPLING_RATES['ntrip'],
        'max_rows_per_hour': SAMPLING_RATES['ntrip'] * 3600,
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    },
    'subscriber': {
        'data_dir': os.path.join(DATA_DIR, FILE_CONFIG['module_dirs']['subscriber']),
        'sampling_rate': SAMPLING_RATES['subscriber'],
        'max_rows_per_hour': SAMPLING_RATES['subscriber'] * 3600,
        'compression': True,
        'compress_after_days': 7,
        'delete_after_days': 30,
    },
    'ntrip': {
        'data_dir': os.path.join(DATA_DIR, FILE_CONFIG['module_dirs']['ntrip']),
        'sampling_rate': SAMPLING_RATES['ntrip'],
        'max_rows_per_hour': SAMPLING_RATES['ntrip'] * 3600,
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

class FileManager:
    def __init__(self, module_name):
        """
        初始化文件管理器
        :param module_name: 模块名称 ('rover', 'base', 'subscriber', 'ntrip') 或带前缀的模块名
        """
        # 处理模块名，移除前缀
        if '_' in module_name:
            base_module = 'subscriber'  # 如果有下划线，默认为subscriber模块
        else:
            base_module = module_name

        # 确保使用有效的模块名
        if base_module not in STORAGE_CONFIG:
            raise ValueError(f"无效的模块名: {module_name}，有效的模块名包括: {list(STORAGE_CONFIG.keys())}")

        self.module_name = module_name
        self.config = STORAGE_CONFIG[base_module]  # 使用基础模块的配置
        self.sampling_rate = SAMPLING_RATES.get(base_module, 1)
        self.max_lines = calculate_max_lines(self.sampling_rate)
        self.current_file = None
        self.current_writer = None
        self.current_line_count = 0
        self.buffer = []
        self.buffer_lock = threading.Lock()
        self.logger = logging.getLogger(__name__)
        
        # 确保目录存在
        module_dir = FILE_CONFIG['module_dirs'][base_module]
        self.data_dir = os.path.abspath(os.path.join(DATA_DIR, module_dir))
        
        try:
            # 创建目录结构
            os.makedirs(self.data_dir, exist_ok=True)
            
            # 检查目录权限
            if not os.access(self.data_dir, os.W_OK):
                raise PermissionError(f"无写入权限: {self.data_dir}")
            
            # 记录目录信息
            self.logger.info(f"文件管理器初始化:")
            self.logger.info(f"  - 基础目录: {DATA_DIR}")
            self.logger.info(f"  - 模块目录: {module_dir}")
            self.logger.info(f"  - 完整路径: {self.data_dir}")
            
            # 验证目录权限
            dir_status = {
                "存在": os.path.exists(self.data_dir),
                "是目录": os.path.isdir(self.data_dir),
                "可读": os.access(self.data_dir, os.R_OK),
                "可写": os.access(self.data_dir, os.W_OK),
                "可执行": os.access(self.data_dir, os.X_OK)
            }
            for key, value in dir_status.items():
                self.logger.info(f"  - {key}: {value}")
                
        except Exception as e:
            self.logger.error(f"初始化数据目录失败: {str(e)}")
            raise

    def get_current_file_path(self):
        """获取当前文件路径"""
        return self.current_file

    def _get_new_filename(self):
        """生成新的文件名"""
        try:
            # 创建日期目录
            date_str = datetime.now().strftime('%Y%m%d')
            date_dir = os.path.join(self.data_dir, date_str)
            os.makedirs(date_dir, exist_ok=True)
            
            # 检查日期目录权限
            if not os.access(date_dir, os.W_OK):
                raise PermissionError(f"日期目录无写入权限: {date_dir}")
                
            # 每次获取最新的采样率值（适用于ntrip模块）
            if self.module_name == 'ntrip' or self.module_name == 'gnss_net':
                try:
                    from Config_Ntrip import SAMPLING_RATE
                    current_sampling_rate = SAMPLING_RATE
                    self.logger.info(f"采用最新的采样率: {current_sampling_rate}Hz")
                except ImportError:
                    # 导入失败时使用默认值
                    current_sampling_rate = self.sampling_rate
                    self.logger.warning(f"无法导入最新采样率，使用默认值: {current_sampling_rate}Hz")
            else:
                current_sampling_rate = self.sampling_rate
            
            # 生成文件名
            timestamp = datetime.now().strftime(f"%Y%m%d_%H%M%S")
            filename = FILE_CONFIG['filename_format'].format(
                module=self.module_name,
                sampling_rate=current_sampling_rate,
                timestamp=timestamp
            )
            
            # 获取完整路径
            full_path = os.path.join(date_dir, filename)
            self.logger.info(f"新文件路径: {full_path}")
            
            return full_path
            
        except Exception as e:
            self.logger.error(f"生成文件名失败: {str(e)}")
            raise

    def _create_new_file(self, fieldnames):
        """创建新的CSV文件"""
        try:
            self.current_file = self._get_new_filename()
            self.logger.info(f"创建新文件: {self.current_file}")
            
            # 创建目录（如果不存在）
            file_dir = os.path.dirname(self.current_file)
            os.makedirs(file_dir, exist_ok=True)
            
            # 检查目录权限
            if not os.access(file_dir, os.W_OK):
                raise PermissionError(f"目录无写入权限: {file_dir}")
            
            # 创建文件并写入表头
            with open(self.current_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
            
            # 验证文件创建
            if not os.path.exists(self.current_file):
                raise FileNotFoundError(f"文件创建失败: {self.current_file}")
            
            self.current_line_count = 0
            self.logger.info(f"文件创建成功: {self.current_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"创建新文件失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def write_data(self, data, fieldnames):
        """
        写入数据到CSV文件
        :param data: 要写入的数据字典
        :param fieldnames: CSV文件的字段名列表
        """
        try:
            # 动态更新max_lines（适用于ntrip和gnss_net模块）
            if self.module_name == 'ntrip' or self.module_name == 'gnss_net':
                try:
                    from Config_Ntrip import SAMPLING_RATE
                    self.max_lines = calculate_max_lines(SAMPLING_RATE)
                    self.logger.debug(f"基于采样率{SAMPLING_RATE}Hz更新max_lines为: {self.max_lines}")
                except ImportError:
                    pass
            
            # 如果没有当前文件或者行数超过限制，创建新文件
            if not self.current_file or self.current_line_count >= self.max_lines:
                if not self._create_new_file(fieldnames):
                    raise Exception("无法创建新文件")

            # 写入数据
            try:
                with open(self.current_file, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writerow(data)
                    self.current_line_count += 1
                    
                # 验证写入
                if os.path.exists(self.current_file):
                    file_size = os.path.getsize(self.current_file)
                    self.logger.debug(f"数据已写入: {self.current_file} (大小: {file_size} 字节)")
                    return True
                else:
                    raise FileNotFoundError(f"文件不存在: {self.current_file}")
                    
            except Exception as e:
                self.logger.error(f"写入数据失败: {str(e)}")
                # 尝试重新创建文件
                if not self._create_new_file(fieldnames):
                    raise Exception("重新创建文件失败")
                return False
            
        except Exception as e:
            self.logger.error(f"写入数据时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def _flush_buffer(self, fieldnames):
        """将缓冲区的数据写入文件"""
        with self.buffer_lock:
            if not self.buffer:
                return
            
            try:
                if not self.current_file:
                    if not self._create_new_file(fieldnames):
                        raise Exception("无法创建新文件")
                
                with open(self.current_file, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writerows(self.buffer)
                    self.current_line_count += len(self.buffer)
                
                # 验证写入
                if os.path.exists(self.current_file):
                    file_size = os.path.getsize(self.current_file)
                    self.logger.info(f"缓冲区数据已写入: {self.current_file} (大小: {file_size} 字节)")
                else:
                    raise FileNotFoundError(f"文件不存在: {self.current_file}")
                
                self.buffer = []
                
            except Exception as e:
                self.logger.error(f"刷新缓冲区失败: {str(e)}")
                import traceback
                self.logger.error(traceback.format_exc())

    def manage_old_files(self):
        """管理旧文件（压缩或删除）"""
        try:
            # 获取所有CSV文件
            csv_files = [f for f in os.listdir(self.data_dir) if f.endswith('.csv')]
            
            for file in csv_files:
                file_path = os.path.join(self.data_dir, file)
                file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                days_old = (datetime.now() - file_time).days
                
                # 检查是否需要压缩
                if days_old >= self.config['compress_after_days']:
                    self._compress_file(file_path)
                
                # 检查是否需要删除
                if days_old >= self.config['delete_after_days']:
                    os.remove(file_path)
                    self.logger.info(f"已删除旧文件: {file_path}")
                    
        except Exception as e:
            self.logger.error(f"管理旧文件时出错: {str(e)}")

    def _compress_file(self, file_path):
        """压缩文件"""
        try:
            if not os.path.exists(file_path):
                return
                
            # 创建压缩文件名
            gz_path = file_path + '.gz'
            
            # 压缩文件
            with open(file_path, 'rb') as f_in:
                with gzip.open(gz_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            self.logger.info(f"文件已压缩: {gz_path}")
            
            # 如果配置了删除源文件，则删除
            if FILE_CONFIG['compress']['delete_source']:
                os.remove(file_path)
                self.logger.info(f"已删除源文件: {file_path}")
                
        except Exception as e:
            self.logger.error(f"压缩文件失败: {str(e)}")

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