#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文件管理配置"""
import os
import platform
import gzip
import shutil
import logging
import threading
import time
import csv
import queue
from datetime import datetime, timedelta
from typing import Dict, List, Optional

# 导入采样率配置
try:
    from Config_Rover import SAMPLING_RATE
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
    'rover': 20,     # 移动站 20Hz后面进行统一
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
        'delete_after_days': 360,  # 360天后删除
        'delete_source': True,     # 压缩后删除源文件
        'compress_threshold': 1,    # 至少有1个文件才进行压缩
        # 模块优先级（数字越小优先级越高）
        'priority': {
            'ntrip': 1,
            'temperature': 2,
            'wind': 3,
            'rover': 4,
            'subscriber': 5,
            'gnss_net': 6
        },
        # 错峰延迟（分钟）
        'stagger_delay': {
            'ntrip': 0,
            'temperature': 5,
            'wind': 10,
            'rover': 15,
            'subscriber': 20,
            'gnss_net': 25
        }
    },
    # 添加日志文件管理配置
    'logs': {
        'enabled': True,           # 启用日志管理
        'compress_after_hours': 24, # 24小时后压缩
        'delete_after_days': 60,   # 60天后删除
        'delete_source': True,     # 压缩后删除源文件
        'base_dir': os.path.join(BASE_DIR, 'logs')  # 日志基础目录
    }
}

# 压缩任务队列
class CompressionTask:
    def __init__(self, module_name: str, file_path: str, priority: int):
        self.module_name = module_name
        self.file_path = file_path
        self.priority = priority
        self.timestamp = datetime.now()

    def __lt__(self, other):
        return self.priority < other.priority

# 在FILE_CONFIG后添加压缩配置
COMPRESSION_CONFIG = {
    'method': 'gzip',     # 压缩方法：gzip
    'level': 6,          # 压缩级别：1-9，默认6
    'chunk_size': 65536  # 读取块大小：64KB
}

