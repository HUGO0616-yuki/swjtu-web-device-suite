"""
文件管理模块 - 管理GNSS数据的文件存储
负责CSV文件创建、写入和归档
"""

import os
import csv
import time
import shutil
import logging
import datetime
import threading
import gzip
from typing import Dict, Any, List, Optional, Set, Union

class FileManager:
    """文件管理类，处理数据的存储与归档"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化文件管理器
        
        Args:
            config: 配置参数
        """
        self.logger = logging.getLogger("FileManager")
        self.config = config or {}
        
        # 文件路径配置
        self.base_dir = self.config.get('base_dir', '.')
        self.data_dir = os.path.join(self.base_dir, self.config.get('data_dir', 'data'))
        self.archive_dir = os.path.join(self.data_dir, 'archive')
        
        # CSV配置
        csv_config = self.config.get('csv', {})
        self.csv_filename_prefix = csv_config.get('filename_prefix', 'gnss_data_')
        self.csv_extension = csv_config.get('extension', '.csv')
        self.csv_separator = csv_config.get('separator', ',')
        self.csv_encoding = csv_config.get('encoding', 'utf-8')
        self.csv_newline = csv_config.get('newline', '')
        
        # 默认字段名
        self.default_fieldnames = csv_config.get('fieldnames', [
            'timestamp', 'latitude', 'longitude', 'altitude', 
            'fix_quality', 'satellites', 'hdop', 'speed', 'course'
        ])
        
        # 文件轮换配置
        self.rotation_interval = self.config.get('rotation_interval', 'daily')  # 'daily', 'hourly', 'none'
        self.max_file_size = self.config.get('max_file_size', 100 * 1024 * 1024)  # 最大文件大小（字节）
        self.archive_days = self.config.get('archive_days', 30)  # 归档保留天数
        self.compress_archives = self.config.get('compress_archives', True)  # 是否压缩归档
        
        # 内部状态
        self.current_files = {}  # 文件句柄字典 {source_id: {'file': file_handle, 'writer': csv_writer, 'filename': filename}}
        self.file_sizes = {}  # 文件大小字典 {filename: size}
        self.last_rotation_check = 0
        self.rotation_check_interval = 3600  # 每小时检查一次文件轮换
        
        # 字段名缓存
        self.fieldnames = {}  # {source_id: [字段名列表]}
        
        # 线程安全
        self.file_lock = threading.RLock()
        
        # 确保目录存在
        self._ensure_directories()
        
        # 执行首次归档检查
        self._check_old_files()
        
        self.logger.info(f"文件管理器初始化完成，数据目录: {self.data_dir}")
    
    def _ensure_directories(self):
        """确保必要的目录存在"""
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            os.makedirs(self.archive_dir, exist_ok=True)
            self.logger.debug(f"已确保目录存在: {self.data_dir}, {self.archive_dir}")
        except Exception as e:
            self.logger.error(f"创建目录失败: {str(e)}")
    
    def _get_current_filename(self, source_id: str) -> str:
        """
        获取当前CSV文件名
        
        Args:
            source_id: 数据源ID
            
        Returns:
            str: 当前CSV文件的完整路径
        """
        now = datetime.datetime.now()
        
        # 根据轮换间隔生成文件名
        if self.rotation_interval == 'hourly':
            date_str = now.strftime('%Y%m%d_%H')
        elif self.rotation_interval == 'none':
            date_str = 'continuous'
        else:  # 默认为daily
            date_str = now.strftime('%Y%m%d')
            
        filename = f"{self.csv_filename_prefix}{source_id}_{date_str}{self.csv_extension}"
        return os.path.join(self.data_dir, filename)
    
    def _open_file(self, source_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        打开CSV文件并创建写入器
        
        Args:
            source_id: 数据源ID
            data: 样本数据，用于确定字段名
            
        Returns:
            dict: 包含文件句柄、CSV写入器和文件名的字典
        """
        filename = self._get_current_filename(source_id)
        file_exists = os.path.exists(filename)
        
        # 确定字段名
        if source_id not in self.fieldnames:
            fieldnames = data.keys() if data else self.default_fieldnames
            self.fieldnames[source_id] = list(fieldnames)
        
        # 打开文件
        file = open(filename, 'a', newline=self.csv_newline, encoding=self.csv_encoding)
        
        # 创建CSV写入器
        writer = csv.DictWriter(
            file, 
            fieldnames=self.fieldnames[source_id],
            delimiter=self.csv_separator
        )
        
        # 如果是新文件，写入表头
        if not file_exists or os.path.getsize(filename) == 0:
            writer.writeheader()
            
        # 初始化文件大小记录
        self.file_sizes[filename] = os.path.getsize(filename)
            
        return {
            'file': file,
            'writer': writer,
            'filename': filename
        }
    
    def _close_file(self, source_id: str):
        """
        关闭CSV文件
        
        Args:
            source_id: 数据源ID
        """
        if source_id in self.current_files:
            try:
                self.current_files[source_id]['file'].close()
                del self.current_files[source_id]
                self.logger.debug(f"已关闭数据源 {source_id} 的文件")
            except Exception as e:
                self.logger.error(f"关闭文件失败，数据源 {source_id}: {str(e)}")
    
    def _check_rotation(self, source_id: str, filename: str) -> bool:
        """
        检查是否需要轮换文件
        
        Args:
            source_id: 数据源ID
            filename: 当前文件名
            
        Returns:
            bool: 是否需要轮换文件
        """
        # 检查文件名是否变更（日期变化）
        current_filename = self._get_current_filename(source_id)
        if filename != current_filename:
            self.logger.info(f"文件名已变更，轮换文件，数据源: {source_id}")
            return True
            
        # 检查文件大小
        if filename in self.file_sizes and self.file_sizes[filename] > self.max_file_size:
            self.logger.info(f"文件大小超过限制，轮换文件，数据源: {source_id}")
            return True
            
        return False
    
    def _check_old_files(self):
        """检查并处理旧文件"""
        current_time = time.time()
        
        # 限制检查频率
        if current_time - self.last_rotation_check < self.rotation_check_interval:
            return
            
        self.last_rotation_check = current_time
        
        try:
            # 启动单独线程处理旧文件
            thread = threading.Thread(target=self._process_old_files)
            thread.daemon = True
            thread.start()
            
        except Exception as e:
            self.logger.error(f"启动旧文件处理线程失败: {str(e)}")
    
    def _process_old_files(self):
        """处理旧文件（归档、删除）"""
        self.logger.info("开始处理旧文件...")
        
        try:
            # 获取当前时间
            now = datetime.datetime.now()
            cutoff_date = now - datetime.timedelta(days=self.archive_days)
            cutoff_str = cutoff_date.strftime('%Y%m%d')
            
            # 列出数据目录中的所有文件
            for filename in os.listdir(self.data_dir):
                if filename.endswith(self.csv_extension) and filename.startswith(self.csv_filename_prefix):
                    filepath = os.path.join(self.data_dir, filename)
                    
                    # 提取日期部分
                    parts = filename.split('_')
                    date_str = None
                    for part in parts:
                        if len(part) >= 8 and part[:8].isdigit():
                            date_str = part[:8]  # 提取YYYYMMDD部分
                            break
                    
                    if not date_str or date_str == 'continuous':
                        continue
                        
                    # 检查是否是旧文件
                    if date_str < cutoff_str:
                        # 归档或删除旧文件
                        self._archive_file(filepath)
            
            self.logger.info("旧文件处理完成")
            
        except Exception as e:
            self.logger.error(f"处理旧文件时出错: {str(e)}")
    
    def _archive_file(self, filepath: str):
        """
        归档文件
        
        Args:
            filepath: 要归档的文件路径
        """
        filename = os.path.basename(filepath)
        archive_path = os.path.join(self.archive_dir, filename)
        
        try:
            self.logger.info(f"归档文件: {filename}")
            
            # 如果配置了压缩，则压缩文件
            if self.compress_archives:
                with open(filepath, 'rb') as f_in:
                    with gzip.open(archive_path + '.gz', 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                os.remove(filepath)
                self.logger.debug(f"已压缩并归档文件: {filename}.gz")
            else:
                shutil.move(filepath, archive_path)
                self.logger.debug(f"已归档文件: {filename}")
                
        except Exception as e:
            self.logger.error(f"归档文件失败 {filename}: {str(e)}")
    
    def write_data(self, source_id: str, data: Union[Dict[str, Any], List[Dict[str, Any]]]) -> bool:
        """
        写入数据到CSV文件
        
        Args:
            source_id: 数据源ID
            data: 要写入的数据（单条或列表）
            
        Returns:
            bool: 是否成功写入
        """
        # 检查数据类型
        if not isinstance(data, (dict, list)):
            self.logger.error(f"无效的数据类型: {type(data).__name__}，数据源: {source_id}")
            return False
            
        # 如果是空列表，无需处理
        if isinstance(data, list) and not data:
            return True
            
        # 转换单条数据为列表
        data_list = data if isinstance(data, list) else [data]
        
        with self.file_lock:
            try:
                # 检查是否需要打开新文件
                if source_id not in self.current_files:
                    self.current_files[source_id] = self._open_file(source_id, data_list[0])
                else:
                    # 检查是否需要轮换文件
                    current_file = self.current_files[source_id]
                    if self._check_rotation(source_id, current_file['filename']):
                        self._close_file(source_id)
                        self.current_files[source_id] = self._open_file(source_id, data_list[0])
                
                # 获取当前文件信息
                current_file = self.current_files[source_id]
                writer = current_file['writer']
                filename = current_file['filename']
                
                # 写入数据
                rows_written = 0
                for item in data_list:
                    # 确保所有字段都存在
                    row = {field: item.get(field, '') for field in self.fieldnames[source_id]}
                    writer.writerow(row)
                    rows_written += 1
                
                # 刷新文件
                current_file['file'].flush()
                
                # 更新文件大小
                self.file_sizes[filename] = os.path.getsize(filename)
                
                # 检查旧文件
                self._check_old_files()
                
                return True
                
            except Exception as e:
                self.logger.error(f"写入数据失败，数据源 {source_id}: {str(e)}")
                return False
    
    def close_all(self):
        """关闭所有打开的文件"""
        with self.file_lock:
            for source_id in list(self.current_files.keys()):
                self._close_file(source_id)
    
    def get_data_files(self, source_id: Optional[str] = None, days: int = 7) -> List[str]:
        """
        获取指定数据源的数据文件列表
        
        Args:
            source_id: 数据源ID，如果为None则返回所有源的文件
            days: 获取最近多少天的文件
            
        Returns:
            list: 文件路径列表
        """
        file_list = []
        
        try:
            # 计算截止日期
            now = datetime.datetime.now()
            cutoff_date = now - datetime.timedelta(days=days)
            cutoff_str = cutoff_date.strftime('%Y%m%d')
            
            # 列出数据目录中的所有文件
            for filename in os.listdir(self.data_dir):
                if not filename.endswith(self.csv_extension) or not filename.startswith(self.csv_filename_prefix):
                    continue
                    
                # 如果指定了source_id，检查文件是否匹配
                if source_id and f"_{source_id}_" not in filename:
                    continue
                    
                # 提取日期部分
                parts = filename.split('_')
                date_str = None
                for part in parts:
                    if len(part) >= 8 and part[:8].isdigit():
                        date_str = part[:8]  # 提取YYYYMMDD部分
                        break
                
                # 检查日期是否在范围内
                if date_str and date_str >= cutoff_str:
                    file_list.append(os.path.join(self.data_dir, filename))
            
            # 按修改时间排序
            file_list.sort(key=os.path.getmtime, reverse=True)
            
        except Exception as e:
            self.logger.error(f"获取数据文件列表失败: {str(e)}")
            
        return file_list
    
    def manage_old_files(self, max_age_days: int = None):
        """
        手动管理旧文件
        
        Args:
            max_age_days: 最大保留天数，如果为None则使用默认值
        """
        # 更新归档天数
        if max_age_days is not None:
            self.archive_days = max_age_days
            
        # 执行旧文件处理
        self._process_old_files()
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取文件管理器统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = {
            'open_files': len(self.current_files),
            'data_dir': self.data_dir,
            'archive_dir': self.archive_dir,
            'file_sizes': {},
            'total_size': 0
        }
        
        # 计算当前文件大小
        for source_id, file_info in self.current_files.items():
            filename = file_info['filename']
            stats['file_sizes'][filename] = self.file_sizes.get(filename, 0)
            stats['total_size'] += stats['file_sizes'][filename]
            
        return stats