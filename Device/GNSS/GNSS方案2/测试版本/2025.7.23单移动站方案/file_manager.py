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

# 导入采样率和目录配置
try:
    from Config_Ntrip import (SAMPLING_RATE, NTRIP_DIR, CSV_DIR, ZIP_DIR, 
                             CSV_RAW_DIR, CSV_RTK_DIR, CSV_SMOOTH_DIR, 
                             ZIP_RAW_DIR, ZIP_RTK_DIR, ZIP_SMOOTH_DIR, 
                             LOG_DIR, ZIP_LOG_DIR)
except ImportError:
    # 如果导入失败，使用默认值
    SAMPLING_RATE = 10.0
    # 基础目录
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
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
    'ntrip_raw': SAMPLING_RATE,  # 原始数据使用相同的采样率
    'ntrip_smoothed': SAMPLING_RATE,  # 平滑数据使用相同的采样率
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
            'zip': os.path.join('Temperature', 'zip', 'csv')
        },
        'wind': {
            'data': os.path.join('Wind', 'csv'),
            'zip': os.path.join('Wind', 'zip')
        },
        'logs': {
            'data': os.path.relpath(LOG_DIR, DATA_DIR),
            'zip': os.path.relpath(ZIP_LOG_DIR, DATA_DIR)
        },
        'ntrip_logs': {
            'data': os.path.join('logs'),
            'zip': os.path.join('logs', 'zip')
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
            'gnss_net': 6,
            'logs': 10             # 日志文件压缩优先级最低
        },
        # 错峰延迟（分钟）
        'stagger_delay': {
            'ntrip': 0,
            'ntrip_raw': 0,
            'ntrip_rtk': 0,
            'ntrip_smoothed': 0,
            'temperature': 5,
            'wind': 10,
            'rover': 15,
            'subscriber': 20,
            'gnss_net': 25,
            'logs': 30             # 日志文件延迟最长
        }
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
        self.setup_logging()
        self.setup_directories()
        self._start_file_monitor()
        
        # 添加日志文件管理
        self.log_compress_interval = 3600  # 每小时检查一次日志文件压缩
        self.last_log_compress_check = time.time()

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
        """获取对齐的时间戳，格式为YYYYMMDD_HHMMSS"""
        now = datetime.now()
        # 使用当前日期和对齐到整点的时间
        date_str = now.strftime("%Y%m%d")
        
        # 对齐到下一个整点小时
        if now.minute != 0 or now.second != 0:
            aligned_hour = now.hour
            if now.minute > 30:  # 如果超过半小时，对齐到下一个小时
                aligned_hour = (now.hour + 1) % 24
            aligned_time = f"{aligned_hour:02d}0000"
        else:
            aligned_time = now.strftime("%H%M%S")
            
        return f"{date_str}_{aligned_time}"
        
    def _should_rotate_file(self) -> bool:
        """检查是否需要切换文件"""
        if not self.current_file or not self.last_file_time:
            return True
        
        now = datetime.now()
        # 如果跨过整点或者跨天，需要切换文件
        if now.hour != self.last_file_time.hour or now.date() != self.last_file_time.date():
            # 如果跨天，需要更新目录
            if now.date() != self.last_file_time.date():
                self._update_daily_directories()
            return True
        
        return False
        
    def _update_daily_directories(self):
        """更新日期目录"""
        try:
            today = datetime.now().strftime("%Y%m%d")
            self.data_dir = os.path.join(self.base_data_dir, today)
            self.zip_dir = os.path.join(self.base_zip_dir, today)
            
            self.logger.info(f"更新今日数据目录: {self.data_dir}")
            os.makedirs(self.data_dir, exist_ok=True)
            
            self.logger.info(f"更新今日压缩文件目录: {self.zip_dir}")
            os.makedirs(self.zip_dir, exist_ok=True)
            
            # 检查目录权限
            self._check_directory_access(self.data_dir, "今日数据目录")
            self._check_directory_access(self.zip_dir, "今日压缩文件目录")
        except Exception as e:
            self.logger.error(f"更新日期目录时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _start_file_monitor(self):
        """启动文件监控线程"""
        def monitor():
            while True:
                try:
                    self._check_files()
                except Exception as e:
                    self.logger.error(f"文件监控错误: {str(e)}")
                time.sleep(300)  # 每5分钟检查一次

        threading.Thread(target=monitor, daemon=True).start()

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
            
            # 检查日志文件
            self._check_log_files()

        except Exception as e:
            self.logger.error(f"检查文件状态时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            
    def _check_log_files(self):
        """检查日志文件状态，进行压缩和清理"""
        try:
            # 检查是否需要进行日志压缩
            current_time = time.time()
            if current_time - self.last_log_compress_check < self.log_compress_interval:
                return
                
            self.last_log_compress_check = current_time
            self.logger.debug("检查日志文件压缩...")
            
            # 获取日志基础目录
            log_base_dir = os.path.join(BASE_DIR, 'logs')
            if not os.path.exists(log_base_dir):
                return
                
            # 遍历所有日期目录
            for date_dir in os.listdir(log_base_dir):
                date_path = os.path.join(log_base_dir, date_dir)
                if not os.path.isdir(date_path):
                    continue
                
                # 创建对应的压缩目录
                log_zip_dir = os.path.join(log_base_dir, 'zip', date_dir)
                os.makedirs(log_zip_dir, exist_ok=True)
                
                # 检查该日期目录下的所有日志文件
                for file in os.listdir(date_path):
                    if not file.endswith('.log'):
                        continue
                        
                    file_path = os.path.join(date_path, file)
                    file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                    age_hours = (datetime.now() - file_time).total_seconds() / 3600
                    
                    # 检查是否需要压缩
                    if age_hours >= FILE_CONFIG['compress']['compress_after_hours']:
                        self.logger.debug(f"添加日志文件压缩任务: {file_path}")
                        compression_manager.add_task(CompressionTask(
                            "logs",
                            file_path,
                            100  # 日志文件压缩优先级较低
                        ))
                        
                    # 检查是否需要删除压缩文件
                    zip_file = os.path.join(log_zip_dir, file + '.gz')
                    if os.path.exists(zip_file):
                        zip_time = datetime.fromtimestamp(os.path.getctime(zip_file))
                        zip_age_days = (datetime.now() - zip_time).days
                        if zip_age_days >= FILE_CONFIG['compress']['delete_after_days']:
                            try:
                                os.remove(zip_file)
                                self.logger.debug(f"已删除过期日志压缩文件: {zip_file}")
                            except Exception as e:
                                self.logger.error(f"删除日志压缩文件失败: {str(e)}")
                                
        except Exception as e:
            self.logger.error(f"检查日志文件状态时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def write_data(self, data: Dict, fieldnames: List[str]) -> bool:
        """写入数据到CSV文件"""
        try:
            # 检查是否需要切换文件
            if self._should_rotate_file():
                self._create_new_file(fieldnames)
            
            # 如果当前文件不存在，创建新文件
            if not self.current_file or not os.path.exists(self.current_file):
                self._create_new_file(fieldnames)
            
            # 检查当前文件的字段是否与要写入的字段匹配
            current_fieldnames = []
            try:
                with open(self.current_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    current_fieldnames = next(reader)  # 读取第一行（表头）
            except Exception as e:
                self.logger.error(f"读取当前文件字段失败: {str(e)}")
                # 如果读取失败，创建新文件
                self._create_new_file(fieldnames)
                current_fieldnames = fieldnames
            
            # 检查字段是否匹配
            if set(current_fieldnames) != set(fieldnames):
                self.logger.warning(f"当前文件 {self.current_file} 的字段与新字段不匹配，创建新文件")
                self._create_new_file(fieldnames)
            
            # 确保数据字典中的字段都在fieldnames中
            data_copy = {}
            for key in fieldnames:
                if key in data:
                    data_copy[key] = data[key]
            
            # 检查数据字典中是否有不在fieldnames中的字段
            extra_fields = set(data.keys()) - set(fieldnames)
            if extra_fields:
                self.logger.warning(f"数据包含额外字段 {extra_fields}，这些字段将被忽略")
            
            # 写入数据
            with open(self.current_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writerow(data_copy)
                self.current_line_count += 1
                return True

        except Exception as e:
            self.logger.error(f"写入数据失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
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
            
            # 检查文件是否已存在
            file_exists = os.path.exists(self.current_file)
            
            if file_exists:
                # 检查现有文件的字段是否与新字段匹配
                try:
                    with open(self.current_file, 'r', newline='', encoding='utf-8') as f:
                        reader = csv.reader(f)
                        existing_fieldnames = next(reader)  # 读取第一行（表头）
                        
                        # 检查字段是否匹配
                        if set(existing_fieldnames) != set(fieldnames):
                            self.logger.warning(f"文件 {self.current_file} 的字段与新字段不匹配，创建新文件")
                            
                            # 使用当前时间创建新文件名
                            current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
                            filename = FILE_CONFIG['filename_format'].format(
                                module=self.module_name,
                                sampling_rate=self.sampling_rate,
                                timestamp=current_time
                            )
                            self.current_file = os.path.join(self.data_dir, filename)
                            file_exists = False
                except Exception as e:
                    self.logger.error(f"检查现有文件字段时出错: {str(e)}")
                    # 创建新文件以确保安全
                    file_exists = False
            
            # 如果文件不存在或需要创建新文件，写入表头
            if not file_exists:
                with open(self.current_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                
                self.logger.info(f"创建新文件: {self.current_file}")
            else:
                self.logger.info(f"使用现有文件: {self.current_file}")
                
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
            
            self.logger.info("旧文件管理完成")
            
        except Exception as e:
            self.logger.error(f"管理旧文件时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())