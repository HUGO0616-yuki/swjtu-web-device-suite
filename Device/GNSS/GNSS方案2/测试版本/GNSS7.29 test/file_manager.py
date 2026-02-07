import os
import csv
import time
import logging
import shutil
import zipfile
from datetime import datetime, timedelta
from Config_RTK import ROVER_DATA_DIR, ROVER_LOG_DIR, BASE_LOG_DIR

class FileManager:
    def __init__(self, station_type='rover'):
        """初始化文件管理器
        
        Args:
            station_type: 'rover' 或 'base'，指定站点类型
        """
        self.station_type = station_type
        self.setup_logging()
        
        # 设置目录
        if station_type == 'rover':
            self.data_dir = ROVER_DATA_DIR
            self.log_dir = ROVER_LOG_DIR
        else:
            self.log_dir = BASE_LOG_DIR
            self.data_dir = None
        
        # 确保目录存在
        os.makedirs(self.log_dir, exist_ok=True)
        if self.data_dir:
            os.makedirs(self.data_dir, exist_ok=True)
        
        # 当前CSV文件
        self.current_csv_file = None
        self.csv_writer = None
        self.csv_file_obj = None
        self.last_file_rotation = time.time()
        self.file_rotation_interval = 3600  # 每小时轮换文件
        
        # 初始化CSV文件
        if self.data_dir:
            self._setup_new_csv_file()
    
    def setup_logging(self):
        """设置日志记录"""
        self.logger = logging.getLogger(f"{self.station_type}_file_manager")
        self.logger.setLevel(logging.INFO)
        
        # 创建控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        ))
        self.logger.addHandler(console_handler)
        
        # 创建文件处理器
        log_file = self._get_new_filename(extension='log', directory=self.log_dir)
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        ))
        self.logger.addHandler(file_handler)
    
    def _get_new_filename(self, extension='csv', directory=None):
        """生成新文件名
        
        Args:
            extension: 文件扩展名
            directory: 目录路径
            
        Returns:
            完整的文件路径
        """
        if directory is None:
            directory = self.data_dir if extension == 'csv' else self.log_dir
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.station_type}_{timestamp}.{extension}"
        return os.path.join(directory, filename)
    
    def _setup_new_csv_file(self):
        """设置新的CSV文件"""
        try:
            # 关闭之前的文件
            if self.csv_file_obj:
                self.csv_file_obj.close()
            
            # 创建新文件
            self.current_csv_file = self._get_new_filename()
            self.csv_file_obj = open(self.current_csv_file, 'w', newline='')
            self.csv_writer = None  # 将在第一次写入时初始化
            self.last_file_rotation = time.time()
            
            self.logger.info(f"创建新CSV文件: {self.current_csv_file}")
            return True
        except Exception as e:
            self.logger.error(f"创建CSV文件时出错: {str(e)}")
            return False
    
    def write_data(self, data_dict, fieldnames=None):
        """将数据写入CSV文件
        
        Args:
            data_dict: 包含数据的字典
            fieldnames: CSV列名列表
            
        Returns:
            是否成功写入
        """
        try:
            # 检查是否需要轮换文件
            current_time = time.time()
            if current_time - self.last_file_rotation > self.file_rotation_interval:
                self._setup_new_csv_file()
            
            # 初始化CSV writer
            if self.csv_writer is None:
                if fieldnames is None:
                    fieldnames = list(data_dict.keys())
                self.csv_writer = csv.DictWriter(self.csv_file_obj, fieldnames=fieldnames)
                self.csv_writer.writeheader()
            
            # 写入数据
            self.csv_writer.writerow(data_dict)
            self.csv_file_obj.flush()  # 确保数据写入磁盘
            return True
        except Exception as e:
            self.logger.error(f"写入CSV数据时出错: {str(e)}")
            return False
    
    def compress_old_files(self, max_age_days=1):
        """压缩旧文件
        
        Args:
            max_age_days: 文件最大保留天数
            
        Returns:
            压缩的文件数量
        """
        if not self.data_dir:
            return 0
            
        try:
            compressed_count = 0
            cutoff_time = time.time() - (max_age_days * 86400)
            
            # 查找旧文件
            for filename in os.listdir(self.data_dir):
                if not filename.endswith('.csv'):
                    continue
                    
                file_path = os.path.join(self.data_dir, filename)
                if os.path.getmtime(file_path) < cutoff_time:
                    # 压缩文件
                    zip_path = file_path.replace('.csv', '.zip')
                    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                        zipf.write(file_path, os.path.basename(file_path))
                    
                    # 删除原始文件
                    os.remove(file_path)
                    compressed_count += 1
                    self.logger.info(f"已压缩文件: {filename}")
            
            return compressed_count
        except Exception as e:
            self.logger.error(f"压缩旧文件时出错: {str(e)}")
            return 0
    
    def manage_old_files(self):
        """管理旧文件（压缩和清理）"""
        self.compress_old_files()
    
    def cleanup(self):
        """清理资源"""
        if self.csv_file_obj:
            self.csv_file_obj.close()
            self.csv_file_obj = None
            self.csv_writer = None 