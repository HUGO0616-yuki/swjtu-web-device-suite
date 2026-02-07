"""
简单文件写入器 - 用于直接写入CSV文件，替代复杂的批处理机制
支持分时段写入和自动压缩
"""
import os
import csv
import logging
import gzip
import shutil
from datetime import datetime
import threading
import time

class SimpleFileWriter:
    """简单文件写入器类"""
    
    # 定义时间段常量
    TIME_SEGMENTS = [
        (0, 6),   # 0-6点
        (6, 12),  # 6-12点
        (12, 18), # 12-18点
        (18, 24)  # 18-24点
    ]
    
    def __init__(self, subscriber_id):
        """
        初始化简单文件写入器
        
        Args:
            subscriber_id: 订阅者ID，用于区分不同的数据流
        """
        # 设置基本属性
        self.subscriber_id = subscriber_id
        self.lock = threading.Lock()
        self.logger = logging.getLogger(f"simple_writer_{subscriber_id}")
        
        # 设置数据目录
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.project_root = os.path.dirname(self.base_dir)
        self.data_dir = os.path.join(self.project_root, 'data', subscriber_id)
        
        # 当前文件相关属性
        self.current_file = None
        self.current_date = None
        self.current_time_segment = None
        self.fieldnames = None
        self.last_write_time = None
        
        # 初始化目录结构
        self._init_directory_structure()
        
    def _init_directory_structure(self):
        """初始化目录结构，创建必要的子目录"""
        try:
            # 确保主数据目录存在
            os.makedirs(self.data_dir, exist_ok=True)
            self.logger.info(f"数据目录已创建: {self.data_dir}")
            
            # 获取当前日期
            current_date = datetime.now().strftime('%Y%m%d')
            date_dir = os.path.join(self.data_dir, current_date)
            
            # 创建日期目录
            os.makedirs(date_dir, exist_ok=True)
            
            # 创建CSV和ZIP子目录
            csv_dir = os.path.join(date_dir, 'csv')
            zip_dir = os.path.join(date_dir, 'zip')
            os.makedirs(csv_dir, exist_ok=True)
            os.makedirs(zip_dir, exist_ok=True)
            
            self.logger.info(f"目录结构已初始化: {csv_dir}, {zip_dir}")
            
        except Exception as e:
            self.logger.error(f"初始化目录结构失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
    
    def _get_time_segment(self, hour=None):
        """
        获取当前时间所属的时间段
        
        Args:
            hour: 小时数，如果为None则使用当前时间
            
        Returns:
            tuple: 时间段的起始和结束小时
        """
        if hour is None:
            hour = datetime.now().hour
            
        for segment in self.TIME_SEGMENTS:
            start_hour, end_hour = segment
            if start_hour <= hour < end_hour:
                return segment
                
        # 默认返回最后一个时间段
        return self.TIME_SEGMENTS[-1]
    
    def _get_segment_name(self, segment):
        """
        获取时间段的名称
        
        Args:
            segment: 时间段元组 (start_hour, end_hour)
            
        Returns:
            str: 时间段名称，如 "00-06"
        """
        start_hour, end_hour = segment
        return f"{start_hour:02d}-{end_hour:02d}"
    
    def _check_and_compress_old_files(self):
        """检查并压缩旧文件"""
        try:
            # 检查所有日期目录
            for date_dir_name in os.listdir(self.data_dir):
                date_dir_path = os.path.join(self.data_dir, date_dir_name)
                
                # 跳过非目录
                if not os.path.isdir(date_dir_path):
                    continue
                    
                # 检查是否有csv子目录
                csv_dir = os.path.join(date_dir_path, 'csv')
                zip_dir = os.path.join(date_dir_path, 'zip')
                
                if not os.path.exists(csv_dir):
                    continue
                    
                # 确保zip目录存在
                os.makedirs(zip_dir, exist_ok=True)
                
                # 检查csv目录中的文件
                for csv_file in os.listdir(csv_dir):
                    if not csv_file.endswith('.csv'):
                        continue
                        
                    csv_path = os.path.join(csv_dir, csv_file)
                    
                    # 获取文件的最后修改时间
                    last_modified = os.path.getmtime(csv_path)
                    current_time = time.time()
                    
                    # 如果文件最后修改时间超过6小时，则压缩
                    if current_time - last_modified > 6 * 3600:  # 6小时 = 6 * 3600秒
                        # 压缩文件名
                        zip_filename = csv_file.replace('.csv', '.gz')
                        zip_path = os.path.join(zip_dir, zip_filename)
                        
                        # 压缩文件
                        with open(csv_path, 'rb') as f_in:
                            with gzip.open(zip_path, 'wb') as f_out:
                                shutil.copyfileobj(f_in, f_out)
                        
                        # 检查压缩文件是否成功创建
                        if os.path.exists(zip_path) and os.path.getsize(zip_path) > 0:
                            # 删除原始文件
                            os.remove(csv_path)
                            self.logger.info(f"已压缩文件: {csv_path} -> {zip_path}")
                        else:
                            self.logger.error(f"压缩文件失败: {csv_path}")
                            
        except Exception as e:
            self.logger.error(f"检查并压缩旧文件失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
    
    def write_data(self, data, fieldnames=None):
        """
        写入数据到CSV文件
        
        Args:
            data: 要写入的数据字典
            fieldnames: 字段名列表，如果为None则使用data的keys
            
        Returns:
            bool: 成功返回True，失败返回False
        """
        try:
            with self.lock:
                # 如果没有提供字段名，使用数据的键
                if fieldnames is None:
                    fieldnames = list(data.keys())
                
                # 保存字段名，用于后续写入
                self.fieldnames = fieldnames
                
                # 获取当前日期和时间段
                now = datetime.now()
                current_date = now.strftime('%Y%m%d')
                current_time_segment = self._get_time_segment(now.hour)
                
                # 检查是否需要创建新文件
                if (self.current_date != current_date or 
                    self.current_time_segment != current_time_segment or 
                    self.current_file is None):
                    
                    # 如果日期变了，初始化新的目录结构
                    if self.current_date != current_date:
                        self.current_date = current_date
                        self._init_directory_structure()
                    
                    self.current_time_segment = current_time_segment
                    self._create_new_file()
                
                # 创建一个新字典，只包含fieldnames中的字段
                row_data = {}
                for field in self.fieldnames:
                    row_data[field] = data.get(field, '')
                
                # 写入数据
                with open(self.current_file, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=self.fieldnames)
                    writer.writerow(row_data)
                
                # 更新最后写入时间
                self.last_write_time = time.time()
                
                # 定期检查并压缩旧文件
                if self.last_write_time % 60 < 1:  # 大约每分钟检查一次
                    self._check_and_compress_old_files()
                
                self.logger.info(f"数据已写入: {self.current_file}")
                return True
                
        except Exception as e:
            self.logger.error(f"写入数据失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False
    
    def _create_new_file(self):
        """创建新的CSV文件"""
        try:
            # 获取日期目录
            date_dir = os.path.join(self.data_dir, self.current_date)
            
            # 获取CSV子目录
            csv_dir = os.path.join(date_dir, 'csv')
            os.makedirs(csv_dir, exist_ok=True)
            
            # 获取时间段名称
            segment_name = self._get_segment_name(self.current_time_segment)
            
            # 生成文件名，使用时间段作为文件名的一部分
            timestamp = datetime.now().strftime('%H%M%S')
            filename = f"{self.subscriber_id}_{self.current_date}_{segment_name}_{timestamp}.csv"
            
            # 完整文件路径
            self.current_file = os.path.join(csv_dir, filename)
            self.logger.info(f"创建新文件: {self.current_file}")
            
            # 创建文件并写入表头
            if self.fieldnames:
                with open(self.current_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=self.fieldnames)
                    writer.writeheader()
            
            return True
            
        except Exception as e:
            self.logger.error(f"创建新文件失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False
    
    def get_current_file(self):
        """获取当前文件路径"""
        return self.current_file
        
    def get_data_dir(self):
        """获取数据目录"""
        return self.data_dir