class CompressionManager:
    def __init__(self):
        self.compression_queue = queue.PriorityQueue()
        self.compression_lock = threading.Lock()
        self.is_compressing = False
        
        # 设置日志
        self.logger = self._setup_logger()
        
        self._start_compression_worker()
        
    def _setup_logger(self):
        """设置日志记录器"""
        logger = logging.getLogger('compression_manager')
        if not logger.handlers:  # 避免重复添加处理器
            logger.setLevel(logging.DEBUG)
            
            # 创建日志基础目录
            log_base_dir = os.path.join(BASE_DIR, 'logs')
            
            # 按日期创建子目录
            today = datetime.now().strftime('%Y%m%d')
            log_date_dir = os.path.join(log_base_dir, today)
            
            # 确保日期目录存在
            try:
                os.makedirs(log_date_dir, exist_ok=True)
                print(f"创建压缩管理器日志目录: {log_date_dir}")
            except Exception as e:
                print(f"创建压缩管理器日志目录失败: {str(e)}")
                # 如果创建失败，回退到基础目录
                log_date_dir = log_base_dir
                
            # 日志文件路径
            timestamp = datetime.now().strftime('%H%M%S')
            log_file = os.path.join(log_date_dir, f'compression_manager_{timestamp}.log')
            
            # 文件处理器
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            
            # 控制台处理器
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            
            # 格式化器
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)
            
            # 添加处理器
            logger.addHandler(file_handler)
            logger.addHandler(console_handler)
            
            print(f"压缩管理器日志文件: {log_file}")
            
        return logger

    def add_task(self, task: CompressionTask):
        self.compression_queue.put(task)

    def _check_directory_permissions(self, directory: str) -> bool:
        """检查目录权限"""
        try:
            # 获取绝对路径
            abs_directory = os.path.abspath(directory)
            
            # 确保目录存在
            if not os.path.exists(abs_directory):
                os.makedirs(abs_directory, exist_ok=True)
                self.logger.debug(f"已创建目录: {abs_directory}")
            
            # 检查权限
            permissions = {
                "存在": os.path.exists(abs_directory),
                "是目录": os.path.isdir(abs_directory),
                "可读": os.access(abs_directory, os.R_OK),
                "可写": os.access(abs_directory, os.W_OK),
                "可执行": os.access(abs_directory, os.X_OK)
            }
            
            # 简化日志输出，只在DEBUG级别输出详细信息
            if self.logger.isEnabledFor(logging.DEBUG):
                dir_name = os.path.basename(abs_directory) if abs_directory != "/" else "根目录"
                parent_dir = os.path.dirname(abs_directory)
                if dir_name == "":  # 处理路径末尾有斜杠的情况
                    dir_name = os.path.basename(parent_dir)
                    parent_dir = os.path.dirname(parent_dir)
                
                self.logger.debug(f"目录 {parent_dir}/{dir_name} 权限详情:")
                for key, value in permissions.items():
                    self.logger.debug(f"    - {key}: {value}")
            
            # 简化权限检查，只要目录存在且是目录就返回True
            if permissions["存在"] and permissions["是目录"]:
                return True
            else:
                self.logger.error(f"目录 {abs_directory} 权限检查失败")
                return False
            
        except Exception as e:
            self.logger.error(f"检查目录权限时出错: {str(e)}")
            if self.logger.isEnabledFor(logging.DEBUG):
                import traceback
                self.logger.debug(traceback.format_exc())
            return False

    def _compress_file(self, file_path: str, compressed_path: str) -> bool:
        """压缩单个文件"""
        try:
            # 检查源文件
            if not os.path.exists(file_path):
                self.logger.error(f"源文件不存在: {file_path}")
                return False

            # 检查目标目录权限
            target_dir = os.path.dirname(compressed_path)
            if not self._check_directory_permissions(target_dir):
                return False

            # 压缩文件
            with open(file_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb', compresslevel=COMPRESSION_CONFIG['level']) as f_out:
                    while True:
                        chunk = f_in.read(COMPRESSION_CONFIG['chunk_size'])
                        if not chunk:
                            break
                        f_out.write(chunk)

            # 验证压缩文件
            if not os.path.exists(compressed_path):
                self.logger.error(f"压缩文件创建失败: {compressed_path}")
                return False

            if os.path.getsize(compressed_path) == 0:
                self.logger.error(f"压缩文件大小为0: {compressed_path}")
                os.remove(compressed_path)
                return False

            # 计算并验证文件大小比例
            original_size = os.path.getsize(file_path)
            compressed_size = os.path.getsize(compressed_path)
            compression_ratio = (original_size - compressed_size) / original_size * 100

            if compression_ratio < 0:
                self.logger.warning(f"压缩后文件更大，压缩率: {compression_ratio:.2f}%")
                os.remove(compressed_path)
                return False

            self.logger.info(f"文件压缩成功: {compressed_path}, 压缩率: {compression_ratio:.2f}%")
            return True
        except Exception as e:
            self.logger.error(f"压缩文件时出错: {str(e)}")
            if os.path.exists(compressed_path):
                try:
                    os.remove(compressed_path)
                except Exception as del_e:
                    self.logger.error(f"删除失败的压缩文件时出错: {str(del_e)}")
            return False

    def _process_task(self, task: CompressionTask):
        """处理压缩任务"""
        try:
            # 检查文件是否存在
            task_file_path = os.path.abspath(task.file_path)
            self.logger.info(f"处理压缩任务: {task_file_path}")
            
            if not os.path.exists(task_file_path):
                self.logger.warning(f"文件不存在，跳过压缩: {task_file_path}")
                return

            # 计算延迟时间
            delay = FILE_CONFIG['compress']['stagger_delay'].get(task.module_name, 0)
            if delay > 0:
                self.logger.info(f"延迟压缩 {delay} 分钟")
                time.sleep(delay * 60)  # 转换为秒

            # 创建压缩文件路径
            # 从源文件路径中提取文件名和日期目录
            file_name = os.path.basename(task_file_path)
            date_dir = os.path.basename(os.path.dirname(task_file_path))
            
            # 构建在zip目录下的目标路径，保持相同的日期目录结构
            base_zip_dir = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][task.module_name]['zip'])
            zip_dir = os.path.join(base_zip_dir, date_dir)
            zip_dir = os.path.abspath(zip_dir)
            
            # 确保目标目录存在
            if not os.path.exists(zip_dir):
                self.logger.info(f"创建压缩目录: {zip_dir}")
                os.makedirs(zip_dir, exist_ok=True)
                
            compressed_path = os.path.join(zip_dir, file_name + '.gz')
            self.logger.info(f"压缩文件路径: {compressed_path}")
            
            # 压缩文件
            self.logger.info(f"开始压缩文件: {task_file_path} -> {compressed_path}")
            if self._compress_file(task_file_path, compressed_path):
                if FILE_CONFIG['compress']['delete_source']:
                    try:
                        os.remove(task_file_path)
                        self.logger.info(f"已删除源文件: {task_file_path}")
                    except Exception as e:
                        self.logger.error(f"删除源文件失败: {str(e)}")
            else:
                self.logger.error(f"压缩任务失败: {task_file_path}")

        except Exception as e:
            self.logger.error(f"处理压缩任务时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _start_compression_worker(self):
        """启动压缩工作线程"""
        def worker():
            while True:
                try:
                    if not self.compression_queue.empty():
                        with self.compression_lock:
                            if not self.is_compressing:
                                self.is_compressing = True
                                task = self.compression_queue.get()
                                self._process_task(task)
                                self.is_compressing = False
                                self.compression_queue.task_done()
                    time.sleep(1)
                except Exception as e:
                    self.logger.error(f"压缩工作线程错误: {str(e)}")
                    self.is_compressing = False  # 确保发生错误时重置状态

        compression_thread = threading.Thread(target=worker, daemon=True)
        compression_thread.name = "CompressionWorker"
        compression_thread.start()
        self.logger.info("压缩工作线程已启动")

# 全局压缩管理器实例
compression_manager = CompressionManager()

class FileManager:
    def __init__(self, module_name):
        """
        初始化文件管理器
        :param module_name: 模块名称
        """
        self.module_name = module_name
        self.sampling_rate = SAMPLING_RATES.get(module_name, 1)
        self.current_file = None
        self.current_line_count = 0
        self.last_file_time = None
        self.current_fieldnames = None  # 保存当前使用的字段名
        self.last_directory_update = datetime.now()  # 记录最后一次目录更新时间
        self.setup_logging()
        self.setup_directories()
        self._start_file_monitor()
        self._start_rotation_checker()  # 启动文件切换检查线程
        self._monitor_system_time()  # 添加系统时间监控

    def setup_logging(self):
        """设置日志"""
        logger_name = f'{self.module_name}_file_manager'
        logger = logging.getLogger(logger_name)
        
        if not logger.handlers:  # 避免重复添加处理器
            logger.setLevel(logging.DEBUG)
            
            # 创建日志基础目录
            log_base_dir = os.path.join(BASE_DIR, 'logs')
            
            # 按日期创建子目录
            today = datetime.now().strftime('%Y%m%d')
            log_date_dir = os.path.join(log_base_dir, today)
            
            # 确保日期目录存在
            try:
                os.makedirs(log_date_dir, exist_ok=True)
                print(f"创建文件管理器日志目录: {log_date_dir}")
            except Exception as e:
                print(f"创建文件管理器日志目录失败: {str(e)}")
                # 如果创建失败，回退到基础目录
                log_date_dir = log_base_dir
                
            # 日志文件路径
            timestamp = datetime.now().strftime('%H%M%S')
            log_file = os.path.join(log_date_dir, f'{self.module_name}_file_manager_{timestamp}.log')
            
            # 文件处理器
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            
            # 控制台处理器
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            
            # 格式化器
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)
            
            # 添加处理器
            logger.addHandler(file_handler)
            logger.addHandler(console_handler)
            
            print(f"{self.module_name}文件管理器日志文件: {log_file}")
            
        self.logger = logger

    def setup_directories(self):
        """创建必要的目录结构"""
        try:
            self.logger.info(f"为 {self.module_name} 模块创建目录结构...")
            
            # 设置数据目录
            self.base_data_dir = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][self.module_name]['data'])
            self.base_data_dir = os.path.abspath(self.base_data_dir)
            os.makedirs(self.base_data_dir, exist_ok=True)
            
            # 设置压缩文件目录
            self.base_zip_dir = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][self.module_name]['zip'])
            self.base_zip_dir = os.path.abspath(self.base_zip_dir)
            os.makedirs(self.base_zip_dir, exist_ok=True)
            
            # 按日期创建子目录
            today = datetime.now().strftime("%Y%m%d")
            self.data_dir = os.path.join(self.base_data_dir, today)
            self.zip_dir = os.path.join(self.base_zip_dir, today)
            
            os.makedirs(self.data_dir, exist_ok=True)
            os.makedirs(self.zip_dir, exist_ok=True)
            
            # 尝试设置目录权限为777（最大权限）
            try:
                os.chmod(self.data_dir, 0o777)
                os.chmod(self.zip_dir, 0o777)
                self.logger.debug("已设置目录权限为777")
            except Exception as e:
                self.logger.warning(f"无法设置目录权限: {str(e)}")
            
            # 检查目录权限（只在启动时进行详细检查）
            self._check_directory_access(self.data_dir, "今日数据目录")
            self._check_directory_access(self.zip_dir, "今日压缩文件目录")
            
            self.logger.info(f"{self.module_name} 模块目录结构创建完成")
            
        except Exception as e:
            self.logger.error(f"创建目录结构时出错: {str(e)}")
            import traceback
            self.logger.debug(traceback.format_exc())
            raise
            
    def _check_directory_access(self, directory, dir_type):
        """检查目录访问权限并打印详细信息"""
        permissions = {
            "存在": os.path.exists(directory),
            "是目录": os.path.isdir(directory),
            "可读": os.access(directory, os.R_OK),
            "可写": os.access(directory, os.W_OK),
            "可执行": os.access(directory, os.X_OK)
        }
        
        # 简化日志输出，只在启动时记录
        dir_name = os.path.basename(directory) if directory != "/" else "根目录"
        parent_dir = os.path.dirname(directory)
        if dir_name == "":  # 处理路径末尾有斜杠的情况
            dir_name = os.path.basename(parent_dir)
            parent_dir = os.path.dirname(parent_dir)
        
        self.logger.info(f"{dir_type} {parent_dir}/{dir_name} 权限详情:")
        for key, value in permissions.items():
            self.logger.info(f"    - {key}: {value}")
            
        # 尝试创建测试文件以验证实际写入权限
        if not all(permissions.values()):
            try:
                # 尝试设置目录权限
                os.chmod(directory, 0o777)
                self.logger.info(f"已设置{dir_type}权限为777")
            except Exception as e:
                self.logger.error(f"无法设置{dir_type}权限: {str(e)}")
                
        # 只在DEBUG级别进行写入测试
        if self.logger.isEnabledFor(logging.DEBUG):
            try:
                test_file = os.path.join(directory, ".test_write_permission")
                with open(test_file, "w") as f:
                    f.write("test")
                os.remove(test_file)
                self.logger.debug(f"{dir_type}写入测试成功")
            except Exception as e:
                self.logger.error(f"{dir_type}写入测试失败: {str(e)}")
                import traceback
                self.logger.debug(traceback.format_exc())

    def _get_aligned_timestamp(self) -> str:
        """获取对齐到当前整点的时间戳"""
        now = datetime.now()
        # 对齐到当前整点（而不是下一个整点）
        now = now.replace(minute=0, second=0)
        return now.strftime(f"{FILE_CONFIG['date_format']}_{FILE_CONFIG['time_format']}")
        
    def _should_rotate_file(self) -> bool:
        """检查是否需要切换文件"""
        if not self.current_file or not self.last_file_time:
            self.logger.info("首次创建文件，需要切换")
            return True
        
        now = datetime.now()
        current_date = now.date()
        current_hour = now.hour
        
        last_date = self.last_file_time.date()
        last_hour = self.last_file_time.hour
        
        # 明确记录检查结果
        if current_date != last_date:
            self.logger.info(f"日期已变更: {last_date} -> {current_date}，需要切换文件")
            # 如果跨天，更新目录
            self._update_daily_directories()
            return True
        
        if current_hour != last_hour:
            self.logger.info(f"小时已变更: {last_hour} -> {current_hour}，需要切换文件")
            return True
        
        return False
        
    def _update_daily_directories(self):
        """更新日期目录"""
        try:
            # 获取当前日期（使用UTC时间避免时区问题）
            today = datetime.now().strftime("%Y%m%d")
            
            # 记录旧目录和新目录
            old_data_dir = self.data_dir if hasattr(self, 'data_dir') else "未初始化"
            old_zip_dir = self.zip_dir if hasattr(self, 'zip_dir') else "未初始化"
            
            # 设置新目录
            self.data_dir = os.path.join(self.base_data_dir, today)
            self.zip_dir = os.path.join(self.base_zip_dir, today)
            
            self.logger.info(f"更新今日数据目录: {old_data_dir} -> {self.data_dir}")
            os.makedirs(self.data_dir, exist_ok=True)
            
            self.logger.info(f"更新今日压缩文件目录: {old_zip_dir} -> {self.zip_dir}")
            os.makedirs(self.zip_dir, exist_ok=True)
            
            # 创建一个测试文件验证目录是否可写
            test_file = os.path.join(self.data_dir, ".dir_test")
            with open(test_file, "w") as f:
                f.write(f"Directory test {datetime.now()}")
            os.remove(test_file)
            
            # 检查目录权限
            self._check_directory_access(self.data_dir, "今日数据目录")
            self._check_directory_access(self.zip_dir, "今日压缩文件目录")
            
            # 更新最后一次目录更新时间
            self.last_directory_update = datetime.now()
            
            return True
        except Exception as e:
            self.logger.error(f"更新日期目录时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def _start_file_monitor(self):
        """启动文件监控线程"""
        def monitor():
            while True:
                try:
                    self._check_files()
                except Exception as e:
                    self.logger.error(f"文件监控错误: {str(e)}")
                time.sleep(300)  # 每5分钟检查一次

        threading.Thread(target=monitor, daemon=True, name=f"{self.module_name}_FileMonitor").start()
        self.logger.info("文件监控线程已启动")
        
    def _start_rotation_checker(self):
        """启动文件切换检查线程"""
        def checker():
            while True:
                try:
                    # 每10分钟检查一次
                    time.sleep(600)
                    self.force_file_rotation()
                except Exception as e:
                    self.logger.error(f"文件切换检查错误: {str(e)}")
        
        threading.Thread(target=checker, daemon=True, name=f"{self.module_name}_RotationChecker").start()
        self.logger.info("文件切换检查线程已启动")
        
    def _monitor_system_time(self):
        """监控系统时间变化，检测时间跳变"""
        last_check_time = datetime.now()
        
        def time_checker():
            nonlocal last_check_time
            while True:
                try:
                    time.sleep(60)  # 每分钟检查一次
                    current_time = datetime.now()
                    time_diff = (current_time - last_check_time).total_seconds()
                    
                    # 如果时间差异大于预期（超过2分钟），可能是时间被调整
                    if time_diff > 120 or time_diff < 0:
                        self.logger.warning(f"检测到系统时间变化: {last_check_time} -> {current_time}, 差异: {time_diff}秒")
                        # 强制更新日期目录和文件
                        self._update_daily_directories()
                        if hasattr(self, 'current_fieldnames') and self.current_fieldnames:
                            self._create_new_file(self.current_fieldnames)
                    
                    last_check_time = current_time
                except Exception as e:
                    self.logger.error(f"时间监控错误: {str(e)}")
        
        threading.Thread(target=time_checker, daemon=True, name=f"{self.module_name}_TimeMonitor").start()
        self.logger.info("系统时间监控线程已启动")
        
    def force_file_rotation(self):
        """强制切换文件，用于定期检查"""
        if not hasattr(self, 'current_fieldnames') or not self.current_fieldnames:
            self.logger.debug("没有可用的字段名，无法强制切换文件")
            return False
            
        now = datetime.now()
        last_rotation_time = self.last_file_time if self.last_file_time else datetime.min
        
        # 计算距离上次切换的时间（分钟）
        minutes_since_rotation = (now - last_rotation_time).total_seconds() / 60
        
        # 如果超过60分钟没有切换文件，强制切换
        if minutes_since_rotation > 60:
            self.logger.warning(f"已超过{minutes_since_rotation:.1f}分钟未切换文件，强制切换")
            self._create_new_file(self.current_fieldnames)
            return True
            
        # 检查日期是否变更
        if now.date() != last_rotation_time.date():
            self.logger.warning(f"检测到日期变更但未自动切换文件，强制切换")
            # 更新日期目录
            self._update_daily_directories()
            self._create_new_file(self.current_fieldnames)
            return True
            
        return False

    def _check_files(self):
        """检查文件状态"""
        try:
            # 获取所有日期目录
            if not os.path.exists(self.base_data_dir):
                self.logger.warning(f"数据基础目录不存在: {self.base_data_dir}")
                return
                
            # 遍历所有日期目录
            for date_dir in os.listdir(self.base_data_dir):
                date_path = os.path.join(self.base_data_dir, date_dir)
                if not os.path.isdir(date_path):
                    continue
                    
                self.logger.debug(f"检查日期目录: {date_path}")
                
                # 检查该日期目录下的所有CSV文件
                for file in os.listdir(date_path):
                    if not file.endswith('.csv'):
                        continue

                    file_path = os.path.join(date_path, file)
                    file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                    age_hours = (datetime.now() - file_time).total_seconds() / 3600

                    # 检查是否需要压缩
                    if age_hours >= FILE_CONFIG['compress']['compress_after_hours']:
                        priority = FILE_CONFIG['compress']['priority'].get(self.module_name, 999)
                        compression_manager.add_task(CompressionTask(
                            self.module_name,
                            file_path,
                            priority
                        ))

                    # 检查是否需要删除压缩文件
                    zip_base_dir = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][self.module_name]['zip'])
                    zip_date_dir = os.path.join(zip_base_dir, date_dir)
                    zip_file = os.path.join(zip_date_dir, file + '.gz')
                    
                    if os.path.exists(zip_file):
                        zip_time = datetime.fromtimestamp(os.path.getctime(zip_file))
                        zip_age_days = (datetime.now() - zip_time).days
                        if zip_age_days >= FILE_CONFIG['compress']['delete_after_days']:
                            try:
                                os.remove(zip_file)
                                self.logger.info(f"已删除过期压缩文件: {zip_file}")
                            except Exception as e:
                                self.logger.error(f"删除压缩文件失败: {str(e)}")

        except Exception as e:
            self.logger.error(f"检查文件状态时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def write_data(self, data: Dict, fieldnames: List[str]) -> bool:
        """写入数据到CSV文件"""
        try:
            # 保存字段名，用于可能的强制文件切换
            self.current_fieldnames = fieldnames
            
            # 添加日期边界检测
            now = datetime.now()
            if self.last_file_time and now.date() != self.last_file_time.date():
                self.logger.warning(f"检测到日期边界: {self.last_file_time.date()} -> {now.date()}")
                self._update_daily_directories()
                self._create_new_file(fieldnames)
            
            # 原有的文件切换检查
            elif self._should_rotate_file():
                self._create_new_file(fieldnames)

            # 写入数据
            with open(self.current_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writerow(data)
                self.current_line_count += 1
                return True

        except Exception as e:
            self.logger.error(f"写入数据失败: {str(e)}")
            return False

    def _create_new_file(self, fieldnames: List[str]) -> bool:
        """创建新的CSV文件"""
        try:
            timestamp = self._get_aligned_timestamp()
            filename = FILE_CONFIG['filename_format'].format(
                module=self.module_name,
                sampling_rate=self.sampling_rate,
                timestamp=timestamp
            )
            
            self.current_file = os.path.join(self.data_dir, filename)
            self.last_file_time = datetime.now()
            self.current_line_count = 0
            
            # 创建文件并写入表头
            with open(self.current_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
            
            self.logger.info(f"创建新文件: {self.current_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"创建新文件失败: {str(e)}")
            return False

    def manage_old_files(self):
        """管理旧文件（压缩和删除）"""
        try:
            self.logger.info("开始管理旧文件...")
            current_time = datetime.now()
            compress_after_hours = FILE_CONFIG['compress']['compress_after_hours']
            delete_after_days = FILE_CONFIG['compress']['delete_after_days']
            
            # 检查所有日期目录
            if not os.path.exists(self.base_data_dir):
                self.logger.warning(f"数据基础目录不存在: {self.base_data_dir}")
                return
                
            # 遍历所有日期目录
            for date_dir in os.listdir(self.base_data_dir):
                date_path = os.path.join(self.base_data_dir, date_dir)
                if not os.path.isdir(date_path):
                    continue
                    
                self.logger.info(f"检查日期目录: {date_path}")
                
                # 检查该日期目录下的所有CSV文件
                for file in os.listdir(date_path):
                    if not file.endswith('.csv'):
                        continue
                        
                    file_path = os.path.join(date_path, file)
                    file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                    age_hours = (current_time - file_time).total_seconds() / 3600
                    
                    # 检查是否需要压缩
                    if age_hours >= compress_after_hours:
                        self.logger.info(f"文件 {file} 已超过 {compress_after_hours} 小时，准备压缩")
                        priority = FILE_CONFIG['compress']['priority'].get(self.module_name, 999)
                        compression_manager.add_task(CompressionTask(
                            self.module_name,
                            file_path,
                            priority
                        ))
            
            # 检查所有日期的压缩文件目录
            if not os.path.exists(self.base_zip_dir):
                self.logger.warning(f"压缩文件基础目录不存在: {self.base_zip_dir}")
                return
                
            # 遍历所有日期目录
            for date_dir in os.listdir(self.base_zip_dir):
                zip_date_path = os.path.join(self.base_zip_dir, date_dir)
                if not os.path.isdir(zip_date_path):
                    continue
                    
                self.logger.info(f"检查压缩文件目录: {zip_date_path}")
                
                # 检查该日期目录下的所有压缩文件
                for file in os.listdir(zip_date_path):
                    if not file.endswith('.gz'):
                        continue
                        
                    file_path = os.path.join(zip_date_path, file)
                    file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                    age_days = (current_time - file_time).days
                    
                    # 检查是否需要删除
                    if age_days >= delete_after_days:
                        try:
                            self.logger.info(f"文件 {file} 已超过 {delete_after_days} 天，准备删除")
                            os.remove(file_path)
                            self.logger.info(f"已删除过期压缩文件: {file}")
                        except Exception as e:
                            self.logger.error(f"删除压缩文件失败: {str(e)}")
            
            # 管理日志文件
            self.manage_log_files(current_time)
            
            self.logger.info("旧文件管理完成")
            
        except Exception as e:
            self.logger.error(f"管理旧文件时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            
    def manage_log_files(self, current_time=None):
        """管理日志文件（压缩和删除）"""
        try:
            if current_time is None:
                current_time = datetime.now()
                
            if not FILE_CONFIG.get('logs', {}).get('enabled', False):
                self.logger.debug("日志文件管理未启用")
                return
                
            # 主日志目录
            main_logs_dir = FILE_CONFIG['logs']['base_dir']
            
            # 收集所有日志目录
            log_dirs = [main_logs_dir]
            
            # 添加模块特定的日志目录
            for module_name in FILE_CONFIG['module_dirs'].keys():
                # 检查模块目录下的log子目录（注意是单数形式）
                module_dir = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][module_name]['data'])
                module_dir = os.path.dirname(module_dir)  # 获取模块根目录
                
                # 检查log目录（单数形式）
                module_log_dir = os.path.join(module_dir, 'log')
                if os.path.exists(module_log_dir) and os.path.isdir(module_log_dir):
                    log_dirs.append(module_log_dir)
                    
                # 也检查logs目录（复数形式，以防两种形式都存在）
                module_logs_dir = os.path.join(module_dir, 'logs')
                if os.path.exists(module_logs_dir) and os.path.isdir(module_logs_dir):
                    log_dirs.append(module_logs_dir)
            
            compress_after_hours = FILE_CONFIG['logs']['compress_after_hours']
            delete_after_days = FILE_CONFIG['logs']['delete_after_days']
            delete_source = FILE_CONFIG['logs']['delete_source']
            
            self.logger.info(f"开始管理日志文件，共 {len(log_dirs)} 个日志目录...")
            
            # 处理每个日志目录
            for logs_base_dir in log_dirs:
                if not os.path.exists(logs_base_dir):
                    self.logger.warning(f"日志目录不存在: {logs_base_dir}")
                    continue
                    
                self.logger.info(f"处理日志目录: {logs_base_dir}")
                
                # 创建日志压缩目录
                logs_zip_dir = os.path.join(logs_base_dir, 'zip')
                os.makedirs(logs_zip_dir, exist_ok=True)
                
                # 遍历日志目录中的所有日期子目录
                for item in os.listdir(logs_base_dir):
                    date_path = os.path.join(logs_base_dir, item)
                    
                    # 如果是日期目录，处理其中的日志文件
                    if os.path.isdir(date_path) and item != 'zip':
                        # 确保对应的压缩目录存在
                        zip_date_dir = os.path.join(logs_zip_dir, item)
                        os.makedirs(zip_date_dir, exist_ok=True)
                        
                        self.logger.info(f"检查日志日期目录: {date_path}")
                        
                        # 处理该日期目录下的所有日志文件
                        self._process_log_files(date_path, zip_date_dir, compress_after_hours, delete_source)
                    # 如果是日志文件（直接位于日志目录下）
                    elif os.path.isfile(date_path) and date_path.endswith('.log'):
                        file = item
                        file_path = date_path
                        file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                        age_hours = (current_time - file_time).total_seconds() / 3600
                        
                        # 检查是否需要压缩
                        if age_hours >= compress_after_hours:
                            self.logger.info(f"日志文件 {file} 已超过 {compress_after_hours} 小时，准备压缩")
                            
                            # 压缩文件路径
                            compressed_path = os.path.join(logs_zip_dir, file + '.gz')
                            
                            # 压缩文件
                            self._compress_log_file(file_path, compressed_path, delete_source)
                
                # 检查压缩日志文件是否需要删除
                self._check_old_compressed_logs(logs_zip_dir, delete_after_days, current_time)
                    
            self.logger.info("日志文件管理完成")
            
        except Exception as e:
            self.logger.error(f"管理日志文件时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            
    def _process_log_files(self, log_dir, zip_dir, compress_after_hours, delete_source):
        """处理指定目录中的日志文件"""
        try:
            current_time = datetime.now()
            
            # 处理该目录下的所有日志文件
            for file in os.listdir(log_dir):
                if not file.endswith('.log'):
                    continue
                    
                file_path = os.path.join(log_dir, file)
                file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                age_hours = (current_time - file_time).total_seconds() / 3600
                
                # 检查是否需要压缩
                if age_hours >= compress_after_hours:
                    self.logger.info(f"日志文件 {file} 已超过 {compress_after_hours} 小时，准备压缩")
                    
                    # 压缩文件路径
                    compressed_path = os.path.join(zip_dir, file + '.gz')
                    
                    # 压缩文件
                    self._compress_log_file(file_path, compressed_path, delete_source)
                    
        except Exception as e:
            self.logger.error(f"处理日志文件时出错: {str(e)}")
            
    def _compress_log_file(self, file_path, compressed_path, delete_source):
        """压缩单个日志文件"""
        try:
            with open(file_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb', compresslevel=COMPRESSION_CONFIG['level']) as f_out:
                    shutil.copyfileobj(f_in, f_out)
                    
            # 验证压缩文件
            if os.path.exists(compressed_path) and os.path.getsize(compressed_path) > 0:
                self.logger.info(f"日志文件压缩成功: {compressed_path}")
                
                # 如果配置为压缩后删除源文件
                if delete_source:
                    try:
                        os.remove(file_path)
                        self.logger.info(f"已删除原始日志文件: {file_path}")
                    except Exception as e:
                        self.logger.error(f"删除原始日志文件失败: {str(e)}")
            else:
                self.logger.error(f"日志文件压缩失败: {compressed_path}")
                
        except Exception as e:
            self.logger.error(f"压缩日志文件时出错: {str(e)}")
            
    def _check_old_compressed_logs(self, logs_zip_dir, delete_after_days, current_time=None):
        """检查并删除过期的压缩日志文件"""
        try:
            if current_time is None:
                current_time = datetime.now()
                
            if not os.path.exists(logs_zip_dir):
                return
                
            # 遍历压缩目录
            for item in os.listdir(logs_zip_dir):
                item_path = os.path.join(logs_zip_dir, item)
                
                # 如果是目录，遍历其中的压缩文件
                if os.path.isdir(item_path):
                    for file in os.listdir(item_path):
                        if not (file.endswith('.log.gz') or file.endswith('.gz')):
                            continue
                            
                        file_path = os.path.join(item_path, file)
                        self._check_and_delete_old_log(file_path, delete_after_days, current_time)
                
                # 如果是压缩文件
                elif os.path.isfile(item_path) and (item_path.endswith('.log.gz') or item_path.endswith('.gz')):
                    self._check_and_delete_old_log(item_path, delete_after_days, current_time)
                    
        except Exception as e:
            self.logger.error(f"检查压缩日志文件时出错: {str(e)}")
            
    def _check_and_delete_old_log(self, file_path, delete_after_days, current_time):
        """检查并删除单个过期的压缩日志文件"""
        try:
            file_time = datetime.fromtimestamp(os.path.getctime(file_path))
            age_days = (current_time - file_time).days
            
            # 检查是否需要删除
            if age_days >= delete_after_days:
                file = os.path.basename(file_path)
                try:
                    self.logger.info(f"压缩日志文件 {file} 已超过 {delete_after_days} 天，准备删除")
                    os.remove(file_path)
                    self.logger.info(f"已删除过期压缩日志文件: {file}")
                except Exception as e:
                    self.logger.error(f"删除压缩日志文件失败: {str(e)}")
        except Exception as e:
            self.logger.error(f"检查日志文件时间时出错: {str(e)}")